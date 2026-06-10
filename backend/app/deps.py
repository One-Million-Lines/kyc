from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session
from .database import get_db
from .security import decode_token, sha256_hex
from . import models


def current_user(authorization: str | None = Header(default=None),
                 db: Session = Depends(get_db)) -> models.User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing token")
    token = authorization.split(" ", 1)[1]
    try:
        payload = decode_token(token)
    except ValueError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid token")
    user = db.query(models.User).filter_by(id=payload["sub"]).first()
    if not user or user.status != "active":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


def require_role(*roles: str):
    def _dep(user: models.User = Depends(current_user)) -> models.User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient role")
        return user
    return _dep


def api_key_auth(x_api_key: str | None = Header(default=None),
                 db: Session = Depends(get_db)) -> models.Organization:
    if not x_api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing API key")
    h = sha256_hex(x_api_key)
    key = db.query(models.ApiKey).filter_by(key_hash=h, revoked_at=None).first()
    if not key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid API key")
    from datetime import datetime
    key.last_used_at = datetime.utcnow()
    db.commit()
    org = db.query(models.Organization).filter_by(id=key.organization_id).first()
    return org
