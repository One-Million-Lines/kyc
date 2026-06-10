import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Text, DateTime, Boolean, Integer, Numeric, JSON, ForeignKey
)
from sqlalchemy.orm import relationship
from .database import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _now():
    return datetime.utcnow()


class Organization(Base):
    __tablename__ = "organizations"
    id = Column(String, primary_key=True, default=_uuid)
    name = Column(String, nullable=False)
    slug = Column(String, unique=True, nullable=False)
    status = Column(String, nullable=False, default="active")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"))
    email = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    full_name = Column(String)
    role = Column(String, nullable=False, default="owner")  # owner|admin|reviewer
    status = Column(String, nullable=False, default="active")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class VerificationFlow(Base):
    __tablename__ = "verification_flows"
    id = Column(String, primary_key=True, default=_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False)
    name = Column(String, nullable=False)
    description = Column(Text)
    required_document_types = Column(JSON, default=list)
    require_back_side = Column(Boolean, default=True)
    require_liveness = Column(Boolean, default=True)
    auto_approve_enabled = Column(Boolean, default=True)
    face_match_threshold = Column(Numeric, default=0.75)
    liveness_threshold = Column(Numeric, default=0.75)
    ocr_confidence_threshold = Column(Numeric, default=0.80)
    manual_review_threshold = Column(Numeric, default=0.50)
    link_expiry_hours = Column(Integer, default=72)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class VerificationSession(Base):
    __tablename__ = "verification_sessions"
    id = Column(String, primary_key=True, default=_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False)
    flow_id = Column(String, ForeignKey("verification_flows.id"), nullable=False)
    external_reference = Column(String)
    end_user_email = Column(String)
    end_user_phone = Column(String)
    end_user_name = Column(String)
    reason = Column(String)
    status = Column(String, nullable=False, default="created")
    token_hash = Column(String, unique=True, nullable=False)
    consent_given_at = Column(DateTime)
    expires_at = Column(DateTime)
    opened_at = Column(DateTime)
    submitted_at = Column(DateTime)
    processed_at = Column(DateTime)
    final_decision_by = Column(String)
    final_decision_at = Column(DateTime)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)

    documents = relationship("VerificationDocument", backref="session", cascade="all, delete-orphan")
    selfies = relationship("VerificationSelfie", backref="session", cascade="all, delete-orphan")
    liveness = relationship("LivenessCheck", backref="session", cascade="all, delete-orphan")
    face_match = relationship("FaceMatchResult", backref="session", cascade="all, delete-orphan")
    result = relationship("VerificationResult", backref="session", uselist=False, cascade="all, delete-orphan")
    reviews = relationship("ManualReview", backref="session", cascade="all, delete-orphan")


class VerificationDocument(Base):
    __tablename__ = "verification_documents"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("verification_sessions.id"), nullable=False)
    side = Column(String, nullable=False)  # front|back
    file_url = Column(String, nullable=False)
    file_sha256 = Column(String)
    mime_type = Column(String)
    size_bytes = Column(Integer)
    quality_result = Column(JSON)
    ocr_result = Column(JSON)
    document_validation_result = Column(JSON)
    created_at = Column(DateTime, default=_now)


class VerificationSelfie(Base):
    __tablename__ = "verification_selfies"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("verification_sessions.id"), nullable=False)
    file_url = Column(String, nullable=False)
    file_sha256 = Column(String)
    mime_type = Column(String)
    size_bytes = Column(Integer)
    selfie_quality_result = Column(JSON)
    created_at = Column(DateTime, default=_now)


class LivenessCheck(Base):
    __tablename__ = "liveness_checks"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("verification_sessions.id"), nullable=False)
    challenge = Column(JSON)
    video_url = Column(String)
    image_sequence_urls = Column(JSON)
    result = Column(JSON)
    score = Column(Numeric)
    passed = Column(Boolean)
    created_at = Column(DateTime, default=_now)


class FaceMatchResult(Base):
    __tablename__ = "face_match_results"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("verification_sessions.id"), nullable=False)
    document_face_source = Column(String)
    selfie_source = Column(String)
    score = Column(Numeric)
    threshold = Column(Numeric)
    same_person_likely = Column(Boolean)
    result = Column(JSON)
    created_at = Column(DateTime, default=_now)


class VerificationResult(Base):
    __tablename__ = "verification_results"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("verification_sessions.id"), nullable=False, unique=True)
    risk_score = Column(Integer)
    risk_level = Column(String)
    recommended_status = Column(String)
    final_status = Column(String)
    ai_summary = Column(JSON)
    raw_checks = Column(JSON)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class ManualReview(Base):
    __tablename__ = "manual_reviews"
    id = Column(String, primary_key=True, default=_uuid)
    session_id = Column(String, ForeignKey("verification_sessions.id"), nullable=False)
    reviewer_id = Column(String, ForeignKey("users.id"))
    decision = Column(String)
    notes = Column(Text)
    created_at = Column(DateTime, default=_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id = Column(String, primary_key=True, default=_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"))
    user_id = Column(String, ForeignKey("users.id"))
    session_id = Column(String, ForeignKey("verification_sessions.id"))
    action = Column(String, nullable=False)
    metadata_ = Column("metadata", JSON)
    ip_address = Column(String)
    user_agent = Column(String)
    created_at = Column(DateTime, default=_now)


class ApiKey(Base):
    __tablename__ = "api_keys"
    id = Column(String, primary_key=True, default=_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False)
    name = Column(String, nullable=False)
    key_hash = Column(String, nullable=False, unique=True)
    prefix = Column(String, nullable=False)
    last_used_at = Column(DateTime)
    created_at = Column(DateTime, default=_now)
    revoked_at = Column(DateTime)


class Webhook(Base):
    __tablename__ = "webhooks"
    id = Column(String, primary_key=True, default=_uuid)
    organization_id = Column(String, ForeignKey("organizations.id"), nullable=False)
    url = Column(String, nullable=False)
    secret = Column(String, nullable=False)
    events = Column(JSON, default=list)
    status = Column(String, default="active")
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)


class WebhookDelivery(Base):
    __tablename__ = "webhook_deliveries"
    id = Column(String, primary_key=True, default=_uuid)
    webhook_id = Column(String, ForeignKey("webhooks.id"), nullable=False)
    session_id = Column(String, ForeignKey("verification_sessions.id"))
    event_type = Column(String)
    payload = Column(JSON)
    status = Column(String)
    response_code = Column(Integer)
    response_body = Column(Text)
    attempts = Column(Integer, default=0)
    created_at = Column(DateTime, default=_now)
    updated_at = Column(DateTime, default=_now, onupdate=_now)
