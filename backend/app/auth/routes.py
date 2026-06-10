import re
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import current_user
from ..security import hash_password, verify_password, create_access_token
from ..audit import service as audit_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _slugify(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s.strip().lower()).strip("-")
    return s or "org"


@router.post("/register", response_model=schemas.TokenOut)
def register(body: schemas.RegisterIn, db: Session = Depends(get_db)):
    if db.query(models.User).filter_by(email=body.email).first():
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered")
    base_slug = _slugify(body.organization_name)
    slug, i = base_slug, 1
    while db.query(models.Organization).filter_by(slug=slug).first():
        i += 1
        slug = f"{base_slug}-{i}"
    org = models.Organization(name=body.organization_name, slug=slug)
    db.add(org)
    db.flush()
    user = models.User(
        organization_id=org.id,
        email=body.email.lower(),
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role="owner",
    )
    db.add(user)
    # default flow
    flow = models.VerificationFlow(
        organization_id=org.id,
        name="Default verification",
        description="Default flow created automatically.",
        required_document_types=["passport", "id_card", "driver_license"],
    )
    db.add(flow)
    db.commit()
    audit_service.log(db, organization_id=org.id, user_id=user.id,
                      action="user.registered", metadata={"email": user.email})
    token = create_access_token(user.id, {"org": org.id})
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(user, org)}


@router.post("/login", response_model=schemas.TokenOut)
def login(body: schemas.LoginIn, db: Session = Depends(get_db)):
    user = db.query(models.User).filter_by(email=body.email.lower()).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid credentials")
    org = db.query(models.Organization).filter_by(id=user.organization_id).first()
    token = create_access_token(user.id, {"org": user.organization_id})
    audit_service.log(db, organization_id=user.organization_id, user_id=user.id, action="user.login")
    return {"access_token": token, "token_type": "bearer", "user": _user_dict(user, org)}


@router.get("/me")
def me(user: models.User = Depends(current_user), db: Session = Depends(get_db)):
    org = db.query(models.Organization).filter_by(id=user.organization_id).first()
    return _user_dict(user, org)


def _user_dict(user: models.User, org: models.Organization | None) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "organization_id": user.organization_id,
        "organization_name": org.name if org else None,
    }
