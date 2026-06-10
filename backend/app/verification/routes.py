from datetime import datetime, timedelta
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import service as audit_service
from ..config import settings
from ..database import get_db, SessionLocal
from ..deps import current_user
from ..email import service as email_service
from ..security import gen_token, sha256_hex
from ..storage.files import signed_url
from ..processing.pipeline import process_session
from ..webhooks.service import deliver_event

router = APIRouter(prefix="/api", tags=["verifications"])


# ----- flows ----------------------------------------------------------------

@router.get("/verification-flows", response_model=list[schemas.FlowOut])
def list_flows(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    return db.query(models.VerificationFlow).filter_by(organization_id=user.organization_id).all()


@router.post("/verification-flows", response_model=schemas.FlowOut)
def create_flow(body: schemas.FlowIn, user: models.User = Depends(current_user),
                db: Session = Depends(get_db)):
    flow = models.VerificationFlow(organization_id=user.organization_id, **body.model_dump())
    db.add(flow)
    db.commit()
    db.refresh(flow)
    return flow


@router.get("/verification-flows/{flow_id}", response_model=schemas.FlowOut)
def get_flow(flow_id: str, user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    flow = db.query(models.VerificationFlow).filter_by(
        id=flow_id, organization_id=user.organization_id).first()
    if not flow:
        raise HTTPException(404, "Not found")
    return flow


@router.patch("/verification-flows/{flow_id}", response_model=schemas.FlowOut)
def update_flow(flow_id: str, body: schemas.FlowIn,
                user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    flow = db.query(models.VerificationFlow).filter_by(
        id=flow_id, organization_id=user.organization_id).first()
    if not flow:
        raise HTTPException(404, "Not found")
    for k, v in body.model_dump().items():
        setattr(flow, k, v)
    db.commit()
    db.refresh(flow)
    return flow


# ----- sessions -------------------------------------------------------------

def _session_to_out(session: models.VerificationSession, token: str | None = None) -> dict:
    return {
        "id": session.id,
        "status": session.status,
        "verification_url": f"{settings.FRONTEND_URL}/v/{token}" if token else "",
        "expires_at": session.expires_at,
        "external_reference": session.external_reference,
        "end_user_name": session.end_user_name,
        "end_user_email": session.end_user_email,
        "created_at": session.created_at,
    }


@router.post("/verifications", response_model=schemas.VerificationOut)
def create_verification(body: schemas.VerificationCreate, request: Request,
                        user: models.User = Depends(current_user),
                        db: Session = Depends(get_db)):
    flow = None
    if body.flow_id:
        flow = db.query(models.VerificationFlow).filter_by(
            id=body.flow_id, organization_id=user.organization_id).first()
    if not flow:
        flow = db.query(models.VerificationFlow).filter_by(
            organization_id=user.organization_id).first()
    if not flow:
        raise HTTPException(400, "No verification flow exists for organization")

    token = gen_token(32)
    session = models.VerificationSession(
        organization_id=user.organization_id,
        flow_id=flow.id,
        external_reference=body.external_reference,
        end_user_email=body.end_user_email,
        end_user_phone=body.end_user_phone,
        end_user_name=body.end_user_name,
        reason=body.reason,
        status="created",
        token_hash=sha256_hex(token),
        expires_at=datetime.utcnow() + timedelta(hours=int(flow.link_expiry_hours or 72)),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    audit_service.log(db, organization_id=user.organization_id, user_id=user.id,
                      session_id=session.id, action="verification.created",
                      ip_address=request.client.host if request.client else None,
                      user_agent=request.headers.get("user-agent"))
    deliver_event(db, session, "verification.created")

    if body.send_email and body.end_user_email:
        org = db.query(models.Organization).filter_by(id=user.organization_id).first()
        link = f"{settings.FRONTEND_URL}/v/{token}"
        subject, bodytxt = email_service.verification_link_email(
            org.name, link, session.expires_at.isoformat() + "Z"
        )
        email_service.send(body.end_user_email, subject, bodytxt)

    return _session_to_out(session, token)


@router.get("/verifications")
def list_verifications(status: str | None = Query(None),
                       risk_level: str | None = Query(None),
                       search: str | None = Query(None),
                       external_reference: str | None = Query(None),
                       limit: int = Query(50, le=200),
                       offset: int = Query(0),
                       user: models.User = Depends(current_user),
                       db: Session = Depends(get_db)):
    q = db.query(models.VerificationSession).filter_by(organization_id=user.organization_id)
    if status:
        q = q.filter(models.VerificationSession.status == status)
    if external_reference:
        q = q.filter(models.VerificationSession.external_reference == external_reference)
    if search:
        like = f"%{search}%"
        q = q.filter(or_(
            models.VerificationSession.end_user_name.ilike(like),
            models.VerificationSession.end_user_email.ilike(like),
            models.VerificationSession.external_reference.ilike(like),
        ))
    total = q.count()
    rows = q.order_by(models.VerificationSession.created_at.desc()).offset(offset).limit(limit).all()
    items = []
    for s in rows:
        r = db.query(models.VerificationResult).filter_by(session_id=s.id).first()
        if risk_level and (not r or r.risk_level != risk_level):
            continue
        items.append({
            "id": s.id, "status": s.status,
            "end_user_name": s.end_user_name, "end_user_email": s.end_user_email,
            "external_reference": s.external_reference,
            "created_at": s.created_at, "submitted_at": s.submitted_at,
            "risk_score": r.risk_score if r else None,
            "risk_level": r.risk_level if r else None,
        })
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def _session_detail(db: Session, session: models.VerificationSession) -> dict:
    result = db.query(models.VerificationResult).filter_by(session_id=session.id).first()
    docs = db.query(models.VerificationDocument).filter_by(session_id=session.id).all()
    selfies = db.query(models.VerificationSelfie).filter_by(session_id=session.id).all()
    liveness = db.query(models.LivenessCheck).filter_by(session_id=session.id).all()
    fm = db.query(models.FaceMatchResult).filter_by(session_id=session.id).first()
    reviews = db.query(models.ManualReview).filter_by(session_id=session.id).order_by(
        models.ManualReview.created_at.desc()).all()
    audits = db.query(models.AuditLog).filter_by(session_id=session.id).order_by(
        models.AuditLog.created_at.asc()).all()
    return {
        "id": session.id,
        "status": session.status,
        "external_reference": session.external_reference,
        "end_user_name": session.end_user_name,
        "end_user_email": session.end_user_email,
        "end_user_phone": session.end_user_phone,
        "reason": session.reason,
        "created_at": session.created_at,
        "opened_at": session.opened_at,
        "submitted_at": session.submitted_at,
        "processed_at": session.processed_at,
        "expires_at": session.expires_at,
        "flow_id": session.flow_id,
        "result": {
            "risk_score": result.risk_score,
            "risk_level": result.risk_level,
            "recommended_status": result.recommended_status,
            "final_status": result.final_status,
            "ai_summary": result.ai_summary,
            "raw_checks": result.raw_checks,
        } if result else None,
        "documents": [{
            "id": d.id, "side": d.side,
            "url": signed_url(d.file_url),
            "mime_type": d.mime_type, "size_bytes": d.size_bytes,
            "quality_result": d.quality_result, "ocr_result": d.ocr_result,
            "document_validation_result": d.document_validation_result,
            "created_at": d.created_at,
        } for d in docs],
        "selfies": [{
            "id": s.id, "url": signed_url(s.file_url),
            "quality": s.selfie_quality_result, "created_at": s.created_at,
        } for s in selfies],
        "liveness": [{
            "id": l.id, "challenge": l.challenge,
            "score": float(l.score) if l.score is not None else None,
            "passed": l.passed, "result": l.result,
            "frames": [signed_url(u) for u in (l.image_sequence_urls or [])],
            "created_at": l.created_at,
        } for l in liveness],
        "face_match": ({
            "score": float(fm.score) if fm.score is not None else None,
            "threshold": float(fm.threshold) if fm.threshold is not None else None,
            "same_person_likely": fm.same_person_likely,
            "result": fm.result,
        } if fm else None),
        "reviews": [{
            "id": r.id, "decision": r.decision, "notes": r.notes,
            "reviewer_id": r.reviewer_id, "created_at": r.created_at,
        } for r in reviews],
        "audit_events": [{
            "action": a.action, "metadata": a.metadata_, "created_at": a.created_at,
            "user_id": a.user_id,
        } for a in audits],
    }


@router.get("/verifications/{session_id}")
def get_verification(session_id: str, user: models.User = Depends(current_user),
                     db: Session = Depends(get_db)):
    s = db.query(models.VerificationSession).filter_by(
        id=session_id, organization_id=user.organization_id).first()
    if not s:
        raise HTTPException(404, "Not found")
    return _session_detail(db, s)


@router.post("/verifications/{session_id}/send-email")
def send_email(session_id: str, user: models.User = Depends(current_user),
               db: Session = Depends(get_db)):
    raise HTTPException(400, "Token cannot be retrieved after creation. Create a new session.")


def _record_manual_decision(db: Session, user: models.User, session_id: str,
                            decision: str, notes: str | None) -> dict:
    s = db.query(models.VerificationSession).filter_by(
        id=session_id, organization_id=user.organization_id).first()
    if not s:
        raise HTTPException(404, "Not found")
    review = models.ManualReview(session_id=s.id, reviewer_id=user.id,
                                 decision=decision, notes=notes)
    db.add(review)
    s.status = decision
    s.final_decision_by = user.id
    s.final_decision_at = datetime.utcnow()
    result = db.query(models.VerificationResult).filter_by(session_id=s.id).first()
    if result:
        result.final_status = decision
    db.commit()
    audit_service.log(db, organization_id=user.organization_id, user_id=user.id,
                      session_id=s.id, action=f"verification.manual_{decision}",
                      metadata={"notes": notes})
    deliver_event(db, s, f"verification.{decision}")
    return _session_detail(db, s)


@router.post("/verifications/{session_id}/approve")
def approve(session_id: str, body: schemas.ManualDecisionIn,
            user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    return _record_manual_decision(db, user, session_id, "approved", body.notes)


@router.post("/verifications/{session_id}/reject")
def reject(session_id: str, body: schemas.ManualDecisionIn,
           user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    return _record_manual_decision(db, user, session_id, "rejected", body.notes)


# ----- dashboard ------------------------------------------------------------

@router.get("/dashboard")
def dashboard(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(models.VerificationSession).filter_by(organization_id=user.organization_id)
    statuses = ["created", "opened", "in_progress", "submitted", "processing",
                "approved", "rejected", "manual_review", "expired"]
    counts = {s: q.filter(models.VerificationSession.status == s).count() for s in statuses}
    counts["total"] = q.count()
    recent = q.order_by(models.VerificationSession.created_at.desc()).limit(8).all()
    risk_dist = {"low": 0, "medium": 0, "high": 0}
    for r in db.query(models.VerificationResult).join(
        models.VerificationSession,
        models.VerificationResult.session_id == models.VerificationSession.id
    ).filter(models.VerificationSession.organization_id == user.organization_id).all():
        if r.risk_level in risk_dist:
            risk_dist[r.risk_level] += 1
    return {
        "counts": counts,
        "risk_distribution": risk_dist,
        "recent": [{
            "id": s.id, "status": s.status,
            "end_user_name": s.end_user_name, "end_user_email": s.end_user_email,
            "external_reference": s.external_reference, "created_at": s.created_at,
        } for s in recent],
    }
