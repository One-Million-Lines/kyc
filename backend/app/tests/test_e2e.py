"""End-to-end tests using mock providers. Run from backend/ with `pytest`."""
import io
import os
import tempfile
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("vf")
    os.environ["DATABASE_URL"] = f"sqlite:///{tmp/'vf.db'}"
    os.environ["UPLOAD_DIR"] = str(tmp / "uploads")
    os.environ["OPENAI_API_KEY"] = ""  # force mock
    # reset modules so settings re-load
    for mod in list([m for m in list(__import__('sys').modules) if m.startswith('app')]):
        del __import__('sys').modules[mod]
    from app.main import app  # noqa: E402
    return TestClient(app)


def _img_bytes() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (320, 200), "white").save(buf, format="JPEG")
    return buf.getvalue()


def _email():
    return f"u{uuid.uuid4().hex[:8]}@example.com"


def test_register_login_create_and_process(client):
    email = _email()
    r = client.post("/api/auth/register", json={
        "organization_name": "TestOrg", "full_name": "T U",
        "email": email, "password": "verysecret",
    })
    assert r.status_code == 200, r.text
    token = r.json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    me = client.get("/api/auth/me", headers=h).json()
    assert me["email"] == email

    # create verification
    r = client.post("/api/verifications", json={"end_user_name": "Jane"}, headers=h)
    assert r.status_code == 200, r.text
    vurl = r.json()["verification_url"]
    sid = r.json()["id"]
    tok = vurl.rsplit("/", 1)[-1]
    assert tok

    # public get
    pub = client.get(f"/api/public/verify/{tok}").json()
    assert pub["business_name"] == "TestOrg"

    # consent + uploads
    assert client.post(f"/api/public/verify/{tok}/consent").status_code == 200
    invalid_upload = client.post(
        f"/api/public/verify/{tok}/document-front",
        files={"file": ("fake.jpg", b"not-an-image", "image/jpeg")},
    )
    assert invalid_upload.status_code == 415

    img = _img_bytes()
    files = {"file": ("doc.jpg", img, "image/jpeg")}
    assert client.post(f"/api/public/verify/{tok}/document-front", files=files).status_code == 200
    files = {"file": ("doc.jpg", img, "image/jpeg")}
    assert client.post(f"/api/public/verify/{tok}/document-back", files=files).status_code == 200
    files = {"file": ("selfie.jpg", img, "image/jpeg")}
    assert client.post(f"/api/public/verify/{tok}/selfie", files=files).status_code == 200

    assert client.post(f"/api/public/verify/{tok}/liveness/start").status_code == 200
    files = [("frames", ("f.jpg", img, "image/jpeg"))]
    assert client.post(f"/api/public/verify/{tok}/liveness/submit", files=files).status_code == 200

    r = client.post(f"/api/public/verify/{tok}/submit")
    assert r.status_code == 200

    # detail
    detail = client.get(f"/api/verifications/{sid}", headers=h).json()
    assert detail["status"] in ("approved", "rejected", "manual_review")
    assert detail["result"] is not None


def test_invalid_token(client):
    assert client.get("/api/public/verify/notarealtoken").status_code == 404


def test_upload_reencoding_removes_exif_and_rejects_mime_spoof(client):
    from app.storage.files import InvalidImageError, sanitize_image

    exif = Image.Exif()
    exif[0x010F] = "Private Camera"
    source = io.BytesIO()
    Image.new("RGB", (320, 200), "white").save(source, format="JPEG", exif=exif)

    sanitized = sanitize_image(source.getvalue(), "image/jpeg")
    with Image.open(io.BytesIO(sanitized)) as image:
        assert dict(image.getexif()) == {}

    with pytest.raises(InvalidImageError):
        sanitize_image(source.getvalue(), "image/png")


def test_clamav_blocks_infected_upload(client, monkeypatch):
    from app.storage import files

    class InfectedScanner:
        """Minimal scanner response used to exercise the security boundary."""

        def scan_stream(self, _stream):
            return {"stream": ("FOUND", "Eicar-Test-Signature")}

    monkeypatch.setattr(files.settings, "CLAMAV_ENABLED", True)
    monkeypatch.setattr(
        files.clamd,
        "ClamdNetworkSocket",
        lambda **_kwargs: InfectedScanner(),
    )

    with pytest.raises(files.MalwareDetectedError):
        files.scan_with_clamav(b"test upload")


def test_api_key_external_flow(client):
    email = _email()
    r = client.post("/api/auth/register", json={
        "organization_name": "ApiOrg", "full_name": "T", "email": email, "password": "verysecret",
    })
    h = {"Authorization": f"Bearer {r.json()['access_token']}"}
    k = client.post("/api/api-keys", json={"name": "test"}, headers=h).json()
    raw = k["api_key"]
    # use external API
    ext = client.post("/api/v1/verification-sessions",
                      headers={"X-Api-Key": raw}, json={"end_user_name": "X"})
    assert ext.status_code == 200, ext.text
    sid = ext.json()["id"]
    # get
    assert client.get(f"/api/v1/verification-sessions/{sid}",
                      headers={"X-Api-Key": raw}).status_code == 200
    # bad key
    assert client.post("/api/v1/verification-sessions",
                       headers={"X-Api-Key": "bad"}, json={}).status_code == 401


def test_decision_engine_rejects_expired_doc():
    from app.processing.decision_engine import calculate_risk, decide_final_status

    class FakeFlow:
        face_match_threshold = 0.75
        liveness_threshold = 0.75
        ocr_confidence_threshold = 0.8
        auto_approve_enabled = True

    checks = {
        "document_validation": {"expired": True, "document_valid": False, "mrz_valid": True, "tampering_risk": "low", "layout_match": True},
        "document_quality": {"recommendation": "pass", "blur_score": 0.1},
        "ocr": {"confidence": 0.9},
        "selfie_quality": {"recommendation": "pass", "single_face": True},
        "face_match": {"face_match_score": 0.9, "same_person_likely": True},
        "liveness": {"liveness_score": 0.9, "passed": True},
    }
    r = calculate_risk(checks, FakeFlow())
    assert r["risk_score"] >= 60
    assert decide_final_status(checks, r, FakeFlow()) == "rejected"


def test_webhook_signature_verification():
    import hashlib, hmac, json
    from app.security import hmac_sha256_hex
    secret = "whsec_abc"
    payload = {"event": "verification.approved"}
    body = json.dumps(payload).encode()
    sig = hmac_sha256_hex(secret, body)
    expected = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    assert sig == expected
