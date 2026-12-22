# GSM-08 — repository working agreement

## Read for the current task

Read `PROJECT_CONTEXT.md` first, then scoped `frontend/AGENTS.md` or `src/AGENTS.md`, the relevant spec/task and current source. Use the README’s project links or the relevant FE/BE handoff to find the current spec. Read contract schemas by operation rather than loading every document for each task.

Root context tracks current progress. The external FE/BE packs are release 1.1.0 input snapshots. Preserve newer progress when resuming and update context/handoff after meaningful changes.

## Ownership and scope

- The team has three members. Quốc works with Terra on frontend first, then Sol on backend. Khanh leads general agent work, project coordination, Data/RAG, product QA, and the pilot. Sang is the AI Engineer responsible for the Vietnamese voice pipeline, LangGraph voice-booking workflows, voice evaluation datasets and benchmark tooling, latency optimization, and voice tracing. Sang directly handled documented AWS/GCP releases and migration, and shares Golden Dataset preparation and CI/CD with the team. Current assignments are in `PROJECT_CONTEXT.md`.
- Keep Python backend in `src/` and React frontend in `frontend/`. Coordinate shared router/providers/env/HTTP client/lockfiles and voice files with their current owner.
- Canonical target contracts are `docs/contracts/apicontract.md`, `docs/contracts/voicecontract.md` and `docs/contracts/reference/`. Code and executed checks establish implementation status. Coordinate contract changes across FE/BE and document the delta.
- Specs are in `docs/project/`; database design is in `docs/database/`. Paths marked dự kiến are future implementation locations.
- The current sync task permits documentation/context edits only. Later coding tasks determine their own authorized scope.

## Preserve the team workflow

Inspect Git status/diff before editing and preserve unrelated work. Keep valid template instructions in `CLAUDE.md`, `CONTRIBUTING.md`, scoped rules and `docs/guide/`. Preserve CI, CODEOWNERS and all AI logging hooks/configurations. Codex logging uses existing automatic hooks. Manual logging instructions apply to web tools without hooks. Never use `--no-verify`.

Keep secrets and private transcripts/audio/addresses out of code, public logs, URLs and client storage. Inspect env example names when documenting setup. Commit/push/merge/deploy requires authorization from the current task.

## Verify and hand off

Run checks appropriate to the authorized change, fix in-scope failures and report actual results. Distinguish implemented, tested, mock/demo and live verified. Maintain `docs/project/FE_HANDOFF.md` or `BE_HANDOFF.md` with files, checks, blockers and the next reading points. Preserve historical WORKLOG/JOURNAL entries and record actual progress. Gate 2 scope/deadline is in `PROJECT_CONTEXT.md`.

## Voice engineering workflow

For Voice, Agent Flow and voice evaluation, use the current ownership in [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md).

- Keep frontend changes with its owner and agree on shared backend or public contract changes before editing them.
- Record decisions and acceptance criteria in the relevant spec or plan. Use independent review for design and implementation changes, then verify the final candidate before acceptance.
- For delegated work, use one writer per file, separate worktrees for parallel edits.
- The Voice owner coordinates live QA on the isolated QA environment and approved budget. Triage after two correction/evaluation cycles or when the live timebox expires. See the [Voice handoff](docs/project/VOICE_AGENT_HANDOFF.md#quy-trình-review-và-qa-voice) for QA setup and evidence handling.
