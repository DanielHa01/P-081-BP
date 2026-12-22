# Full local MVP in Docker

Approved basis: the Docker plan accepted in the conversation on 26 November 2026.

## Intent and approach

Run the existing React/FastAPI application from `http://localhost:8080/login` with Docker Desktop and a browser. Use built React assets served by Nginx, an integrated single-worker voice API, PostgreSQL, Firebase Auth Emulator, and the existing Valhalla engine. A one-shot init service applies migrations and seeds demo data. A Vite development container was considered; the built frontend is the default because this task prioritizes running the MVP over hot reload.

## Requirements

- One daily command: `docker compose up -d --build --wait` after first-time configuration and routing tile preparation.
- Browser REST and voice use the public web origin; Docker service names are internal only. Preserve WS ticket, Origin, consent and idempotency checks.
- Emulator hostname is server-configured, defaults to loopback outside Docker, and cannot enable emulator authentication in production or for non-demo projects.
- Keep root `.env` and existing credentials; first-time setup fills missing local secrets/accounts without displaying them. Copy only the public browser Mapbox token when available.
- Mount Google ADC read-only, preserve Google/Groq usage ledgers, and keep provider credentials out of images and frontend assets.
- Persist PostgreSQL, emulator users, voice usage, and routing tiles. Normal shutdown never deletes data. Seed does not release allocated vehicles.
- Reuse the current Valhalla volume/project and preserve the pilot Compose workflow and AI logging hooks.
- Show accurate emulator guidance on the built login page. Production assets keep live gateways and exclude `/dev/login`.
- No new booking behavior, live dispatch integration, contract changes, commits, pushes or deployment.

## Verification

Exercise configured emulator routing and production restrictions; check Compose/config/builds; start all services; verify `/login`, `/ready`, OTP request/verification, persisted data after restart and the WebSocket handshake through Nginx. Run affected frontend checks and backend regression tests. Distinguish live infrastructure/auth checks, provider-fixture business checks and actual STT/TTS/Mapbox/Groq verification.
