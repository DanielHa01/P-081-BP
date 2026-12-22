# GSM-08 · Runbook phát hành Native LiveKit

Production đang phục vụ AI qua Native LiveKit tại `gsm08-p081.duckdns.org`. [Hồ sơ host đang chạy](../../docs/project/production-runtime.md) ghi topology Nginx/Caddy, các bind mount và giới hạn kiểm tra. Tài liệu này mô tả cấu hình phát hành chuẩn và các bước nghiệm thu; topology thực tế cần được đối chiếu trước khi áp dụng.

Host hiện hành dùng profile staging của validator, Worker ChunkFormer và VieNeu v3 Nano, với Silero/AgentSession để xử lý ngắt lời. Bảng dưới mô tả cấu hình mẫu theo manifest cho profile `production`, gồm Google Aoede và detector WebRTC VAD tùy chỉnh. Không áp các lựa chọn mẫu đó lên host công khai nếu chưa chọn release mới và duyệt thay đổi.

Đối chiếu ngày 14/12 và bảng khác biệt với benchmark nằm ở [kiến trúc hiệu lực](../../docs/architecture/effective-production-architecture.md). Cờ `GSM_LIVEKIT_WEBRTC_BARGE_IN=1` dưới đây thuộc manifest mẫu; host công khai chạy `0`.

## Cấu hình mẫu theo manifest production

[Manifest phát hành](../../src/gsm/native_release_manifest.json) là nguồn cho validator API/worker và bộ kiểm frontend. [Mẫu Compose](compose.release.example.yml) mô tả tách cấu hình hai vai trò, healthcheck và volume. Gắn mẫu với ingress, SFU và các dịch vụ dữ liệu đã duyệt của đúng môi trường. Duy trì WebSocket mặc định khi `GSM_LIVEKIT_ENABLED` tắt.

| Thành phần | Cấu hình bắt buộc |
|---|---|
| API và worker | `APP_ENV=production`, `GSM_LIVEKIT_ENABLED=true`, `GSM_LIVEKIT_APPLICATION_EVENTS=1`, phiên thật, cùng SHA Git đủ 40 ký tự và cùng agent name. Application events dùng cho caption, trạng thái và ngắt tay. |
| API | `GSM_RELEASE_VOICE_MODE=FULL`, `GSM_STRUCTURED_DIALOGUE=1`, `GSM_MANUAL_INPUT_POLICY=NONVOICE_PILOT`. DeepSeek chạy Interpret, Map Judge và ROUTE consent. `GSM_NLU_MAP_JUDGE_PROVIDER=DEEPSEEK`, `GSM_NLU_CONSENT_PROVIDER=JEV` để Jev xử lý BOOKING_OFFER. `GSM_MAP_PROVIDER=VIETMAP`. Handoff dùng endpoint WSS hiện có. |
| Worker | CPU ChunkFormer RNNT đã pin. Silero endpointing, WebRTC VAD cho barge-in, `GSM_LIVEKIT_WEBRTC_BARGE_IN=1`. Model volume chỉ đọc. Prewarm xác minh hash bốn tệp và load model. Một idle process, thời gian khởi tạo tối đa 90 giây, ChunkFormer dùng hai thread. Worker chạy cùng network namespace API; URL authority là `http://127.0.0.1:8000`. |
| TTS | `GOOGLE_TTS_STREAMING=1`, `GOOGLE_TTS_VOICE=vi-VN-Chirp3-HD-Aoede`, local cap bật. API và worker dùng cùng hạn mức hữu hạn và cùng volume usage ledger tại `GSM_VOICE_USAGE_DIR`. Google TTS dùng ADC của workload. Nếu cần override, khai báo project và quota project theo môi trường. |
| Frontend | Cùng origin với API, web session bật, production Vite build, tắt QA, transport lấy từ readiness (`VITE_GSM_STAGING_LIVEKIT=0`). `VITE_VOICE_WS_ORIGIN` trùng origin WSS của human relay. Tile key riêng cho browser. |
| QA | Tắt Pipecat, B3 shadow, QA fixture, raw semantic debug và full-sample QA trên production. Giữ consent, binding, revision, epoch và receipt hiện có. |

## Giá trị riêng cho từng môi trường

- Đặt `GSM_NATIVE_RELEASE_ENVIRONMENT=staging` hoặc `production` kể cả khi cả hai cùng có `APP_ENV=production`. Khai báo một HTTPS origin chính xác cho CORS, web session và `GSM_VOICE_PILOT_CAPTION_ORIGIN`. Native join dùng `wss://<web-host>/`; relay người hỗ trợ dùng `wss://<web-host>/api/v1/voice-stream`. Dùng giá trị thực của môi trường, không đem origin staging sang production.
- Khai báo agent name đã giải namespace cho môi trường, hostname SFU nội bộ, đường dẫn model, usage ledger, đường dẫn attestation chung, project ADC/quota, SMTP và giới hạn TTS/turn. Production cần turn limit hữu hạn, lớn hơn 0. Staging được giữ 0 như bản T4 đã nghiệm thu. Chốt giá trị production dựa trên tải và tiêu chí vận hành.
- Dùng env file riêng cho API và worker. API giữ DB, Redis, JWT, OTP/SMTP, VietMap, DeepSeek và Jev. Worker chỉ nhận cặp SFU, worker token và ADC cần cho Google. Dùng cùng cặp SFU trên API/worker/SFU; worker token riêng ít nhất 32 ký tự và chung hai bên. So các bản tham chiếu bí mật trong trình quản lý secret, chỉ ghi tên và kết quả có/không. Xác minh production SMTP thật và hạn mức OTP hiện hành. Staging chọn SMTP sink.
- Gắn cùng volume usage ledger writable trên hai dịch vụ. Gắn volume attestation writable ở worker và read-only ở API, cùng đường dẫn tuyệt đối. Dùng cùng UID build hoặc cấp quyền tối thiểu. Mỗi cặp API/worker có volume attestation riêng. Không chia sẻ file này giữa các release hoặc host khác nhau.
- Xác nhận dung lượng, giới hạn CPU/RAM từng container, quota và quyền provider. Đối chiếu hạn mức Google TTS với ADC/quota project thực, hạn mức DeepSeek, Typesafe Jev, VietMap và giới hạn ứng dụng. Production phải đặt GSM_NLU_REQUESTS_PER_CALL và GSM_NLU_REQUESTS_PER_DAY hữu hạn, lớn hơn 0. Xác nhận nghiệp vụ chấp nhận dispatch `SIMULATED` trước mọi quyết định cutover.

