#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
. backend/.venv/bin/activate
(cd backend && uvicorn app.main:app --reload --port 8000) &
(cd frontend && NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev) &
wait
