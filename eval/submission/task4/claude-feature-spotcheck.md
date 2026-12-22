# Claude spot-check of feature-test-mapping.csv

Scope: all 48 rows re-checked mechanically against the pinned commit (`git show 9972d194...:<file>` at the stated line), my primary `junit.xml` and `codex-pg-supplement/junit.xml`; consent, trip authorization, handoff and browser rows also read by hand. Script: `tools/spot.py`.

## Mechanical results
- Reference count: 48 rows, 48 unique pinned-SHA references (UNIT 25, INTEGRATION 18, E2E_SOURCE 4, E2E_HISTORICAL 1).
- Line check: 48/48 rows have the test identifier (or the spec title) on the cited line.
- `coverage_run_outcomes`: all 43 rows with a pytest node id match my primary JUnit exactly (parametrized variants summed). The 5 others are OUTSIDE_PYTEST_SCOPE / HISTORICAL_ONLY, correct.
- `pg_supplement_outcomes`: all match the supplement JUnit (14 testcases: 12 passed, 2 failed). The 2 failures are the variants of `test_gsm_maps_postgres.py::test_voice_can_distinguish_rollback_from_lost_commit_result`; the row says `failure=2`, correct. Rows not in the supplement are labelled OUTSIDE_PG_SUPPLEMENT, correct.
- No mismatches found.

## Content spot-checks (no blocking overclaims)
- **Booking consent** (consent_gate:33, :314, :324; graph:2282): bodies match the description. Verifier is a `Mock`, so these prove the deterministic gate, not real verifier quality. CSV already says "Verifier stub".
- **Trip authorization**: `test_gsm_postgres.py:696` does assert a second user gets 404 on detail/cancel and an empty history list, so "kiểm quyền khách khác" holds, but it is a cancellation-deadline test (3 params) whose primary subject is cancel, not lookup. `test_gsm_national_coverage.py:117` supports re-login, same-account history and case-insensitive code filter (`.lower()`); it is outside the PG supplement and skipped in the primary run, so it is only source-verified. `graph:2725` (`test_history_rebook_handoff_and_reconnect`) uses a fake backend and tests lookup/rebook/handoff flow only; it has no authorization check, and the CSV caveat is accurate. Do not cite it as proof of authorization.
- **Handoff**: unit rows (consent_gate:91, :145) are intent routing only. The real claim/withdraw race rows are PG integration: :761 passed in the supplement, :534 and `test_human_relay_postgres.py:46` were only skipped (no PG) in the primary run and not in the supplement. Note my full PG run hung at the neighbouring voice-host WebSocket tests, so those are unverified.
- **Browser**: `long-handoff.spec.ts:7` mocks the entire API with `page.route` and a fake clock, i.e. browser against mocks, not a real backend; `desktop-flow.spec.ts:116` and `wire.spec.ts:443` are likewise fixture-based (CSV boundary says so). `E2E_SOURCE` is fine only if read as "source exists, not executed in Task 4". `test_real_browser_voice_and_postgres` is gated by `GSM_VOICE_BROWSER_TEST=1`, skipped (6 variants), so no executed browser evidence in this run. The historical reliability row is explicitly HISTORICAL_ONLY.

## Cautions for integration
1. Failing/skipped nodes appear in rows: `test_map_provider_timeout...` (failure in primary run, wording mismatch) and the lost-commit test (fails in the supplement). Don't present those rows as verified behavior.
2. INTEGRATION rows with `skipped=` and OUTSIDE_PG_SUPPLEMENT (10 of 18) have no executed evidence anywhere; label as "source-mapped, not executed".
3. The `test_live_ticket_audio_drain...` row (voice session) is the node that stalled in my PG run; its status is skipped only in the no-PG profile.

