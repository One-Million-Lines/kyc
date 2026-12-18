#!/usr/bin/env bash
# Start backend and frontend together for local development.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

# Backend
if [ ! -d "$ROOT/backend/.venv" ]; then
  python3 -m venv "$ROOT/backend/.venv"
  "$ROOT/backend/.venv/bin/pip" install -q --upgrade pip
  "$ROOT/backend/.venv/bin/pip" install -q -r "$ROOT/backend/requirements.txt"
fi
[ -f "$ROOT/backend/.env" ] || cp "$ROOT/backend/.env.example" "$ROOT/backend/.env"
"$ROOT/backend/.venv/bin/python" -m app.seed 2>/dev/null || (cd "$ROOT/backend" && "$ROOT/backend/.venv/bin/python" -m app.seed)

# Frontend
if [ ! -d "$ROOT/frontend/node_modules" ]; then
  ( cd "$ROOT/frontend" && npm ci --include=dev )
fi

cleanup() { kill 0; }
trap cleanup EXIT INT TERM

( cd "$ROOT/backend" && "$ROOT/backend/.venv/bin/uvicorn" app.main:app --host 127.0.0.1 --port 8080 --reload ) &
( cd "$ROOT/frontend" && npm run dev -- --host 127.0.0.1 --port 5173 ) &
wait
