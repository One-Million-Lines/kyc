"""Risk scoring and final decision."""
from __future__ import annotations


def calculate_risk(checks: dict, flow) -> dict:
    score = 0
    dv = checks.get("document_validation", {}) or {}
    dq = checks.get("document_quality", {}) or {}
    ocr = checks.get("ocr", {}) or {}
    sq = checks.get("selfie_quality", {}) or {}
    fm = checks.get("face_match", {}) or {}
    lv = checks.get("liveness", {}) or {}

    if dv.get("expired"):
        score += 60
    if not lv.get("passed", False):
        score += 70
    if not fm.get("same_person_likely", False):
        score += 70
    try:
        if float(ocr.get("confidence", 0) or 0) < float(flow.ocr_confidence_threshold or 0.8):
            score += 20
    except Exception:
        score += 20
    try:
        if float(dq.get("blur_score", 0) or 0) > 0.4:
            score += 15
    except Exception:
        pass
    if dv.get("mrz_valid") is False:
        score += 50
    if dv.get("layout_match") is False:
        score += 40
    if sq.get("single_face") is False:
        score += 30
    if dv.get("tampering_risk") == "high":
        score += 40
    elif dv.get("tampering_risk") == "medium":
        score += 15

    score = max(0, min(100, score))
    if score <= 25:
        level, action = "low", "approve"
    elif score <= 59:
        level, action = "medium", "manual_review"
    else:
        level, action = "high", "reject"
    return {"risk_score": score, "risk_level": level, "recommended_action": action}


def decide_final_status(checks: dict, risk: dict, flow) -> str:
    if not flow.auto_approve_enabled:
        return "manual_review"

    dv = checks.get("document_validation", {}) or {}
    dq = checks.get("document_quality", {}) or {}
    sq = checks.get("selfie_quality", {}) or {}
    fm = checks.get("face_match", {}) or {}
    lv = checks.get("liveness", {}) or {}
    ocr = checks.get("ocr", {}) or {}

    # Hard reject conditions
    if dv.get("expired"):
        return "rejected"
    if fm.get("face_match_score") is not None and float(fm.get("face_match_score") or 0) < 0.4:
        return "rejected"
    if lv.get("liveness_score") is not None and float(lv.get("liveness_score") or 0) < 0.4:
        return "rejected"
    if dv.get("tampering_risk") == "high":
        return "rejected"

    # Approve conditions
    try:
        ocr_ok = float(ocr.get("confidence", 0) or 0) >= float(flow.ocr_confidence_threshold or 0.8)
    except Exception:
        ocr_ok = False
    try:
        fm_ok = float(fm.get("face_match_score") or 0) >= float(flow.face_match_threshold or 0.75)
    except Exception:
        fm_ok = False
    try:
        lv_ok = float(lv.get("liveness_score") or 0) >= float(flow.liveness_threshold or 0.75)
    except Exception:
        lv_ok = False

    quality_ok = (dq.get("recommendation") in ("pass", "warn", None)) and (sq.get("recommendation") in ("pass", "warn", None))
    doc_ok = bool(dv.get("document_valid"))

    if doc_ok and ocr_ok and fm_ok and lv_ok and quality_ok and risk["risk_score"] <= 25:
        return "approved"

    if risk["risk_score"] >= 60:
        return "rejected"

    return "manual_review"
