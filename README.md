# ViralCut AI

Turn long videos into short clips: upload → transcript → AI picks moments → edit → FFmpeg renders MP4.

**Status: v0.1 — working core workflow.** See "What works / what doesn't" before relying on anything.

## What works (tested)

- Auth (JWT), per-user isolation on every resource, rate limiting, signed time-limited download links
- Project create / rename / duplicate / delete / reopen
- Video upload with extension + size + content (ffprobe) validation; duration and resolution detection
- YouTube URL validation + public oEmbed metadata (no media download — by design)
- Transcript import (SRT, VTT, JSON, `mm:ss text`), editing, SRT export
- Auto-transcription: local faster-whisper (optional install) or any Whisper-compatible API
- Provider manager: OpenRouter, Gemini, OpenAI, Groq, custom OpenAI-compatible. Keys encrypted at rest, never returned. Live model listing, manual model IDs, per-task models, default + fallback
- AI highlight detection: model output is validated; timestamps must match the transcript or the clip is rejected. Weighted 0–100 score labelled as an AI estimate
- FFmpeg rendering: trim, 9:16 / 16:9 / 1:1 / 4:5, crop focus, zoom, fades, volume, text overlays, burned-in ASS captions (7 templates, word highlighting when word timestamps exist), 720p / 1080p / source, fps, quality
- Frontend (Next.js): all 12 pages, responsive, collapsible sidebar, toasts, empty/loading/error states

**Test status:** 37 backend tests pass, including a real upload → transcript → analysis → render → signed download run (`cd backend && pytest`). Frontend type-checks and builds. The AI calls are tested against mocked HTTP; **no real provider key has been exercised**, and the UI has not been tested in a live browser.

## Not implemented yet (be aware)

| Item | State |
|---|---|
| Supabase PostgreSQL / Cloudflare R2 | v0.1 uses SQLite + local disk behind `app/core/db.py`. Swap needed for multi-instance production |
| Separate Redis worker | Jobs run in-process (FastAPI background tasks). Not durable across restarts; no automatic retry (re-POST to retry) |
| Background music | Backend supports it (`music_path`), but there is no upload endpoint/UI yet |
| Face tracking / speaker crop / auto-zoom / smart reframe | Manual crop focus + zoom only. Silence and scene detection exist as functions (`media/ffmpeg.py`) but are not wired to the UI |
| Duplicate-clip detection | Overlap-based dedupe within one analysis only |
| Speaker labels | Stored if the transcript has them; no diarization |
| Transitions | Fades only |
| Supabase Auth | Dev login only (disabled when `APP_ENV=production`). Production needs Supabase JWTs — `verify_token` already checks HS256 JWTs with `JWT_SECRET` |
| Rate limiter | In-memory (single instance) |
| Deployment | Workflows and configs are written but **never run** — nothing has been deployed or verified |

## Quick start (Linux / macOS / WSL)

```bash
cp .env.example .env
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
uvicorn app.main:app --reload            # http://localhost:8000/docs
# new terminal
cd frontend && npm install && NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev   # http://localhost:3000
```

Needs `ffmpeg` and `ffprobe` on PATH. Or: `docker compose up`.

## Android / Termux (no desktop needed)

```bash
pkg install -y git gh
gh auth login                                  # GitHub CLI, choose HTTPS + browser/token
gh repo clone Itsmuzz/ViralCut-AI && cd ViralCut-AI
./scripts/termux-setup.sh                      # installs python, node, ffmpeg, deps
./scripts/dev.sh                               # backend :8000, frontend :3000
# open http://localhost:3000 in the phone browser
git add -A && git commit -m "message" && git push
```

Short clips render fine on a phone; long/1080p renders and Whisper transcription are slow — use a server for those.

## Deploy

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). Summary: frontend → GitHub Pages or Vercel; backend (Docker, includes FFmpeg + fonts) → Render/Fly/VPS. **GitHub Actions is for build/test/deploy only — never run rendering there.**

## Security notes

API keys are sent to the backend once, encrypted with Fernet, and only a masked hint is ever returned. Custom provider URLs must be public https (private/loopback IPs rejected, DNS-checked). The server never fetches user-supplied media URLs. Uploads are probed with ffprobe, size-capped and auto-deleted after `TEMP_FILE_TTL_HOURS` (cleanup runs at startup). Mock mode is refused in production. Production start-up fails if secrets are unset.

## API

Interactive docs at `/docs` in development. Main routes: `/api/projects`, `/api/videos/upload`, `/api/videos/youtube/inspect`, `/api/transcription/{import,start}`, `/api/providers[/test|/models]`, `/api/clips/{analyze,render}`, `/api/exports[/{id}[/download]]`, `/api/jobs/{id}`.

## Responsible use

Only import media you own or are authorised to use. ViralCut does not bypass DRM, private-video restrictions or platform access controls, and does not download from YouTube.
