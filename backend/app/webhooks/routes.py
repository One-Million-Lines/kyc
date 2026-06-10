from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import service as audit_service
from ..database import get_db
from ..deps import current_user
from ..security import gen_token

router = APIRouter(prefix="/api/webhooks", tags=["webhooks"])


@router.get("", response_model=list[schemas.WebhookOut])
def list_hooks(user=Depends(current_user), db: Session = Depends(get_db)):
    return db.query(models.Webhook).filter_by(organization_id=user.organization_id).all()


@router.post("", response_model=schemas.WebhookCreated)
def create_hook(body: schemas.WebhookIn, user=Depends(current_user),
                db: Session = Depends(get_db)):
    secret = "whsec_" + gen_token(24)
    hook = models.Webhook(
        organization_id=user.organization_id,
        url=body.url, secret=secret, events=body.events, status="active",
    )
    db.add(hook)
    db.commit()
    db.refresh(hook)
    audit_service.log(db, organization_id=user.organization_id, user_id=user.id,
                      action="webhook.created", metadata={"url": body.url})
    return {"id": hook.id, "url": hook.url, "events": hook.events or [],
            "secret": secret, "created_at": hook.created_at}


@router.delete("/{hook_id}")
def delete_hook(hook_id: str, user=Depends(current_user), db: Session = Depends(get_db)):
    hook = db.query(models.Webhook).filter_by(id=hook_id, organization_id=user.organization_id).first()
    if not hook:
        raise HTTPException(404, "Not found")
    db.delete(hook)
    db.commit()
    return {"ok": True}


@router.get("/{hook_id}/deliveries")
def deliveries(hook_id: str, user=Depends(current_user), db: Session = Depends(get_db)):
    hook = db.query(models.Webhook).filter_by(id=hook_id, organization_id=user.organization_id).first()
    if not hook:
        raise HTTPException(404, "Not found")
    rows = db.query(models.WebhookDelivery).filter_by(webhook_id=hook_id).order_by(
        models.WebhookDelivery.created_at.desc()).limit(50).all()
    return [{
        "id": d.id, "event_type": d.event_type, "status": d.status,
        "response_code": d.response_code, "attempts": d.attempts,
        "created_at": d.created_at,
    } for d in rows]
