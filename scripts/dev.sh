#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
. backend/.venv/bin/activate
# Personal mode removes login only for this local development server.
# Keep the backend bound to loopback; do not expose it to a public network.
(cd backend && PERSONAL_MODE=true APP_ENV=development uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload) &
(cd frontend && NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev -- --hostname 127.0.0.1) &
wait
