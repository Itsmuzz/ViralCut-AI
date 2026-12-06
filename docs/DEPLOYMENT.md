# Deployment

This is a deployment checklist, not a claim that the backend is already live. The frontend's static build and the GitHub Pages build workflow have passed; backend hosting, production authentication, and live end-to-end use remain unverified.

## 1. Secrets (never commit)

Generate an `ENCRYPTION_KEY` with:

```bash
python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"
```

Set long random values for `JWT_SECRET` and `DOWNLOAD_SIGNING_SECRET`. In production the app refuses to start with default secrets.

## 2. Backend (Docker host)

- **Render**: New → Blueprint → select this repo (`render.yaml`). Set the environment variables marked `sync: false`.
- Set `CORS_ORIGINS` to the exact deployed frontend origin.
- Render free web services sleep after inactivity and have ephemeral disk. Uploads/exports can disappear on restart; FFmpeg 1080p renders may exceed free CPU/time limits. For real use, add persistent/object storage and a durable worker or use a VPS.
- Verify: `curl https://<backend>/api/health` returns `{"status":"ok","ffmpeg":true}`.

## 3. Frontend

- **GitHub Pages**: Settings → Pages → Source: GitHub Actions. Add repository variable `API_URL` with the backend base URL (for example `https://your-service.onrender.com`, no trailing slash). The workflow passes it to `NEXT_PUBLIC_API_URL` at build time.
- **Vercel**: import the repo, set root directory to `frontend`, and add `NEXT_PUBLIC_API_URL` as an environment variable.
- Add the deployed frontend origin to backend `CORS_ORIGINS`.
- A successful static build or Pages deployment does not mean the backend or sign-in works.

## 4. Authentication — required before production use

Dev login is disabled in production. Supabase Auth integration is not implemented yet. Before enabling real users, wire the frontend to Supabase Auth, obtain a user access token, attach it as a Bearer token in `frontend/lib/api.ts`, and verify the backend's JWT validation against the Supabase project's signing configuration. Do not expose the development login in production.

## 5. Database and storage — required for reliable multi-instance hosting

v0.1 uses SQLite and local disk. Re-implement `app/core/db.py` against PostgreSQL with user-scoped rows/RLS, and move upload/export files to Cloudflare R2 or another S3-compatible object store with signed URLs.

## 6. Worker — recommended before heavy usage

Rendering/transcription currently run in the API process. Move `_run_render` and `_run_transcription` to a separate worker consuming a durable queue, with persisted job rows and retry handling.
