from __future__ import annotations

import json
import logging
from datetime import datetime

import httpx
from sqlalchemy.orm import Session

from .. import models
from ..security import hmac_sha256_hex

log = logging.getLogger("verifyflow.webhooks")


def _payload_for(session: models.VerificationSession, event_type: str, db: Session) -> dict:
    result = db.query(models.VerificationResult).filter_by(session_id=session.id).first()
    return {
        "event": event_type,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "data": {
            "session_id": session.id,
            "external_reference": session.external_reference,
            "status": session.status,
            "risk_score": result.risk_score if result else None,
            "risk_level": result.risk_level if result else None,
        },
    }


def deliver_event(db: Session, session: models.VerificationSession, event_type: str) -> None:
    hooks = db.query(models.Webhook).filter_by(
        organization_id=session.organization_id, status="active"
    ).all()
    if not hooks:
        return
    payload = _payload_for(session, event_type, db)
    body = json.dumps(payload).encode("utf-8")
    for hook in hooks:
        events = hook.events or []
        if events and event_type not in events:
            continue
        sig = hmac_sha256_hex(hook.secret, body)
        delivery = models.WebhookDelivery(
            webhook_id=hook.id,
            session_id=session.id,
            event_type=event_type,
            payload=payload,
            status="pending",
            attempts=0,
        )
        db.add(delivery)
        db.commit()
        try:
            r = httpx.post(
                hook.url,
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-VerifyFlow-Signature": f"sha256={sig}",
                    "X-VerifyFlow-Event": event_type,
                },
                timeout=10.0,
            )
            delivery.response_code = r.status_code
            delivery.response_body = r.text[:2000]
            delivery.status = "delivered" if 200 <= r.status_code < 300 else "failed"
        except Exception as e:
            delivery.status = "failed"
            delivery.response_body = f"error: {e}"
        finally:
            delivery.attempts = (delivery.attempts or 0) + 1
            db.commit()
