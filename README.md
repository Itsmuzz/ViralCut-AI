# ViralCut AI

Turn long videos into short clips: upload → transcript → AI picks moments → edit → FFmpeg renders MP4.

**Personal-use setup:** this project now supports a local single-user mode with no login. It is intended to run on your own device (for example Android + Termux), not as a public hosted service.

## Local personal mode (no login)

```bash
pkg install -y git python nodejs-lts ffmpeg
gh repo clone Itsmuzz/ViralCut-AI && cd ViralCut-AI
./scripts/termux-setup.sh
./scripts/dev.sh
```

Open `http://127.0.0.1:3000` in the browser on the same device. Personal mode uses one local data owner and keeps projects in the local SQLite database and files under `backend/data` (or configured DATA_DIR). No account, username, JWT, Supabase, or sign-in screen is needed.

**Security:** personal mode bypasses API authentication. The dev script binds both servers to loopback. Do not deploy this mode to Render, a VPS, public Wi-Fi, or any publicly reachable host. For a public deployment, turn `PERSONAL_MODE=false` and implement proper authentication first.

## Features

- Video upload with extension, size and ffprobe content validation
- Transcript import/edit/export and optional Whisper-compatible transcription
- AI provider manager for OpenRouter, Gemini, OpenAI, Groq and custom OpenAI-compatible APIs
- AI highlight detection with transcript timestamp validation
- FFmpeg clip rendering, aspect ratios, crop/zoom, fades, volume and burned-in captions
- Local SQLite persistence, project management and export/download flow

## Limitations

- YouTube import inspects public metadata only; it does not download video files.
- Real AI-provider keys and full browser end-to-end flows still need testing on your device.
- Jobs run in-process; a server restart interrupts active jobs.
- Local disk is used; back up your data directory.
- Background-music upload UI, speaker diarization, face tracking and smart reframe are not implemented.

## Development

Backend: `cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements-dev.txt && PERSONAL_MODE=true uvicorn app.main:app --host 127.0.0.1 --port 8000`

Frontend: `cd frontend && npm install && NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 npm run dev -- --hostname 127.0.0.1`

Backend tests: `cd backend && pytest`.

## Responsible use

Only import media you own or are authorised to use. ViralCut does not bypass DRM, private-video restrictions or platform access controls, and does not download from YouTube.
