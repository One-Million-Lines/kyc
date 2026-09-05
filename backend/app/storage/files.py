import hashlib
import io
import os
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import clamd
from jose import jwt
from opentelemetry import trace
from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import settings

ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp"}
MAX_BYTES = 10 * 1024 * 1024  # 10MB
MAX_IMAGE_PIXELS = 40_000_000
IMAGE_FORMATS = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/webp": "WEBP",
}
tracer = trace.get_tracer(__name__)


class InvalidImageError(ValueError):
    """Raised when uploaded bytes are not the declared image type."""


class MalwareDetectedError(ValueError):
    """Raised when ClamAV reports a malicious upload."""

    def __init__(self, signature: str):
        super().__init__("Malware detected")
        self.signature = signature


class AntivirusUnavailableError(RuntimeError):
    """Raised when an enabled antivirus scanner cannot complete a scan."""


def _ext_for(mime: str) -> str:
    return {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}.get(mime, ".bin")


def safe_filename(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]", "_", name)[:100]


def scan_with_clamav(content: bytes) -> None:
    """Scan original upload bytes when ClamAV integration is enabled."""
    if not settings.CLAMAV_ENABLED:
        return

    with tracer.start_as_current_span("upload.antivirus_scan") as span:
        try:
            client = clamd.ClamdNetworkSocket(
                host=settings.CLAMAV_HOST,
                port=settings.CLAMAV_PORT,
                timeout=settings.CLAMAV_TIMEOUT_SECONDS,
            )
            response = client.scan_stream(io.BytesIO(content))
        except (clamd.ClamdError, OSError) as exc:
            raise AntivirusUnavailableError("Antivirus scanner is unavailable") from exc

        result = response.get("stream") if isinstance(response, dict) else None
        if not isinstance(result, tuple) or len(result) < 2:
            raise AntivirusUnavailableError("Antivirus scanner returned an invalid response")

        status, detail = result[0], result[1]
        span.set_attribute("upload.antivirus.status", str(status))
        if status == "FOUND":
            raise MalwareDetectedError(str(detail))
        if status != "OK":
            raise AntivirusUnavailableError(f"Antivirus scan failed: {status}")


def sanitize_image(content: bytes, mime: str) -> bytes:
    """Validate an image and re-encode it without EXIF or other embedded metadata."""
    expected_format = IMAGE_FORMATS.get(mime)
    if not expected_format:
        raise InvalidImageError("Unsupported image type")

    with tracer.start_as_current_span("upload.metadata_strip") as span:
        try:
            with Image.open(io.BytesIO(content)) as source:
                if source.format != expected_format:
                    raise InvalidImageError("Uploaded content does not match its MIME type")
                if source.width * source.height > MAX_IMAGE_PIXELS:
                    raise InvalidImageError("Image dimensions are too large")

                image = ImageOps.exif_transpose(source)
                image.load()
                output = io.BytesIO()
                save_options: dict = {"format": expected_format, "exif": b""}
                if expected_format == "JPEG":
                    save_options["quality"] = 95
                elif expected_format == "WEBP":
                    save_options.update(quality=95, method=4)
                image.save(output, **save_options)
                sanitized = output.getvalue()
        except InvalidImageError:
            raise
        except (
            Image.DecompressionBombError,
            UnidentifiedImageError,
            OSError,
            SyntaxError,
            ValueError,
        ) as exc:
            raise InvalidImageError("Uploaded file is not a valid image") from exc

        if len(sanitized) > MAX_BYTES:
            raise InvalidImageError("Sanitized image is too large")
        span.set_attribute("upload.bytes.original", len(content))
        span.set_attribute("upload.bytes.sanitized", len(sanitized))
        return sanitized


def store_bytes(content: bytes, mime: str, session_id: str, kind: str) -> dict:
    """Scan, sanitize, and atomically persist an uploaded image."""
    if mime not in ALLOWED_MIME:
        raise ValueError(f"Unsupported mime type: {mime}")
    if len(content) > MAX_BYTES:
        raise ValueError("File too large")

    scan_with_clamav(content)
    content = sanitize_image(content, mime)

    sub = Path(settings.UPLOAD_DIR) / session_id
    sub.mkdir(parents=True, exist_ok=True)
    fname = f"{kind}_{uuid.uuid4().hex}{_ext_for(mime)}"
    full = sub / fname
    temporary = full.with_suffix(f"{full.suffix}.tmp")
    temporary.write_bytes(content)
    os.replace(temporary, full)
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
