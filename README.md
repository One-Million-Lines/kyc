# VerifyFlow

A SaaS for remote identity verification (KYC). Built end-to-end as a real
working MVP per `prompt.txt`.

The architecture follows the spec: multi-tenant FastAPI backend with a
pluggable AI provider layer, a Vite + React + Tailwind frontend, mobile-first
public verification flow (document capture, selfie, liveness), automatic risk
scoring and decision engine, manual review queue, audit logs, API keys, signed
webhooks (HMAC) and an external API.

## Tech stack

- **Backend**: Python 3.10+, FastAPI, SQLAlchemy, SQLite by default (Postgres ready via `DATABASE_URL`).
- **Frontend**: React 18, Vite, TypeScript, Tailwind, React Router.
- **AI/Vision**: OpenAI `gpt-4o-mini` (vision) used for OCR, document
  validation, face match, liveness analysis and AI summary. When
  `OPENAI_API_KEY` is empty, every provider falls back to a deterministic mock
  so the entire flow works without paid services.
- **Storage**: local filesystem under `backend/data/uploads` with signed JWT
  URLs (`/api/files/<token>`). Replace with S3/MinIO by swapping
  `backend/app/storage/files.py`.
- **Background processing**: FastAPI `BackgroundTasks` (suitable for the MVP).
  The processing function is pure and can be wired into Celery/RQ/Dramatiq
  without changes.

## Quick start

```bash
./run-dev.sh
```

This installs backend & frontend dependencies, seeds a demo organization, and
starts both servers:

- API:      http://127.0.0.1:8080  (docs at `/docs`)
- Admin UI: http://127.0.0.1:5173

**Demo login**

```
email:    demo@example.com
password: demo1234
```

To enable real OpenAI vision providers, set `OPENAI_API_KEY` in `backend/.env`.

## Manual setup

```bash
# Backend
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m app.seed
uvicorn app.main:app --reload --port 8080

# Frontend (in another terminal)
cd frontend
npm ci --include=dev
npm run dev
```

## Environment variables

See `backend/.env.example`. Key vars:

| Var | Purpose |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy URL. Default `sqlite:///./data/verifyflow.db`. Use `postgresql+psycopg2://…` for Postgres. |
| `JWT_SECRET` | Token signing secret. Override in production. |
| `FRONTEND_URL` | Base URL used to build public verification links. |
| `UPLOAD_DIR` | Where uploaded images are stored. |
| `CLAMAV_*` | Optional ClamAV daemon connection. Scanning is disabled by default. |
| `SENTRY_*` | Optional Sentry DSN, environment, release and trace sampling. |
| `OTEL_*` | Optional OpenTelemetry service name and OTLP HTTP trace exporter. |
| `OPENAI_API_KEY` | Enables real vision providers. Empty = mock providers. |
| `SMTP_*` | SMTP credentials for verification emails. If empty, emails are logged. |

For ClamAV, run a `clamd` daemon separately and set `CLAMAV_ENABLED=true`.
Uploads are sent to ClamAV before being stored; if ClamAV is enabled but
unavailable, the API returns `503` rather than accepting an unscanned file.
For tracing, set an OpenTelemetry OTLP HTTP endpoint. Sentry and OpenTelemetry
can be enabled independently and are both disabled for local development by
default.

## End-user flow

A business admin creates a verification → gets a one-time link
(`/v/<token>`). The end user opens the link on their phone:

1. Welcome + privacy notice.
2. Consent.
3. Document front (camera/upload).
4. Document back (if required by flow).
5. Selfie.
6. Liveness challenge (two random actions, 6 frames captured).
7. Review thumbnails.
8. Submit → status auto-polls until decision.

The backend then runs the pipeline:

```
document_quality → ocr → document_validation
selfie_quality   → face_match → liveness
                ↓
        risk score (0..100)
                ↓
        decision engine
        (approve | reject | manual_review)
                ↓
        webhook delivery
```

## API endpoints

| Auth | Endpoints |
| --- | --- |
| Public | `GET /api/health`, `POST /api/auth/register`, `POST /api/auth/login` |
| User (Bearer JWT) | `GET /api/auth/me`, CRUD `/api/verification-flows`, CRUD `/api/verifications`, `POST .../approve|reject`, `GET /api/dashboard`, CRUD `/api/api-keys`, CRUD `/api/webhooks` |
| End user (session token) | `GET/POST /api/public/verify/{token}/...` |
| External API (X-Api-Key) | `POST /api/v1/verification-sessions`, `GET /api/v1/verification-sessions/{id}` |

OpenAPI docs: http://127.0.0.1:8080/docs

### Create a session via external API

```bash
curl -X POST http://127.0.0.1:8080/api/v1/verification-sessions \
  -H "X-Api-Key: vf_..." \
  -H "Content-Type: application/json" \
  -d '{"end_user_name":"Jane","end_user_email":"jane@example.com","external_reference":"order_12345"}'
```

## Webhooks

Configure webhooks under **Webhooks** in the admin UI. Each event POST is
signed with HMAC-SHA256:

```
X-VerifyFlow-Signature: sha256=<hex>
X-VerifyFlow-Event: verification.approved
```

Verify in your handler:

```python
import hashlib, hmac
expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
assert hmac.compare_digest(f"sha256={expected}", request.headers["X-VerifyFlow-Signature"])
```

Events: `verification.created`, `verification.opened`, `verification.submitted`,
`verification.approved`, `verification.rejected`, `verification.manual_review`,
`verification.expired`.

## AI provider abstraction

All provider functions live in `backend/app/processing/providers.py` and each
exposes the same dict shape as the spec. Swap a provider by editing one
function — for example replace `run_ocr` with `pytesseract`, Google Vision,
Azure Document Intelligence, etc.

## Security notes

- Verification tokens are 32-byte URL-safe random values; only the SHA-256
  hash is stored.
- Passwords hashed with bcrypt; sessions use JWT (HS256).
- API keys hashed with SHA-256, only the prefix is shown after creation.
- File uploads: server-side MIME and size checks (10MB max), verified image
  decoding, optional ClamAV scanning, EXIF/metadata removal by re-encoding,
  server-generated filenames and short-lived signed URLs.
- Every admin endpoint scopes queries by `organization_id`.
- Webhook payloads are HMAC-signed with a per-webhook secret.

## Roadmap / production hardening TODOs

- [ ] Switch background processing to Celery/Dramatiq + Redis for scale.
- [ ] Replace local file storage with S3/MinIO (swap `storage/files.py`).
- [ ] Run real Postgres + Alembic migrations.
- [ ] Add rate limiting (e.g. SlowAPI) for login + public token endpoints.
- [ ] Retention job to purge raw images after N days.
- [x] Antivirus scan on upload (ClamAV) and EXIF stripping.
- [ ] Webhook retry worker with exponential backoff.
- [ ] Password reset, email verification, SSO.
- [x] Sentry/OpenTelemetry instrumentation.
