# Hồ sơ production Bé Xanh

Production tại [gsm08-p081.duckdns.org](https://gsm08-p081.duckdns.org/login) dùng Native LiveKit cho thoại AI. Trong lần kiểm tra 13/12/2026, trang đăng nhập trả HTTP 200 và [readiness](https://gsm08-p081.duckdns.org/ready) báo `ai_voice_available=true`, `ai_voice_transport=LIVEKIT`, VietMap và OTP email sẵn sàng. Hồ sơ này ghi cấu hình và trạng thái đọc được từ host; chưa kiểm thử cuộc gọi, relay người, gửi OTP đến hộp thư hay tạo chuyến. Public `/openapi.json` trả 404; đọc schema REST trong repo.

## Host và thành phần chạy

| Hạng mục | Chi tiết |
| --- | --- |
| DNS và VM | Domain công khai trỏ tới VM Native trên Google Cloud Singapore. VM migration cũ đã dừng. Hồ sơ vận hành ghi giới hạn chạy 24 giờ cho instance đang phục vụ. |
| Release | API và worker báo `5d995986b267f42b48eef9e7212ff733a182ceb2`. Hai container dùng 22 bind mount mỗi bên cho mô-đun thoại, orchestration và API, gồm ba tệp `livekit-agents` đã vá. Ảnh nền chỉ xác định một phần mã đang chạy. |
| Khác biệt với manifest | VM được chuyển sang phục vụ domain công khai từ cấu hình staging. `APP_ENV=production`, Compose project vẫn mang tên `gsm08-native-staging`, validator dùng profile `staging`. Manifest profile `production` trong repo là cấu hình đích riêng. |
| Edge và dịch vụ | Nginx định tuyến TLS, Caddy phục vụ web, FastAPI xử lý REST và phiên. LiveKit SFU và Voice Worker chạy cùng VM. API và worker healthy trong lần kiểm tra. |
| Dữ liệu | PostgreSQL 16 và Redis 7.4 healthy. Truy vấn chỉ đọc trên `gsm_migrations` trả đủ 001–021, gồm ownership, recovery và room cleanup. |

## Cấu hình thoại

| Hạng mục | Trạng thái đọc được và nguồn |
| --- | --- |
| Nhận dạng tiếng nói | Worker chọn `CHUNKFORMER`, mount bộ trọng số ChunkFormer RNNT Large. Decoder dùng CPU và tạo transcript tại `finish()` từ PCM gom theo lượt; không phát partial transcript từ ChunkFormer. [Decoder](../../src/services/livekit_worker/chunkformer_decoder.py) |
| Chốt lượt và ngắt lời | Silero phát hiện tiếng nói và khoảng lặng. AgentSession xử lý ngắt lời theo VAD. Worker có `GSM_LIVEKIT_WEBRTC_BARGE_IN=0` và `GSM_LIVEKIT_PIPECAT_SHADOW=0`. Ở cấu hình ChunkFormer mặc định, ngưỡng Silero là 0,5, tiếng nói tối thiểu 32 ms, khoảng lặng 500 ms. [AgentSession](../../src/services/livekit_worker/native_baseline.py) |
| Tổng hợp giọng nói | Worker chọn `vieneu`, giọng Trúc Ly. Adapter đang mount tạo `Vieneu(mode="v3nano", threads=4, steps=8)`, đọc mô hình ONNX ở VM, gọi `infer_stream` với từng đoạn tối đa 90 ký tự và chuyển waveform thành PCM. Phản hồi thường có thể phát trong lúc nhận các đoạn. Bản đọc cần biên nhận dùng đường phát kiểm soát riêng. Google Chirp3-HD Aoede có trong manifest và là lựa chọn cấu hình, không có bằng chứng tự chuyển provider khi VieNeu lỗi. [Adapter](../../src/services/livekit_worker/vieneu_tts.py) · [Hợp đồng phát](../contracts/voicecontract.md#transport-native-livekit-livekit-session-01) |
| Thu âm trình duyệt | Client yêu cầu `echoCancellation`, `noiseSuppression` và `autoGainControl`. Thiết bị và trình duyệt quyết định khả năng áp dụng. Chưa đo hiệu quả từng bộ lọc. |
| Agent và nghiệp vụ | LangGraph điều phối đặt xe. Mã dịch vụ dùng DeepSeek Flash để diễn giải, cấu hình API xác nhận DeepSeek cho Map Judge và Jev cho consent. VietMap xử lý địa chỉ và tuyến. [Kiến trúc kỹ thuật](../architecture/technical-reference.md) |
| Thoại với nhân viên | Mã đang dùng relay `HUMAN_AUDIO` qua WebSocket sau khi nhân viên nhận ca và khách chấp nhận lời mời. `human_audio_available=true` cho biết khả năng phục vụ; chưa mở cuộc gọi để thử relay. |

## Xác thực và tích hợp

Production dùng OTP email, phiên web và hai vai trò khách hàng/tổng đài viên. Readiness báo email OTP và web session khả dụng, còn SMS là `DISABLED`. API có cấu hình SMTP; chưa xác minh thư thật đến hộp thư. VietMap, DeepSeek và Jev đã được đối chiếu với thiết lập hoặc mã đang chạy. Lần kiểm tra chỉ đọc này chưa gửi yêu cầu nghiệp vụ ra provider.

## Observability và giới hạn

API và worker có điểm đo OpenTelemetry và đường ghi sự kiện nội bộ. `GSM_VOICE_TRACE=0` trên cả hai container. Collector relay đang restart lặp lại (nghi không bind được địa chỉ cấu hình, chưa xác minh nguyên nhân). Restart lặp không chứng minh không có trace nào rời VM; chưa xác minh trace ra hệ thống ngoài. Chưa xác minh Cloud Logging, Cloud Trace, tải, TURN từ mạng ngoài hoặc thời gian phản hồi thoại end-to-end. Khi VM bật lại, kiểm thêm các container phụ thuộc, HTTPS và trạng thái worker. Chưa kiểm restore hay rollback của host trong lần kiểm tra này. [Runbook GCP](../../infra/terraform-gcp/RUNBOOK.vi.md)

## Đối chiếu parity với benchmark · 14/12/2026

Đọc chỉ-đọc ngày 14/12 khoảng 15:42–15:47 UTC trên cả host production và replica benchmark, không gọi provider hay tạo cuộc gọi. Cùng mã release `5d99598` và cùng image ID worker, API và SFU không đồng nghĩa cùng mã chạy vì mô-đun được bind mount.

| Hạng mục | Production | Replica benchmark |
| --- | --- | --- |
| Bundle web | `5e72139c`, trùng bản trong container | `34c5b4d2` |
| Phát PCM | Gom khung, dựng một `AudioBuffer` khi `finished` | Phát tăng dần theo chunk |
| Ngắt lời | Adaptive chọn lúc khởi động, `min_words=3`, RTP hủy theo revision/epoch | Adaptive, `min_words=2`, RTP hủy ngay khi verdict dương |
| Graph | `6fabbbbd` | `9fe30006` |
| Cách đọc địa chỉ | Bộ chuẩn hóa riêng bằng DeepSeek, nhớ nhãn VietMap/alias đã kiểm | Không có |
| Mốc ACK | Ghi sau khi lưu biên nhận | Lấy trước khi lưu |
| OTLP relay | `Restarting` (1306 lần lúc 15:42, 1311 lúc 15:47 UTC); nghi lỗi bind, chưa xác minh | Không có relay |
| Mount | 22 mỗi container ứng dụng, gồm 3 tệp `livekit-agents` đã vá | 19 mỗi container |
| Giới hạn tài nguyên | Không đặt CPU/RAM | — |

Vì vậy KPI end-to-end của Optimize V2 cần đo lại trước khi dùng cho production, riêng STT, NLU, VietMap top-k và chi phí chỉ là tham chiếu. [Kiến trúc hiệu lực và bản đồ parity](../architecture/effective-production-architecture.md)

Bản WebSocket `e0bbc23` trên domain này là hồ sơ ngày 10/12 trước lần đổi DNS. Hồ sơ staging `ad7e948` và số liệu [Optimized V1](../../eval/reports/optimized-v1/README.md) thuộc các cấu hình trước đó.

## Trạng thái media

Bản hợp nhất PCM tăng dần và hủy RTP theo verdict dương chưa được triển khai production. Phép kiểm trên replica không đạt cổng media/ACK. [Kiến trúc, phạm vi và kết luận](../architecture/effective-production-architecture.md#7-ngắt-lời-endpointing-và-adaptive).
