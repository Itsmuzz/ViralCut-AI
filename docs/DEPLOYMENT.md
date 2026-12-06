# Deployment

## Recommended: local personal use

Run `./scripts/termux-setup.sh`, then `./scripts/dev.sh`, and open `http://127.0.0.1:3000` on the same device. This enables the single-user personal mode with no login and stores data locally.

**Do not expose personal mode to the internet.** It intentionally bypasses API authentication. The provided dev script binds the backend and frontend to loopback only.

## Public hosting (not configured for personal mode)

Before any public deployment:
- Set `PERSONAL_MODE=false`.
- Implement a real authentication provider and validate its access tokens.
- Set strong production `JWT_SECRET`, `ENCRYPTION_KEY`, and `DOWNLOAD_SIGNING_SECRET`.
- Configure exact CORS origins.
- Move SQLite/local disk to PostgreSQL and persistent object storage.
- Move rendering/transcription to a durable worker.

The Render blueprint is only a starting point. Do not deploy the personal-mode configuration to Render or a public VPS.
