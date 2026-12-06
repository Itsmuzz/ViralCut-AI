#!/data/data/com.termux/files/usr/bin/bash
# One-time Termux (Android, ARM64) setup for local development.
set -e
pkg update -y && pkg install -y git python nodejs-lts ffmpeg gh openssl
cd "$(dirname "$0")/.."
python -m venv backend/.venv && . backend/.venv/bin/activate
pip install -r backend/requirements-dev.txt
(cd frontend && npm install --no-audit --no-fund)
[ -f .env ] || cp .env.example .env
echo "Done. Start: ./scripts/dev.sh"
