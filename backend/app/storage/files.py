import hashlib
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from jose import jwt

from ..config import settings

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
MAX_BYTES = 10 * 1024 * 1024  # 10MB


def _ext_for(mime: str) -> str:
    return {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(mime, ".bin")


def safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]", "_", name)[:100]


def store_bytes(content: bytes, mime: str, session_id: str, kind: str) -> dict:
    if mime not in ALLOWED_MIME:
        raise ValueError(f"Unsupported mime type: {mime}")
    if len(content) > MAX_BYTES:
        raise ValueError("File too large")
    sub = Path(settings.UPLOAD_DIR) / session_id
    sub.mkdir(parents=True, exist_ok=True)
    fname = f"{kind}_{uuid.uuid4().hex}{_ext_for(mime)}"
    full = sub / fname
    full.write_bytes(content)
    return {
        "path": str(full),
        "rel": f"{session_id}/{fname}",
        "sha256": hashlib.sha256(content).hexdigest(),
        "size": len(content),
        "mime": mime,
    }


def signed_url(rel: str, ttl_minutes: int = 60) -> str:
    payload = {
        "rel": rel,
        "exp": datetime.now(tz=timezone.utc) + timedelta(minutes=ttl_minutes),
    }
    tok = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALG)
    return f"/api/files/{tok}"


def resolve_signed(token: str) -> Path:
    payload = jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALG])
    rel = payload["rel"]
    full = Path(settings.UPLOAD_DIR) / rel
    if not full.is_file():
        raise FileNotFoundError(rel)
    return full
