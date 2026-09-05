"""End-user (public) verification endpoints. Auth via session token."""
from __future__ import annotations

import logging
from datetime import datetime
from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session

from .. import models
from ..audit import service as audit_service
from ..database import SessionLocal, get_db
from ..security import sha256_hex
from ..storage.files import (
    ALLOWED_MIME,
    MAX_BYTES,
    AntivirusUnavailableError,
    InvalidImageError,
    MalwareDetectedError,
    store_bytes,
)
from ..processing.providers import make_liveness_challenge
from ..processing.pipeline import process_session
from ..webhooks.service import deliver_event

router = APIRouter(prefix="/api/public/verify", tags=["public"])
log = logging.getLogger("verifyflow.public_uploads")


def _get_session(db: Session, token: str, *, require_active: bool = True) -> models.VerificationSession:
    h = sha256_hex(token)
    s = db.query(models.VerificationSession).filter_by(token_hash=h).first()
    if not s:
        raise HTTPException(404, "Invalid link")
    if s.expires_at and s.expires_at < datetime.utcnow():
        if s.status not in ("approved", "rejected", "manual_review"):
            s.status = "expired"
            db.commit()
        raise HTTPException(410, "Link expired")
    if require_active and s.status in ("approved", "rejected", "expired"):
        raise HTTPException(409, f"Session already {s.status}")
    return s


def _org(db: Session, s: models.VerificationSession) -> models.Organization:
    return db.query(models.Organization).filter_by(id=s.organization_id).first()


def _flow(db: Session, s: models.VerificationSession) -> models.VerificationFlow:
    return db.query(models.VerificationFlow).filter_by(id=s.flow_id).first()


@router.get("/{token}")
def get_public(token: str, request: Request, db: Session = Depends(get_db)):
    s = _get_session(db, token, require_active=False)
    org = _org(db, s)
    flow = _flow(db, s)
    if s.status == "created":
        s.status = "opened"
        s.opened_at = datetime.utcnow()
        db.commit()
        audit_service.log(db, organization_id=s.organization_id, session_id=s.id,
                          action="verification.opened",
                          ip_address=request.client.host if request.client else None,
                          user_agent=request.headers.get("user-agent"))
        deliver_event(db, s, "verification.opened")
    steps = ["consent", "document_front"]
    if flow.require_back_side:
        steps.append("document_back")
    steps.append("selfie")
    if flow.require_liveness:
        steps.append("liveness")
    steps += ["review", "submit"]

    docs = db.query(models.VerificationDocument).filter_by(session_id=s.id).all()
    selfie = db.query(models.VerificationSelfie).filter_by(session_id=s.id).first()
    liveness = db.query(models.LivenessCheck).filter_by(session_id=s.id).first()
    return {
        "business_name": org.name,
        "status": s.status,
        "reason": s.reason,
        "end_user_name": s.end_user_name,
        "expires_at": s.expires_at,
        "required_steps": steps,
        "require_back_side": flow.require_back_side,
        "require_liveness": flow.require_liveness,
        "required_document_types": flow.required_document_types or [],
        "consent_given": bool(s.consent_given_at),
        "uploaded": {
            "document_front": any(d.side == "front" for d in docs),
            "document_back": any(d.side == "back" for d in docs),
            "selfie": selfie is not None,
            "liveness": liveness is not None and bool(liveness.image_sequence_urls),
        },
    }


@router.post("/{token}/consent")
def consent(token: str, request: Request, db: Session = Depends(get_db)):
    s = _get_session(db, token)
    s.consent_given_at = datetime.utcnow()
    s.status = "in_progress"
    db.commit()
    audit_service.log(db, organization_id=s.organization_id, session_id=s.id,
                      action="verification.consent",
                      ip_address=request.client.host if request.client else None)
    return {"ok": True}


async def _read_upload(file: UploadFile) -> tuple[bytes, str]:
    content = await file.read()
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "File too large")
    mime = file.content_type or ""
    if mime not in ALLOWED_MIME:
        raise HTTPException(415, f"Unsupported file type {mime}")
    return content, mime


def _store_upload(content: bytes, mime: str, session_id: str, kind: str) -> dict:
    """Translate upload-security failures into safe API responses."""
    try:
        return store_bytes(content, mime, session_id, kind)
    except MalwareDetectedError as exc:
        log.warning("Blocked infected upload for session %s (%s)", session_id, exc.signature)
        raise HTTPException(422, "File failed antivirus scan") from exc
    except AntivirusUnavailableError as exc:
        log.error("Antivirus scan unavailable for upload: %s", exc)
        raise HTTPException(503, "Antivirus scanner unavailable") from exc
    except InvalidImageError as exc:
        raise HTTPException(415, str(exc)) from exc


