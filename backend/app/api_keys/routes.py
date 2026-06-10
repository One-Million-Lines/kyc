from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas
from ..audit import service as audit_service
from ..database import get_db
from ..deps import current_user
from ..security import gen_token, sha256_hex

router = APIRouter(prefix="/api/api-keys", tags=["api-keys"])


@router.get("", response_model=list[schemas.ApiKeyOut])
def list_keys(user=Depends(current_user), db: Session = Depends(get_db)):
    return db.query(models.ApiKey).filter_by(organization_id=user.organization_id).all()


@router.post("", response_model=schemas.ApiKeyCreated)
def create_key(body: schemas.ApiKeyIn, user=Depends(current_user),
               db: Session = Depends(get_db)):
    raw = "vf_" + gen_token(24)
    prefix = raw[:10]
    key = models.ApiKey(
        organization_id=user.organization_id,
        name=body.name,
        key_hash=sha256_hex(raw),
        prefix=prefix,
    )
    db.add(key)
    db.commit()
    db.refresh(key)
    audit_service.log(db, organization_id=user.organization_id, user_id=user.id,
                      action="api_key.created", metadata={"name": body.name})
    return {"id": key.id, "name": key.name, "api_key": raw, "prefix": prefix, "created_at": key.created_at}


@router.delete("/{key_id}")
def revoke_key(key_id: str, user=Depends(current_user), db: Session = Depends(get_db)):
    key = db.query(models.ApiKey).filter_by(id=key_id, organization_id=user.organization_id).first()
    if not key:
        raise HTTPException(404, "Not found")
    key.revoked_at = datetime.utcnow()
    db.commit()
    audit_service.log(db, organization_id=user.organization_id, user_id=user.id,
                      action="api_key.revoked", metadata={"id": key_id})
    return {"ok": True}
