# Full Local MVP Docker Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax for tracking.

**Goal:** Start the full local MVP, including OTP login and integrated voice, using Docker Compose.

**Architecture:** Nginx serves built React assets and proxies REST/WebSocket traffic to a single-worker FastAPI service. PostgreSQL, Firebase Auth Emulator, Valhalla and persistent volumes run in the same Compose project; init performs migrations and seed.

**Tech Stack:** Existing Python/FastAPI, React/Vite/npm, Docker Compose, Nginx, PostgreSQL 16, pinned Firebase CLI and existing Valhalla image.

**Spec:** `docs/brainstorms/specs/2026-11-26-local-docker-spec.md`

## Global Constraints

- Preserve existing uncommitted changes, private env values, logging hooks and the pilot workflow.
- Public origin `http://localhost:8080`; voice URL `ws://localhost:8080/api/v1/voice-stream`.
- No production emulator, client-selected emulator endpoint, destructive volume cleanup or automatic fleet replenishment.
- No commits/push/deploy; work in the current checkout so existing credentials and Valhalla data remain available.

## Review Focus

- Separate browser URLs from container DNS; proxy both REST and the authenticated WebSocket path.
- Existing blank env values must be initialized without replacing nonempty secrets or printing them.
- Repeated initialization and restart must retain users, bookings, allocations and Firebase identities.
- Missing ADC/provider settings must produce actionable setup errors rather than fake success.
- Production-built login must describe emulator OTP correctly without enabling development role login.

### Task 1: Docker-aware emulator and login guidance

**Files:** `src/config.py`, `src/gsm/phone_auth.py`, backend emulator tests, `frontend/src/pages/auth/LoginPage.tsx`, frontend login test.

**Interfaces:** New `GSM_AUTH_EMULATOR_HOST` defaults to `127.0.0.1`; Compose supplies `auth-emulator`. Login reads the existing `/ready` capability on same-origin/loopback deployments.

- [x] Add/run a failing backend test for configured emulator routing and forbidden production/non-demo configurations.
- [x] Implement the hostname setting and retain existing issuer restrictions.
- [x] Add/run a failing login test for same-origin emulator detection; implement without changing layout or auth gateways.
- [x] Run scoped backend and frontend tests.

### Task 2: Compose, images, persistence and local helpers

**Files:** `docker-compose.yml`, `Dockerfile`, `.dockerignore`, `frontend/Dockerfile`, `scripts/docker/`, `.env.example`.

**Interfaces:** Root `.env` supplies credentials; Compose overrides internal URLs and public origins. Setup fills missing local secrets, seed identities and public Mapbox token. OTP helper accepts exactly one Vietnamese test number and returns only its emulator code.

- [x] Test setup preservation/idempotence and missing seed fields before implementation.
- [x] Implement the minimal setup helper, pinned emulator image/entrypoint and scoped OTP helper.
- [x] Build React with canonical OpenAPI, serve via Nginx with SPA fallback and WebSocket proxying; disable proxy access logs.
- [x] Define healthy dependencies, one-shot migration/seed, read-only ADC and persistent volumes. Keep existing routing tiles.
- [x] Validate Compose and build images; fix architecture/dependency failures in scope.

### Task 3: Run the stack and hand off

**Files:** README, local Docker runbook, FE/BE handoffs, context, design notes and documentation inventory.

**Interfaces:** First-time setup and tile build followed by `docker compose up -d --build --wait`; browser starts at `/login`.

- [x] Run setup against the existing local configuration without exposing secrets.
- [x] Verify healthy services, built login, real emulator OTP request/verification, WS upgrade/session-ready, init rerun and data persistence.
- [x] Run frontend check and affected backend checks; review changes and address material findings.
- [x] Record exact checks, any live-provider limits, daily commands and next reading points. Update this checklist with actual outcomes.

## Execution notes

Ruling: execute inline in the existing checkout. The user approved implementation of the supplied plan; no additional plan-approval or worktree-creation prompt is needed. Existing uncommitted documentation/launcher work is preserved. Any Docker daemon/network access uses the tool approval mechanism.

Ruling: reuse the runtime usage file lock and atomically keep the longer append-only history; reject divergent ledgers. Protect staging with a private host parent while allowing the configured non-root runtime UID to read the mounted subtree.

Ruling: pass PostgreSQL password separately through PGPASSWORD, validate public Mapbox tokens before browser builds, and use PyAV 18.1.1 after the pinned 18.1.0 was yanked.

Execution complete: all five long-running Docker services healthy, init exit 0; pip check passes; real emulator OTP API and Chromium UI sign-in pass; Nginx WS upgrade passes without inference. Container recreation preserves database counts, Firebase identities and usage hashes. Docker tests: 51 passed, 5 optional browser cases skipped, 4 subtests passed. Frontend: typecheck/lint/129 tests/build pass with Node 26 webstorage compatibility flag; image builds with Node 22. Reviewer approved after fixes. Live microphone/provider inference remains a manual acceptance step. No commits or deployment.
