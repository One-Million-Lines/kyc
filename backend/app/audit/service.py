from sqlalchemy.orm import Session
from .. import models


def log(db: Session, *, organization_id=None, user_id=None, session_id=None,
        action: str, metadata: dict | None = None,
        ip_address: str | None = None, user_agent: str | None = None) -> None:
    entry = models.AuditLog(
        organization_id=organization_id,
        user_id=user_id,
        session_id=session_id,
        action=action,
        metadata_=metadata or {},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(entry)
    db.commit()
