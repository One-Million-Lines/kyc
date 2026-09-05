import logging
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .config import settings
from .database import Base, engine
from .observability import initialize_observability, instrument_app
from . import models  # noqa: F401  (register models)
from .auth.routes import router as auth_router
from .verification.routes import router as verif_router
from .verification.public_routes import router as public_router
from .api_keys.routes import router as keys_router
from .webhooks.routes import router as hooks_router
from .public_api.routes import router as external_router
from .storage.files import resolve_signed

logging.basicConfig(level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")

Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
Base.metadata.create_all(bind=engine)

initialize_observability()
app = FastAPI(title="VerifyFlow API", version="0.1.0")
instrument_app(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.FRONTEND_URL, "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"status": "ok",
            "openai_configured": bool(settings.OPENAI_API_KEY)}


@app.get("/api/files/{token}")
def get_file(token: str):
    try:
        path = resolve_signed(token)
    except FileNotFoundError:
        raise HTTPException(404, "File not found")
    except Exception:
        raise HTTPException(401, "Invalid file token")
    return FileResponse(path)


app.include_router(auth_router)
app.include_router(verif_router)
app.include_router(public_router)
app.include_router(keys_router)
app.include_router(hooks_router)
app.include_router(external_router)
