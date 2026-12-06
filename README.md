# ViralCut AI

Turn long videos into short clips: upload → transcript → AI picks moments → edit → FFmpeg renders MP4.

**Status: v0.1 — working core workflow; not production-ready.** Read the limitations below before relying on it.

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
- Frontend (Next.js): 12 pages, responsive layout, sidebar, toasts, and loading/error states

**Automated checks:** backend tests and frontend type-check/build passed in the latest CI run. AI-provider calls use mocked HTTP; no real provider key or live-browser end-to-end test has been verified.

## Not production-ready yet

| Item | Current state |
|---|---|
| Production authentication | Supabase Auth integration is not implemented. Dev login is disabled in production builds. |
| Backend hosting | Render configuration exists, but no live backend URL/deployment has been verified. |
| GitHub Pages | Static frontend build works. The earlier custom deploy attempt failed because Pages had not yet been enabled; Pages was subsequently enabled and GitHub's built-in Pages workflow succeeded. This does **not** verify the app's backend or sign-in. |
| Backend URL | Set the repository variable `API_URL` for the Pages workflow (same value as `NEXT_PUBLIC_API_URL`). Without it, the production frontend displays a clear configuration error rather than calling localhost. |
| Database / storage | v0.1 uses SQLite + local disk. Multi-instance production requires PostgreSQL + object storage. |
| Job processing | Jobs run in-process (FastAPI background tasks), not a durable worker; no automatic retry. |
| Rate limiting | In-memory; use a shared store for multiple backend instances. |
| Additional features | No background-music upload UI, speaker diarization, face tracking, smart reframe, or transitions beyond fades. |

## Quick start (Linux / macOS / WSL)

```bash
cp .env.example .env
cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt
uvicorn app.main:app --reload
# New terminal
cd frontend && npm install && NEXT_PUBLIC_API_URL=http://localhost:8000 npm run dev
```

Needs `ffmpeg` and `ffprobe` on PATH. Or run `docker compose up`.

## Android / Termux

```bash
pkg install -y git gh
gh auth login
gh repo clone Itsmuzz/ViralCut-AI && cd ViralCut-AI
./scripts/termux-setup.sh
./scripts/dev.sh
# Open http://localhost:3000 in the phone browser
```

Short clips render fine on a phone; long/1080p renders and Whisper transcription are slow — use a server for those.

## Deploy

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). The frontend can be built for GitHub Pages or Vercel. The backend needs a separate Docker host (Render/Fly/VPS), production secrets, a real database/storage plan, and production authentication. GitHub Actions is for build/test/deploy only — never run rendering there.

## Security notes

API keys are sent to the backend once, encrypted there, and only a masked hint is returned. Custom provider URLs must be public HTTPS (private/loopback IPs rejected, DNS-checked). The server never fetches user-supplied media URLs. Uploads are probed with ffprobe, size-capped and auto-deleted after `TEMP_FILE_TTL_HOURS` (cleanup runs at startup). Mock mode is refused in production. Production startup fails if secrets are unset.

## API

Interactive docs at `/docs` in development. Main routes: `/api/projects`, `/api/videos/upload`, `/api/videos/youtube/inspect`, `/api/transcription/{import,start}`, `/api/providers[/test|/models]`, `/api/clips/{analyze,render}`, `/api/exports[/{id}[/download]]`, `/api/jobs/{id}`.

## Responsible use

Only import media you own or are authorised to use. ViralCut does not bypass DRM, private-video restrictions or platform access controls, and does not download from YouTube.
