# Claude coverage notes (Task 4)

Primary measured profile: `git archive` of 9972d194c0a7451a5bbe0881e4f424c4c502ab60, Python 3.13.5 venv, pytest 9.2.0, pytest-asyncio 1.5.0, pytest-cov 7.1.0 / coverage 7.18.0 (installed to `tools/`, registry only), `--cov=src` (broad), inherited secrets/DB vars cleared, no provider calls, no PostgreSQL, no source/test edits, `--basetemp basetemp`.

Result: **12 failed, 1106 passed, 154 skipped, 378 subtests passed** (191s). JUnit: 1272 testcases. Coverage (coverage.json, exact): **8696 / 11850 statements = 73.38%** (3154 missing). Per-module exact counts: `test-execution-summary.json` -> `module_totals`; node outcomes: `junit.xml`, `pytest-full.log` (-rA).

Skips (154): 146 x `GSM_TEST_DATABASE_URL` required (PG), 7 x Chromium + npm ci opt-in, 1 x opt-in synthetic Groq inference.

12 failures (recorded, not fixed): 1 archive-only (`git rev-parse HEAD` fails: no .git); the rest are assertion mismatches in reply wording / transcript-eval (Vietnamese copy "Em chưa hiểu..." vs expected strings, `words` wording counter, one 'inconclusive' vs 'pass'). See `failed_nodes` in the summary. Not root-caused.

PG pass (pinned detached clone with own .git, postgres:16 on 127.0.0.1:dynamic, bridge, synthetic creds, no volumes): did NOT complete, no valid reports. Attempt 1 stalled at ~44% (`pass2_first_attempt_hung_at44pct.log`). Attempt 2 (verbose, faulthandler_timeout=60) stalled in `tests/test_api/test_voice_host_postgres.py::test_live_ticket_audio_drain_barge_in_and_booking_share_postgres[False]`; faulthandler shows the test's `read()` (line 133) blocked in asyncio run_until_complete, CPU flat, i.e. a missing WebSocket event, not a SQL lock. Logs: `pass2_pg_clone_stalled_verbose.log`, `pass2_pg_clone_stalled_faulthandler.err.log`. Earlier test_human_relay_postgres FULL variant was merely slow, it passed through. Container removed. Not full-final with PG; Codex's focused PG supplement is the separate DB evidence. No union total claimed. Redis not available locally (CI uses it).

Not done: spot-check of Codex's feature matrix (timebox spent on the PG stall); no overclaim findings to report.

Files: coverage.json, coverage.xml, junit.xml, test-execution-summary.json, pytest-full.log, pass1_archive_nopg/ (copy), stalled PG logs.
