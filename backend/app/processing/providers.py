"""AI provider abstraction layer.

Each function returns a dict matching the spec output. When OPENAI_API_KEY is set,
real OpenAI vision is used. Otherwise mock providers are used so the flow works
end to end without paid services.
"""
from __future__ import annotations

import base64
import json
import random
from pathlib import Path
from typing import Any

from ..config import settings


# ----- helpers --------------------------------------------------------------

def _b64(path: str) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode("ascii")


def _data_url(path: str, mime: str = "image/jpeg") -> str:
    return f"data:{mime};base64,{_b64(path)}"


def _openai_enabled() -> bool:
    return bool(settings.OPENAI_API_KEY)


def _openai_client():
    from openai import OpenAI
    return OpenAI(api_key=settings.OPENAI_API_KEY)


def _ask_vision_json(prompt: str, image_paths: list[str], model: str = "gpt-4o-mini") -> dict:
    client = _openai_client()
    content: list[dict[str, Any]] = [{"type": "text", "text": prompt}]
    for p in image_paths:
        content.append({"type": "image_url", "image_url": {"url": _data_url(p)}})
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You output strict JSON only. No markdown. No prose."},
            {"role": "user", "content": content},
        ],
        response_format={"type": "json_object"},
        temperature=0,
    )
    txt = resp.choices[0].message.content or "{}"
    try:
        return json.loads(txt)
    except Exception:
        return {"_raw": txt}


# ----- Document quality -----------------------------------------------------

def check_document_quality(image_path: str) -> dict:
    if not _openai_enabled():
        return {
            "image_quality_score": round(random.uniform(0.7, 0.95), 2),
            "blur_score": round(random.uniform(0.0, 0.2), 2),
            "glare_detected": False,
            "document_fully_visible": True,
            "recommendation": "pass",
            "provider": "mock",
        }
    prompt = (
        "Analyze this identity document image for capture quality. Return JSON with keys: "
        "image_quality_score (0..1), blur_score (0..1, lower is sharper), glare_detected (bool), "
        "document_fully_visible (bool), recommendation (pass|warn|fail), notes (string)."
    )
    out = _ask_vision_json(prompt, [image_path])
    out.setdefault("recommendation", "pass")
    out["provider"] = "openai"
    return out


# ----- OCR ------------------------------------------------------------------

def run_ocr(image_path: str, document_type_hint: str | None = None) -> dict:
    if not _openai_enabled():
        return {
            "full_name": "Jane Doe",
            "date_of_birth": "1992-04-21",
            "document_number": "AB123456",
            "country": "DE",
            "expiry_date": "2030-01-01",
            "issue_date": "2020-01-01",
            "gender": "F",
            "nationality": "DEU",
            "mrz": "P<DEUDOE<<JANE<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<<\nAB1234567DEU9204215F3001017<<<<<<<<<<<<<<<8",
            "confidence": 0.92,
            "provider": "mock",
        }
    prompt = (
        "Extract data from this identity document image. Return JSON with keys: "
        "full_name, first_name, last_name, date_of_birth (YYYY-MM-DD or null), "
        "document_number, document_type (passport|id_card|driver_license|unknown), "
        "country, nationality, gender, expiry_date (YYYY-MM-DD or null), "
        "issue_date (YYYY-MM-DD or null), address, mrz (string or null), "
        "confidence (0..1)."
    )
    if document_type_hint:
        prompt += f" The expected document type is: {document_type_hint}."
    out = _ask_vision_json(prompt, [image_path])
    out["provider"] = "openai"
    return out


# ----- Document validation --------------------------------------------------

def validate_document(image_path: str, ocr: dict) -> dict:
    from datetime import date
    expired = False
    exp = ocr.get("expiry_date")
    if exp:
        try:
            y, m, d = map(int, exp.split("-")[:3])
            expired = date(y, m, d) < date.today()
        except Exception:
            expired = False

    if not _openai_enabled():
        return {
            "document_valid": not expired,
            "expired": expired,
            "mrz_valid": True,
            "face_present_on_document": True,
            "tampering_risk": "low",
            "layout_match": True,
            "confidence": 0.85,
            "provider": "mock",
        }
    prompt = (
        "You are validating an identity document image. Return JSON with keys: "
        "document_valid (bool), face_present_on_document (bool), mrz_valid (bool or null), "
        "tampering_risk (low|medium|high), layout_match (bool), screenshot_detected (bool), "
        "confidence (0..1), notes (string)."
    )
    out = _ask_vision_json(prompt, [image_path])
    out["expired"] = expired
    if expired:
        out["document_valid"] = False
    out["provider"] = "openai"
    return out


# ----- Selfie quality + face detection --------------------------------------