## Build và kiểm provenance

1. Build sạch từ một Git SHA cho frontend, API và worker. API dùng extras voice hiện có. Worker dùng Docker build args `GSM_INCLUDE_LIVEKIT_WORKER=1`, `GSM_INCLUDE_CHUNKFORMER=1` và `GSM_RELEASE_SHA=<full-sha>`. Lớp CPU dùng Torch/TorchAudio 2.7.1 và ChunkFormer 1.2.2 theo staging. Kiểm dependency trong image Linux, lưu digest và OCI revision. Pin SFU theo digest của bản `v1.13.11` được duyệt.
2. Chép model snapshot `9863592e00d6c02634c4ce2db8a4f3414f1ba7d6` sang mount chỉ đọc. [Decoder và checksum](../../src/services/livekit_worker/chunkformer_decoder.py). Khóa image và model độc lập.
3. Lưu manifest frontend gồm source archive SHA-256, lockfile SHA-256, build flags không chứa giá trị key, và SHA-256 các asset. Kiểm bản local với `python -m src.gsm.native_release <frontend-provenance.json> <dist> <full-sha> <https-origin>`. Lấy lại `/customer/call`, JS entry và CallPage qua HTTPS rồi so byte/hash. `VITE_GSM_RELEASE_SHA` ghi trong bằng chứng build, không suy source SHA chỉ từ tên bundle.
4. Kiểm hai image theo digest và `/ready` báo đúng SHA. Worker phải có SDK health qua loopback và attestation được ghi sau prewarm, xác nhận cùng SHA, agent, cap và cặp credential qua HMAC nội bộ. API từ chối cấu hình bắt buộc sai ở startup. Nếu worker chưa sẵn sàng, `/ready` ẩn capability Native và tắt AI voice. Trạng thái readiness cơ bản vẫn phản ánh DB/auth để nhập tay và hỗ trợ không phụ thuộc worker AI. Healthcheck khởi động container API dùng `/health` để worker có thể khởi động. Cổng phát hành phải kiểm cả HTTP 200 và capability ai_voice_transport=LIVEKIT trong /ready.

## Network, quota và tài nguyên

- HTTPS/WSS trên 443. Proxy Upgrade `/rtc` và `/rtc/*` sang SFU nội bộ 7880. SFU quản trị và `/twirp` chỉ nội bộ. Chặn ingress công khai routes QA và `/api/v1/internal/*`. SSH quản trị qua IAP.
- Chốt địa chỉ ICE quảng bá và quy tắc VPC. So với staging, chuẩn bị RTC UDP 7882, TURN UDP 3478, RTC TCP 7881 nếu cần, TURN TLS 443 với SNI và certificate riêng theo topology đã duyệt. Kiểm DNS và gia hạn TLS của cả hai host. Dùng client thật ngoài VPC để xác minh UDP trực tiếp và TURN-only. DNS trả IP hoặc trang HTML fallback không xác nhận transport.
- Production VM quan sát được có 8 vCPU, 32 GB RAM và đĩa 50 GB. So headroom API, worker, SFU, PostgreSQL, Redis, model, hai bộ image, WAL và spool. Đo peak RAM, CPU inference, prewarm và tải media/TURN trước cutover. Kích thước cấp phát và smoke một phiên chưa xác nhận sức chứa.

## Cổng duyệt trước phát hành

- [ ] Ảnh sạch của bản sắp phát hành đã build, SHA và digest khớp, worker prewarm đạt và frontend provenance kiểm qua HTTPS.
- [ ] Cấp secret tách vai trò, quota và quyền ADC/SMTP/LLM/maps được xác minh; chốt cap, tài nguyên và phạm vi dispatch.
- [ ] Mở, kiểm và nghiệm thu route mạng Native, TLS, ICE/TURN và ingress management trên chính môi trường đích được duyệt.
- [ ] Nghiệm thu UI/mic, consent, phục hồi F5/mất mạng, hai tab, nhập tay và chuyển nhân viên trên staging.
- [ ] Xử lý yêu cầu quan sát theo T6 và duyệt triển khai/migration/rollback theo T8 trước cutover. [Migration hiện có](../../docs/database/DATABASE.md) · [Runbook GCP](../terraform-gcp/RUNBOOK.vi.md)

T5 là mốc chuẩn bị cấu hình và kiểm chỉ đọc trên `ad7e948`. Bản `e0bbc23` dùng WebSocket trên host cũ trước lần đổi DNS. Các kết quả đó thuộc lịch sử. [Trạng thái host công khai và bằng chứng hiện hành](../../docs/project/production-runtime.md).


Bản hợp nhất PCM/RTP chưa vượt cổng kiểm tra media thật trên replica. Cấu hình production hiện hành được dẫn ở [hồ sơ production](../../docs/project/production-runtime.md).
