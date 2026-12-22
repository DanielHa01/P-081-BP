# Lịch sử thiết kế

Tài liệu của các kiến trúc đã dừng triển khai được gom ở đây; không đặt trong `docs/specs/` hoặc `docs/plans/` hiện hành.

| Kiến trúc | Tài liệu | Đánh giá |
|---|---|---|
| Hybrid POC: Deepgram → rules/NLU → Groq fallback | [Spec](poc/spec.md), [plan](poc/plan.md), [nhãn](poc/label-review.md) | [Dữ liệu](../../eval/datasets/poc/README.md), [kết quả](../../eval/results/poc/report.md) |
| Prototype Gate 2 với Groq và SQLite | [Spec](../brainstorms/specs/2026-11-20-google-llm-v1-spec.md), [plan](../brainstorms/plans/2026-11-20-google-llm-v1-plan.md), [runbook lưu trữ](../google-llm-v1/runbook.md) | [Kết quả](../../eval/results/google-llm-v1/report.md) |
| Sơ đồ nộp Gate 2 (baseline `5ed13c2`) | [Ảnh và ghi chú](gate2/README.md) | [Eval Gate 2](../../eval/gate2/README.md) |
| Ảnh kiến trúc README trước Native LiveKit | [Ba ảnh WebSocket-only](architecture-pre-native/README.md) | Thay bằng [sơ đồ Phase 1B](../architecture/diagrams/README.md) |

Để chạy và nghiệm thu bản tích hợp hiện hành, dùng [Docker local](../project/LOCAL_DOCKER.md) hoặc [FastAPI và Vite](../project/RUN_LOCAL.md#bật-voice), cùng [bàn giao Voice Agent](../project/VOICE_AGENT_HANDOFF.md).


[Lịch sử QA và tích hợp Native LiveKit](livekit-session-local.md) giữ nguyên số đo và lệnh đã thử. Dùng [hướng dẫn QA hiện hành](../project/LIVEKIT_SESSION_LOCAL.md) để bắt đầu.

## Lịch sử tích hợp VietMap và OTP

Thay đổi dưới đây vào `main` qua PR #35 (24/11/2026). Điều phối xe dùng `SIMULATED`, biểu giá dùng `PROJECT_DEMO`. [Tài liệu kiến trúc ở mốc tích hợp](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/50096c75d5e97968fc3dfbc09c666ab0daf933eb/ARCHITECTURE.md).

- **VietMap.** Autocomplete và Place xử lý chọn địa chỉ, Reverse xử lý GPS và Route v4 tính tuyến cả hai nhóm xe. VietMap GL JS hiển thị Street/Dark. Voice giải địa chỉ qua cùng adapter backend. Bản ghi chuyến cũ giữ provenance và cước đã lưu.
- **Unified OTP.** Email mặc định trên desktop, giữ wire Firebase SMS và đóng SMS production theo mặc định. Redis quản lý challenge email và giới hạn. SMTP gửi mã. PostgreSQL bổ sung danh tính email đã xác minh qua migration 006 và phiên web có thể thu hồi qua migration 007. Cookie HttpOnly khôi phục Bearer ngắn hạn sau khi tải lại trang.
- **Phạm vi kiểm.** Lượt chuyển VietMap đã chạy Chromium với API VietMap thật và GPS giả lập. Lượt OTP đã kiểm Chromium local với SMTP fixture và Firebase Auth Emulator. Còn chờ thư đến inbox thật, host pilot HTTPS, SMS thật và GPS thiết bị thật. Các kết quả này được ghi trên nhánh Quoosc ngày 24/11/2026, trước khi merge.

## Lịch sử: baseline Gate 2 · REST 1.6.0

`5ed13c2` dùng Firebase SMS OTP, Mapbox Search Box/Geocoding v6, Mapbox Directions cho ô tô và Valhalla tự host cho xe máy. Migration PostgreSQL dừng ở 005. Chromium đã kiểm REST và PostgreSQL với provider fixture. Gate 2 được nộp trên baseline này. [Bàn giao BE](../project/BE_HANDOFF.md) · [Bàn giao FE](../project/FE_HANDOFF.md).

## Hồ sơ tích hợp và kiểm thử

- [Prototype Google STT/TTS, Groq và SQLite](../google-llm-v1/runbook.md) · [Spec](../brainstorms/specs/2026-11-20-google-llm-v1-spec.md) · [Plan](../brainstorms/plans/2026-11-20-google-llm-v1-plan.md) · [Kết quả](../../eval/results/google-llm-v1/report.md).
- [Nghiệm thu Google trước khi chuyển provider](../project/google-nonvoice/LIVE_ACCEPTANCE_2026-11-18.md). Hai tệp source-digests trong cùng thư mục lưu hash của lượt kiểm thử.
- Workbook REST 1.4 ở [bản giao API](../../outputs/gsm08-backend-1.4/GSM08_API.xlsx) và [use case](../../outputs/gsm08-backend-1.4/GSM08_UseCases.xlsx). Hai workbook trong backend-catalog là baseline cũ hơn.
- [Danh mục tài liệu trước khi hợp nhất](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/123938560b97518e614c0b5f915ae9653fd37775/DOCS.md) và [bảng tra cứu dự án trước khi hợp nhất](https://github.com/AI20K-Build-Phase-Cohort-5/P-081/blob/123938560b97518e614c0b5f915ae9653fd37775/docs/project/README.md) giữ nguyên các liên kết theo thời điểm ghi nhận.