async def _save_document(token: str, side: str, file: UploadFile, db: Session) -> dict:
    s = _get_session(db, token)
    content, mime = await _read_upload(file)
    stored = _store_upload(content, mime, s.id, f"doc_{side}")
    # replace any existing for that side
    db.query(models.VerificationDocument).filter_by(session_id=s.id, side=side).delete()
    doc = models.VerificationDocument(
        session_id=s.id, side=side, file_url=stored["rel"],
        file_sha256=stored["sha256"], mime_type=mime, size_bytes=stored["size"],
    )
    db.add(doc)
    db.commit()
    audit_service.log(db, organization_id=s.organization_id, session_id=s.id,
                      action=f"upload.document_{side}", metadata={"size": stored["size"]})
    return {"ok": True, "id": doc.id}


@router.post("/{token}/document-front")
async def doc_front(token: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    return await _save_document(token, "front", file, db)


@router.post("/{token}/document-back")
async def doc_back(token: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    return await _save_document(token, "back", file, db)


@router.post("/{token}/selfie")
async def selfie(token: str, file: UploadFile = File(...), db: Session = Depends(get_db)):
    s = _get_session(db, token)
    content, mime = await _read_upload(file)
    stored = _store_upload(content, mime, s.id, "selfie")
    db.query(models.VerificationSelfie).filter_by(session_id=s.id).delete()
    sel = models.VerificationSelfie(
        session_id=s.id, file_url=stored["rel"], file_sha256=stored["sha256"],
        mime_type=mime, size_bytes=stored["size"],
    )
    db.add(sel)
    db.commit()
    audit_service.log(db, organization_id=s.organization_id, session_id=s.id,
                      action="upload.selfie", metadata={"size": stored["size"]})
    return {"ok": True, "id": sel.id}


@router.post("/{token}/liveness/start")
def liveness_start(token: str, db: Session = Depends(get_db)):
    s = _get_session(db, token)
    challenge = make_liveness_challenge()
    # ensure single row per session
    db.query(models.LivenessCheck).filter_by(session_id=s.id).delete()
    row = models.LivenessCheck(session_id=s.id, challenge=challenge, image_sequence_urls=[])
    db.add(row)
    db.commit()
    return {"challenge": challenge}


@router.post("/{token}/liveness/submit")
async def liveness_submit(token: str, db: Session = Depends(get_db),
                          frames: list[UploadFile] = File(...)):
    s = _get_session(db, token)
    row = db.query(models.LivenessCheck).filter_by(session_id=s.id).order_by(
        models.LivenessCheck.created_at.desc()).first()
    if not row:
        raise HTTPException(400, "Liveness not started")
    urls: list[str] = []
    for i, f in enumerate(frames[:8]):
        content, mime = await _read_upload(f)
        stored = _store_upload(content, mime, s.id, f"liveness_{i}")
        urls.append(stored["rel"])
    row.image_sequence_urls = urls
    db.commit()
    audit_service.log(db, organization_id=s.organization_id, session_id=s.id,
                      action="upload.liveness", metadata={"frames": len(urls)})
    return {"ok": True, "frames": len(urls)}


def _run_pipeline(session_id: str):
    db = SessionLocal()
    try:
        process_session(db, session_id)
    finally:
        db.close()


@router.post("/{token}/submit")
def submit(token: str, background: BackgroundTasks, db: Session = Depends(get_db)):
    s = _get_session(db, token)
    docs = db.query(models.VerificationDocument).filter_by(session_id=s.id).all()
    selfie = db.query(models.VerificationSelfie).filter_by(session_id=s.id).first()
    flow = _flow(db, s)
    if not any(d.side == "front" for d in docs):
        raise HTTPException(400, "Document front is required")
    if flow.require_back_side and not any(d.side == "back" for d in docs):
        raise HTTPException(400, "Document back is required")
    if not selfie:
        raise HTTPException(400, "Selfie is required")
    s.status = "submitted"
    s.submitted_at = datetime.utcnow()
    db.commit()
    audit_service.log(db, organization_id=s.organization_id, session_id=s.id,
                      action="verification.submitted")
    deliver_event(db, s, "verification.submitted")
    background.add_task(_run_pipeline, s.id)
    return {"status": "processing", "message": "Verification submitted."}
