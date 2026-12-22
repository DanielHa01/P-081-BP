# GSM-08 · Nghiệm thu LiveKit Native

Overlay dùng với Compose bundle staging cô lập đã có (`direct-staging-e2e/bundle/compose.yml`). Dùng riêng DB, Redis, OTP, hostname và project Compose. Candidate bắt đầu ở `f860566`, lấy commit B1 `414c6c0` cho mic ingress và hợp nhất phần frontend đã chạy thử ở `/customer/call`. Chọn lại image theo commit candidate. Native Silero Fast VAD dùng VietNote FP32 và Aoede streaming. Cấu hình chốt `GSM_LIVEKIT_PIPECAT_SHADOW=0` và `GSM_B3_SHADOW_RECOVERY=0` trên cả API lẫn worker.

## Build và kiểm tra cấu hình

Đặt `GSM_LIVEKIT_RC_CONTEXT` thành đường dẫn tuyệt đối đến worktree, `GSM_LIVEKIT_RC_IMAGE` thành tag local, `GSM_RELEASE_SHA` thành SHA chính xác, và `GSM_LIVEKIT_ACCEPTANCE_HOST` thành hostname QA cô lập không có scheme hoặc port. Dùng lại env file riêng của bundle. Chạy `docker compose -p gsm08-livekit-acceptance -f <bundle>/compose.yml -f infra/livekit-acceptance/compose.native.yml config -q` trước khi dùng image. Overlay yêu cầu Compose hỗ trợ `!reset` để worker dùng chung network namespace với API. Worker gọi authority qua loopback. SFU API vẫn dùng hostname nội bộ `livekit`.

Build web từ lockfile với `VITE_GSM_STAGING_LIVEKIT=1`, `VITE_GSM_WEB_SESSION=1`, `VITE_VOICE_WS_ORIGIN=wss://<host>`, `VITE_QA_LIVEKIT=0` và `VITE_QA_DIAGNOSTICS=0`. Cấp `VITE_VIETMAP_TILEMAP_KEY` riêng cho môi trường web. Cờ LiveKit tắt trong build thường và không thay đường thoại người hỗ trợ.

Giữ `GSM_LIVEKIT_API_KEY`/`GSM_LIVEKIT_API_SECRET` trên API khớp `LIVEKIT_API_KEY`/`LIVEKIT_API_SECRET` của worker và SFU. Cấp `GSM_LIVEKIT_WORKER_TOKEN` riêng trên API và worker. Worker cần mount model VietNote FP32 đã kiểm hash, fixture baseline và thư mục trace ghi được. Giữ ADC cho Aoede và provider credentials trong môi trường QA riêng. Giữ ingress HTTPS giới hạn theo mạng, deny route test/internal tại edge và giữ cấu hình ICE của SFU đã nghiệm thu. Cấu hình này dùng `APP_ENV=test` theo các điều kiện hiện tại.

## Overlay staging 03ce1f2

Thêm [overlay T1](compose.staging-t1.yml) cuối chuỗi Compose của `gsm08-native-rc-24h`, sau `rc24-consent-03ce1f2.yml`. Overlay bật LiveKit application events trên API và worker, giới hạn caption theo đúng origin HTTPS staging và khôi phục `NONVOICE_PILOT` trên API.

Trước khi tạo lại container, chạy `docker compose ... config -q` và đối chiếu cấu hình hợp nhất của API và worker. Kiểm tra image, SHA, origin, verifier và model. Chỉ tạo lại `backend` và `worker` với `--no-deps`. Sau đó kiểm tra readiness, prewarm và chế độ booking `SIMULATED`.

## Runtime production

Xem [cấu hình runtime production và các điều kiện phát hành](PRODUCTION-RUNTIME.vi.md).

Xem [telemetry Native LiveKit production và các bước xác minh release](PRODUCTION-OBSERVABILITY.vi.md).
