from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, EmailStr, Field


# ----- Auth -----

class RegisterIn(BaseModel):
    organization_name: str
    full_name: str
    email: EmailStr
    password: str = Field(min_length=8)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: dict


class UserOut(BaseModel):
    id: str
    email: str
    full_name: Optional[str] = None
    role: str
    organization_id: str
    organization_name: Optional[str] = None

    class Config:
        from_attributes = True


# ----- Flows -----

class FlowIn(BaseModel):
    name: str
    description: Optional[str] = None
    required_document_types: list[str] = ["passport", "id_card", "driver_license"]
    require_back_side: bool = True
    require_liveness: bool = True
    auto_approve_enabled: bool = True
    face_match_threshold: float = 0.75
    liveness_threshold: float = 0.75
    ocr_confidence_threshold: float = 0.80
    manual_review_threshold: float = 0.50
    link_expiry_hours: int = 72


class FlowOut(FlowIn):
    id: str
    organization_id: str
    created_at: datetime

    class Config:
        from_attributes = True


# ----- Verifications -----

class VerificationCreate(BaseModel):
    flow_id: Optional[str] = None
    end_user_email: Optional[EmailStr] = None
    end_user_phone: Optional[str] = None
    end_user_name: Optional[str] = None
    external_reference: Optional[str] = None
    reason: Optional[str] = None
    send_email: bool = False


class VerificationOut(BaseModel):
    id: str
    status: str
    verification_url: str
    expires_at: Optional[datetime] = None
    external_reference: Optional[str] = None
    end_user_name: Optional[str] = None
    end_user_email: Optional[str] = None
    created_at: datetime


class ManualDecisionIn(BaseModel):
    notes: Optional[str] = None


# ----- API keys / Webhooks -----

class ApiKeyIn(BaseModel):
    name: str


class ApiKeyCreated(BaseModel):
    id: str
    name: str
    api_key: str  # returned only once
    prefix: str
    created_at: datetime


class ApiKeyOut(BaseModel):
    id: str
    name: str
    prefix: str
    created_at: datetime
    last_used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None


class WebhookIn(BaseModel):
    url: str
    events: list[str] = []


class WebhookCreated(BaseModel):
    id: str
    url: str
    events: list[str]
    secret: str  # returned only once
    created_at: datetime


class WebhookOut(BaseModel):
    id: str
    url: str
    events: list[str]
    status: str
    created_at: datetime