def check_selfie(image_path: str) -> dict:
    if not _openai_enabled():
        return {
            "face_detected": True,
            "single_face": True,
            "selfie_quality_score": round(random.uniform(0.75, 0.95), 2),
            "too_dark": False,
            "occluded": False,
            "recommendation": "pass",
            "provider": "mock",
        }
    prompt = (
        "Analyze this selfie image. Return JSON: face_detected (bool), single_face (bool), "
        "selfie_quality_score (0..1), too_dark (bool), occluded (bool), "
        "looking_at_camera (bool), printed_or_screen_replay (bool), "
        "recommendation (pass|warn|fail), notes (string)."
    )
    out = _ask_vision_json(prompt, [image_path])
    out["provider"] = "openai"
    return out


# ----- Face match -----------------------------------------------------------

def face_match(document_image: str, selfie_image: str, threshold: float = 0.75) -> dict:
    if not _openai_enabled():
        score = round(random.uniform(0.78, 0.95), 2)
        return {
            "face_match_score": score,
            "same_person_likely": score >= threshold,
            "threshold_used": threshold,
            "recommendation": "pass" if score >= threshold else "fail",
            "provider": "mock",
        }
    prompt = (
        "Compare the face in the first image (identity document) with the face in the second "
        "image (selfie). Return JSON: face_match_score (0..1 estimated similarity), "
        "same_person_likely (bool), confidence (0..1), reasoning (string)."
    )
    out = _ask_vision_json(prompt, [document_image, selfie_image])
    try:
        score = float(out.get("face_match_score") or 0)
    except Exception:
        score = 0.0
    out["face_match_score"] = score
    out["threshold_used"] = threshold
    out["recommendation"] = "pass" if score >= threshold else "fail"
    out["same_person_likely"] = bool(out.get("same_person_likely")) and score >= threshold
    out["provider"] = "openai"
    return out


# ----- Liveness --------------------------------------------------------------

LIVENESS_CHALLENGES = ["turn_left", "turn_right", "blink", "smile", "nod"]


def make_liveness_challenge() -> list[str]:
    return random.sample(LIVENESS_CHALLENGES, k=2)


def verify_liveness(challenge: list[str], frame_paths: list[str], threshold: float = 0.75) -> dict:
    if not frame_paths:
        return {"challenge": challenge, "passed": False, "liveness_score": 0.0,
                "reason": "No frames", "provider": "none"}
    if not _openai_enabled():
        score = round(random.uniform(0.78, 0.95), 2)
        return {
            "challenge": challenge,
            "passed": score >= threshold,
            "liveness_score": score,
            "provider": "mock",
        }
    prompt = (
        "You are checking a liveness challenge for KYC. The user was asked to perform these "
        f"actions in order: {challenge}. The following images are frames captured during the "
        "challenge (in order). Determine if a live human likely performed the actions. Return JSON: "
        "liveness_score (0..1), passed (bool), spoof_detected (bool), "
        "actions_observed (list of strings), notes (string)."
    )
    out = _ask_vision_json(prompt, frame_paths[:6])  # cap frames sent
    try:
        score = float(out.get("liveness_score") or 0)
    except Exception:
        score = 0.0
    out["liveness_score"] = score
    out["challenge"] = challenge
    out["passed"] = bool(out.get("passed")) and score >= threshold
    out["provider"] = "openai"
    return out


# ----- AI summary -----------------------------------------------------------

def ai_summary(checks: dict, risk: dict, decision: str) -> dict:
    reasons: list[str] = []
    if checks.get("document_validation", {}).get("expired"):
        reasons.append("Document is expired")
    else:
        reasons.append("Document not expired")
    if checks.get("face_match", {}).get("same_person_likely"):
        reasons.append("Face match passed")
    else:
        reasons.append("Face match did not pass")
    if checks.get("liveness", {}).get("passed"):
        reasons.append("Liveness passed")
    else:
        reasons.append("Liveness did not pass")
    if checks.get("document_validation", {}).get("mrz_valid"):
        reasons.append("MRZ checksum valid")

    base = {
        "risk_level": risk.get("risk_level"),
        "recommended_status": decision,
        "reasons": reasons,
    }
    if not _openai_enabled():
        base["summary"] = (
            f"Automated review produced a {risk.get('risk_level')} risk. "
            f"Recommended status: {decision}."
        )
        base["provider"] = "mock"
        return base
    try:
        client = _openai_client()
        prompt = (
            "Write a short (max 60 words) plain-English summary of a KYC verification "
            "outcome based on these signals. Do not make a legal decision. JSON only with "
            'a single key "summary".'
        )
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "You output strict JSON only."},
                {"role": "user", "content": prompt + "\n\n" + json.dumps({"checks": checks, "risk": risk, "decision": decision})},
            ],
            response_format={"type": "json_object"},
            temperature=0.2,
        )
        data = json.loads(resp.choices[0].message.content or "{}")
        base["summary"] = data.get("summary", "")
        base["provider"] = "openai"
    except Exception as e:
        base["summary"] = f"Automated review: {decision} ({risk.get('risk_level')} risk)."
        base["provider"] = f"openai_error:{e.__class__.__name__}"
    return base
