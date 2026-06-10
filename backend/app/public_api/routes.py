"""External API authenticated by API key (X-Api-Key)."""
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from .. import models
from ..audit import service as audit_service
from ..config import settings
from ..database import get_db
from ..deps import api_key_auth
from ..security import gen_token, sha256_hex
from ..webhooks.service import deliver_event

router = APIRouter(prefix="/api/v1", tags=["external"])


class ExtCreateIn(BaseModel):
    flow_id: str | None = None
    end_user_name: str | None = None
    end_user_email: EmailStr | None = None
    end_user_phone: str | None = None
    external_reference: str | None = None
    reason: str | None = None


@router.post("/verification-sessions")
def create_session(body: ExtCreateIn, request: Request,
                   org: models.Organization = Depends(api_key_auth),
                   db: Session = Depends(get_db)):
    flow = None
    if body.flow_id:
        flow = db.query(models.VerificationFlow).filter_by(id=body.flow_id, organization_id=org.id).first()
    if not flow:
        flow = db.query(models.VerificationFlow).filter_by(organization_id=org.id).first()
    if not flow:
        raise HTTPException(400, "No verification flow configured")

    token = gen_token(32)
    s = models.VerificationSession(
        organization_id=org.id, flow_id=flow.id,
        external_reference=body.external_reference,
        end_user_email=body.end_user_email, end_user_phone=body.end_user_phone,
        end_user_name=body.end_user_name, reason=body.reason,
        status="created", token_hash=sha256_hex(token),
        expires_at=datetime.utcnow() + timedelta(hours=int(flow.link_expiry_hours or 72)),
    )
    db.add(s)
    db.commit()
    db.refresh(s)
    audit_service.log(db, organization_id=org.id, session_id=s.id,
                      action="verification.created_api",
                      ip_address=request.client.host if request.client else None)
    deliver_event(db, s, "verification.created")
    return {
        "id": s.id, "status": s.status,
        "verification_url": f"{settings.FRONTEND_URL}/v/{token}",
        "expires_at": s.expires_at,
        "external_reference": s.external_reference,
    }


@router.get("/verification-sessions/{session_id}")
def get_session(session_id: str, org: models.Organization = Depends(api_key_auth),
                db: Session = Depends(get_db)):
    s = db.query(models.VerificationSession).filter_by(id=session_id, organization_id=org.id).first()
    if not s:
        raise HTTPException(404, "Not found")
    r = db.query(models.VerificationResult).filter_by(session_id=s.id).first()
    return {
        "id": s.id, "status": s.status,
        "external_reference": s.external_reference,
        "end_user_name": s.end_user_name, "end_user_email": s.end_user_email,
        "created_at": s.created_at, "submitted_at": s.submitted_at,
        "processed_at": s.processed_at,
        "result": ({
            "risk_score": r.risk_score, "risk_level": r.risk_level,
            "final_status": r.final_status, "ai_summary": r.ai_summary,
        } if r else None),
    }
