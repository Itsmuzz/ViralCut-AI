# Deployment

> None of this has been executed yet. Treat it as a checklist and verify each step.

## 1. Secrets (never commit)
Generate: `python -c "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())"` for `ENCRYPTION_KEY`, and long random strings for `JWT_SECRET` and `DOWNLOAD_SIGNING_SECRET`. In production the app refuses to start with default secrets.

## 2. Backend (Docker host)
- **Render** (free web tier): New → Blueprint → select this repo (`render.yaml`). Set the env vars marked `sync: false`. `CORS_ORIGINS` = your frontend origin(s).
- Free tiers **sleep after inactivity** (first request can take ~30–60 s), have small CPU/RAM and **ephemeral disk**: uploads and exports vanish on restart. FFmpeg 1080p renders may exceed free CPU/time limits. For real use: a small VPS, or object storage + a paid worker.
- Verify: `curl https://<backend>/api/health` → `{"status":"ok","ffmpeg":true}`.

## 3. Frontend
- **GitHub Pages**: repo Settings → Pages → Source: GitHub Actions. Add repository *variable* `API_URL` (your backend URL). Push to `main`; `pages.yml` builds a static export under `/<repo-name>`.
- **Vercel**: import the repo, root directory `frontend`, env `NEXT_PUBLIC_API_URL`.
- Add the deployed origin to the backend `CORS_ORIGINS`.

## 4. Authentication
Dev login is disabled in production (`/api/auth/dev-login` → 404). Wire Supabase Auth: the backend accepts HS256 JWTs signed with `JWT_SECRET` whose `sub` is the user id (set `JWT_SECRET` to the Supabase JWT secret) and the frontend must obtain/attach that token (`setToken` in `frontend/lib/api.ts`). This integration is not built yet.

## 5. Database and storage (planned)
`app/core/db.py` exposes insert/get/list/update/delete scoped by `user_id`. Re-implement it against Supabase PostgreSQL (tables: projects, providers, jobs, exports, videos; JSON column + user_id with row-level security), and move file I/O in `api/routes.py` to Cloudflare R2 (S3 API) with presigned URLs.

## 6. Worker (planned)
Rendering/transcription currently run in the API process. Move `_run_render` and `_run_transcription` to a separate worker consuming a Redis queue, with persisted job rows (already stored in `jobs`/`exports`).
