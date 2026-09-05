"""Background processing pipeline."""
from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from sqlalchemy.orm import Session

from .. import models
from ..audit import service as audit_service
from ..config import settings
from ..observability import capture_exception
from . import providers
from .decision_engine import calculate_risk, decide_final_status

log = logging.getLogger("verifyflow.pipeline")


def _abs(rel: str) -> str:
    return str(Path(settings.UPLOAD_DIR) / rel)


def process_session(db: Session, session_id: str) -> None:
    session = db.query(models.VerificationSession).filter_by(id=session_id).first()
    if not session:
        return
    flow = db.query(models.VerificationFlow).filter_by(id=session.flow_id).first()
    session.status = "processing"
    db.commit()

    docs = db.query(models.VerificationDocument).filter_by(session_id=session_id).all()
    selfie = db.query(models.VerificationSelfie).filter_by(session_id=session_id).order_by(
        models.VerificationSelfie.created_at.desc()
    ).first()
    liveness_row = db.query(models.LivenessCheck).filter_by(session_id=session_id).order_by(
        models.LivenessCheck.created_at.desc()
    ).first()

    front = next((d for d in docs if d.side == "front"), None)
    back = next((d for d in docs if d.side == "back"), None)

    checks: dict = {}

    if not front or not selfie:
        # Missing required artefacts
        result = models.VerificationResult(
            session_id=session_id,
            risk_score=100,
            risk_level="high",
            recommended_status="rejected",
            final_status="rejected",
            ai_summary={"summary": "Missing required images.", "reasons": ["missing_files"]},
            raw_checks={"error": "missing_files"},
        )
        db.add(result)
        session.status = "rejected"
        session.processed_at = datetime.utcnow()
        db.commit()
        audit_service.log(db, organization_id=session.organization_id, session_id=session_id,
                          action="verification.processed", metadata={"status": "rejected", "reason": "missing_files"})
        _deliver_webhooks(db, session, "verification.rejected")
        return

    try:
        # 1. Document quality
        dq = providers.check_document_quality(_abs(front.file_url))
        front.quality_result = dq
        checks["document_quality"] = dq

        # 2. OCR
        ocr = providers.run_ocr(_abs(front.file_url))
        front.ocr_result = ocr
        checks["ocr"] = ocr

        # 3. Document validation
        dv = providers.validate_document(_abs(front.file_url), ocr)
        front.document_validation_result = dv
        checks["document_validation"] = dv

        # Back side quality only (no OCR by default)
        if back:
            back.quality_result = providers.check_document_quality(_abs(back.file_url))

        # 4. Selfie checks
        sq = providers.check_selfie(_abs(selfie.file_url))
        selfie.selfie_quality_result = sq
        checks["selfie_quality"] = sq

        # 5. Face match
        fm_threshold = float(flow.face_match_threshold or 0.75)
        fm = providers.face_match(_abs(front.file_url), _abs(selfie.file_url), threshold=fm_threshold)
        checks["face_match"] = fm
        fm_row = models.FaceMatchResult(
            session_id=session_id,
            document_face_source=front.file_url,
            selfie_source=selfie.file_url,
            score=fm.get("face_match_score") or 0,
            threshold=fm_threshold,
            same_person_likely=bool(fm.get("same_person_likely")),
            result=fm,
        )
        db.add(fm_row)

        # 6. Liveness
        if flow.require_liveness and liveness_row:
            frame_urls = liveness_row.image_sequence_urls or []
            frame_paths = [_abs(u) for u in frame_urls if u]
            lv = providers.verify_liveness(liveness_row.challenge or [], frame_paths,
                                           threshold=float(flow.liveness_threshold or 0.75))
            liveness_row.result = lv
            liveness_row.score = lv.get("liveness_score")
            liveness_row.passed = bool(lv.get("passed"))
            checks["liveness"] = lv
        elif not flow.require_liveness:
            checks["liveness"] = {"passed": True, "liveness_score": 1.0, "skipped": True}

        # 7. Risk + decision + summary
        risk = calculate_risk(checks, flow)
        decision = decide_final_status(checks, risk, flow)
        summary = providers.ai_summary(checks, risk, decision)

        result = models.VerificationResult(
            session_id=session_id,
            risk_score=risk["risk_score"],
            risk_level=risk["risk_level"],
            recommended_status=decision,
            final_status=decision,
            ai_summary=summary,
            raw_checks=checks,
        )
        db.add(result)
        session.status = decision
        session.processed_at = datetime.utcnow()
        db.commit()

        audit_service.log(db, organization_id=session.organization_id, session_id=session_id,
                          action="verification.processed",
                          metadata={"status": decision, "risk_score": risk["risk_score"]})

        event_map = {
            "approved": "verification.approved",
            "rejected": "verification.rejected",
            "manual_review": "verification.manual_review",
        }
        _deliver_webhooks(db, session, event_map.get(decision, "verification.submitted"))
    except Exception as e:
        log.exception("Processing failed for session %s", session_id)
        capture_exception(e)
        session.status = "manual_review"
        session.processed_at = datetime.utcnow()
        db.add(models.VerificationResult(
            session_id=session_id,
            risk_score=50,
            risk_level="medium",
            recommended_status="manual_review",
            final_status="manual_review",
            ai_summary={"summary": "Processing error, sent to manual review.", "error": str(e)},
            raw_checks=checks,
        ))
        db.commit()
        audit_service.log(db, organization_id=session.organization_id, session_id=session_id,
                          action="verification.process_error", metadata={"error": str(e)})
        _deliver_webhooks(db, session, "verification.manual_review")


def _deliver_webhooks(db: Session, session: models.VerificationSession, event_type: str) -> None:
    from ..webhooks.service import deliver_event
    deliver_event(db, session, event_type)
