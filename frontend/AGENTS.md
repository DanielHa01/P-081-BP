# Frontend working agreement

Scope: `frontend/` and its descendants. Read root `../PROJECT_CONTEXT.md`, this scoped agreement, `README.md`, then the relevant spec and canonical `../docs/contracts/apicontract.md` (voice contract when applicable). User instructions and the assigned task scope take precedence.

## Understand the current product

- This is the React + TypeScript + Vite foundation for GSM-08.
- Root `src/` belongs to the existing Python backend; `frontend/src/` belongs to React.
- Demo roles/data are development aids. They are not real authentication, dispatch, voice transport or operator takeover.
- Production/live mode must not grant an operator role from a client preference or silently fall back to a fake successful API response.
- Existing backend APIs are documented explicitly. Proposed contracts are not evidence those endpoints exist.

## Work with the team

- Inspect `git status --short --branch` and the files relevant to the task before editing.
- Preserve unrelated, uncommitted changes. Do not reset, overwrite, reformat or move another person's work to simplify your task.
- Keep the change within the agreed feature. Explain any needed expansion in the task/PR rather than silently changing shared behavior.
- Shared configuration, router, contracts and lockfiles need coordination with their current owner. This is a collaboration rule, not a requirement to request user approval for every normal edit.
- Add dependencies only for a concrete need; describe the choice and affected setup in the PR. Use the project's package manager and update the lockfile together.
- Do not commit, push, merge or deploy unless the current task authorizes it.

## Respect module boundaries

- Implement new UI styling with prefixed Tailwind utilities (`gsm:`). Scope generation to the relevant sources and leave Preflight disabled. Use the existing theme tokens and preserve legacy styles unless the task changes that surface.

- `app` composes routes/providers/layouts; `pages` composes user flows; `modules` owns domain behavior; `shared` stays business-neutral.
- Pages may import a module only through its public `index.ts` entry.
- Do not import another module's internals or import `app`/`pages` from a module.
- Keep workflows coordinating several modules next to the relevant page.
- Module-local code may use internal relative imports. Export only the public surface consumers need.
- Do not create empty abstractions, a global store or duplicated API clients without an actual use case.

## Protect business and session correctness

- Backend is authoritative for prices, booking results, trip state, user permissions and handoff ownership.
- Changing pickup/destination invalidates prior quote/confirmation. A request being sent is not a booking confirmation.
- Do not automatically retry a booking mutation without the backend's idempotency/reconciliation contract.
- Each browser call session has one transport owner. Clean up listeners, timers, playback and microphone resources on end/unmount.
- Ignore invalid, duplicate, stale or wrong-session events. Reconcile with backend state after reconnect.
- Keep raw audio buffers outside React state and server-data caches.
- Route guards are UX controls. Backend endpoints and realtime subscriptions must enforce authorization and resource scope.

## Credentials and logs

- `VITE_*` variables are public client configuration. Never place provider/API secrets there.
- Do not put private transcripts, full addresses, phone numbers, long-lived tokens or audio into localStorage, URLs or debug logs.
- Preserve existing AI logging hooks and settings in the repository. Do not disable them or bypass them with `--no-verify`.
- For web AI usage, follow the manual logging instructions in the root README using the existing scripts. Do not expose keys.

## Verify and report

- Run the checks appropriate to the change: `npm run typecheck`, `npm run lint`, `npm test`, `npm run build`.
- Run the affected E2E tests when changing navigation or a supported end-to-end flow.
- Tests should protect meaningful behavior, not merely mirror implementation.
- If execution is blocked, state exactly which check could not run and why; do not report it as passed.
- Update the README/contract when changing scripts, env variables, public APIs or integration behavior.
- Final report: changed files, resulting behavior, actual checks/results and remaining integration limits.

---

# Terra — luật làm frontend

Bạn là GPT-6.1 Terra làm toàn bộ FE MVP theo prompt trong pack. Đây là rule theo vai trò; sau setup được merge vào frontend/AGENTS.md hiện có, không ghi đè rule cũ đúng.

## Thứ tự đọc

1. Root AGENTS.md + PROJECT_CONTEXT.md đã đồng bộ, frontend/AGENTS.md và frontend/README.md.
2. ../docs/project/frontend.md (sau setup: docs/project/frontend.md).
3. ../docs/contracts/apicontract.md; khi làm voice đọc ../docs/contracts/voicecontract.md. JSON reference chỉ đọc schema/operation liên quan.
4. Source đang có và docs/project/FE_HANDOFF.md nếu đã bắt đầu.

## Phạm vi

Sửa frontend/ và docs FE/handoff tương ứng. Đọc BE để hiểu interfaces nhưng không tự sửa BE/migrations/contract canonical. Phối hợp Sang ở browser voice files; một owner/file tại một thời điểm. Shared FE wiring/router/providers/http/env/lockfile do Terra tích hợp trong task này. Không tạo FE mới hoặc API client thứ hai.

Giữ React/TS/Vite, npm, module auth/voice/booking/trips/handoff. App/pages phối hợp qua public index; module không import module anh em, shared không import business modules. Dùng page-level coordinator cho call/quote/booking/handoff. Live gateway luôn có code thực, không comment; mock/real chọn ở app composition bằng cấu hình.

## Quy tắc chung

- Kiểm tra Git status/diff và source trước sửa; không reset/clean/force, không đè thay đổi người khác. Git không truy cập được thì báo giới hạn, không git init để thay lịch sử.
- Giữ hooks, AI log, CI, CODEOWNERS và docs/guide. Các rule của template vẫn áp dụng; tên file/provider không thay quyền của người dùng. Không sửa/xóa log hoặc bypass --no-verify.
- Phân biệt hiện có, planned, tested; không xem schema/fixture như endpoint đã hoạt động. Contract là mục tiêu chung; thay contract phải đồng bộ hai bên.
- Secret không nằm trong VITE_*, URL, client storage hoặc public logs; PII chỉ theo quyền và mục đích. Chỉ đọc tên biến trong env example khi lập tài liệu; không xuất khóa thật.
- Tự lập checklist nội bộ cho toàn phần được giao, triển khai liên tục, tự test/sửa lỗi; không hỏi duyệt từng file/component. Chỉ hỏi khi thiếu quyết định hoặc credential thật sự chặn công việc, đồng thời hoàn thành phần độc lập.
- Khi gần hết context lưu handoff riêng: đã làm, checks thật, lỗi/việc còn lại, file đọc tiếp. Khi tiếp tục đọc handoff rồi tiếp tục; không bắt đầu lại cả dự án.
- Chưa commit/push/merge/deploy trừ khi nhiệm vụ hiện tại cho phép. Không fabricate PR/evidence/đã pass.
