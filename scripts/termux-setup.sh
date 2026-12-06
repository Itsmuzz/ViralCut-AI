#!/data/data/com.termux/files/usr/bin/bash
# One-time Termux (Android, ARM64) setup for local development.
set -e
pkg update -y
pkg install -y git python python-cryptography nodejs-lts ffmpeg gh openssl

cd "$(dirname "$0")/.."

# Termux's prebuilt cryptography package avoids an unsupported PyPI/Rust
# source build on Android. Recreate the venv so it can see Termux packages.
rm -rf backend/.venv
python -m venv --system-site-packages backend/.venv
. backend/.venv/bin/activate
pip install --no-build-isolation -r backend/requirements-dev.txt

(cd frontend && npm install --no-audit --no-fund)
[ -f .env ] || cp .env.example .env
echo "Done. Start: ./scripts/dev.sh"
