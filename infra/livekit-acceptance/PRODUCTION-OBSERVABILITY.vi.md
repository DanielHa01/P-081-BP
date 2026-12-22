# T6 · Observability cho Native LiveKit production

Hướng dẫn này mô tả cách chuẩn bị và kiểm telemetry cho một release. Trên production hiện hành, API và worker có điểm đo và log tại VM. Relay bị lỗi bind trong lần kiểm tra và chưa xác minh xuất trace sang Cloud. [Trạng thái host và giới hạn](../../docs/project/production-runtime.md) · [Runbook GCP](../terraform-gcp/RUNBOOK.vi.md#logs-traces-và-giám-sát).

T6 sử dụng OpenTelemetry SDK, relay OTLP và Google Cloud Ops Agent hiện có. Bản này chuẩn bị cấu hình và kiểm offline. Việc đưa pipeline lên staging và xác nhận Cloud Logging/Trace thuộc bước được duyệt sau T6.

## Cấu hình và quyền riêng tư

Ghép [overlay observability](compose.observability.example.yml) với [Compose release](compose.release.example.yml) và topology edge/data đã duyệt. Dùng [relay OTLP](../terraform-gcp/otel-relay.yml) trên bridge nội bộ `gsm08-observability` và [Ops Agent config](../terraform-gcp/ops-agent-native-observability.yaml). Giữ relay 4316 trên địa chỉ bridge và gRPC 4317 trên loopback. Kiểm effective Compose để worker vẫn dùng network namespace của API và SFU vẫn có mạng mặc định. Khởi tạo ba spool file trước khi mount, cấp quyền ghi cho UID chạy từng container và quyền đọc tối thiểu cho Ops Agent. Không mount file semantic QA vào release overlay.

Đặt `GSM_OBS_GCP_PROJECT` theo môi trường, kiểm Logs Writer, Cloud Trace Agent và Monitoring Metric Writer cho service account của Ops Agent. API dùng `GSM_OBS_ENABLED=1`, worker dùng `GSM_LIVEKIT_OTEL=1`. Cả hai dùng profile telemetry `pilot`, cùng endpoint và sampling từ trên 0 đến 0,25. Worker xác nhận khởi tạo telemetry ở prewarm. Attestation so endpoint, project và sampling giữa hai process. Kiểm lỗi exporter, drops và độ đầy đĩa trước release vì readiness không gửi probe tới Cloud.

API và worker chỉ xuất các trường số, enum và HMAC reference đã cho phép. `GSM_VOICE_TRACE`, semantic content, debug và QA full sampling tắt trong release overlay. Client chỉ gửi khi join đã cấp cờ diagnostics. API giữ kiểm origin HTTPS, vai trò CUSTOMER, active owner, lease, epoch và hạn mức trước DB. Thời điểm phát còn cần khớp response và epoch của turn được API biết. Client observation không dùng để cấp ACK, consent hoặc booking. Không đưa audio, transcript, địa chỉ, token, URL/ICE IP hay provider exception body vào record T6.

## Đọc các số đo

| Luồng | Nguồn và giới hạn |
|---|---|
| Kết nối, ownership và recovery | `voice.native` cho join/renew/release, vòng đời worker, browser connect/heartbeat retry/connection lost. Candidate pair ghi loại local và protocol trình duyệt quan sát khi có stats, không ghi địa chỉ và không dùng để xác nhận RTP qua WAN. |
| Mic, VAD, endpoint và STT | Worker ghi track đã subscribe, số sample decoder đã nhận theo lượt, speech generation, VAD start/end, flush, decode elapsed, final forwarded, stale final và commit. Decode elapsed đo lần gọi decoder cuối gồm thời gian chờ thread. Meter RMS trên từng sample chỉ dùng trong QA. |
| Interpret, LangGraph, VietMap và consent | API giữ trace graph/provider hiện có, gồm latency, lỗi, usage token được provider trả, kết quả consent; phase realtime worker round trip có link tới API graph. |
| TTS và playback | Worker đo thời gian đến PCM đầu, thời gian synthesize và khoảng play/report theo đồng hồ server. Client đo từ lúc nhận sự kiện response hợp lệ đến mẫu RTP có năng lượng và phần tử đang tiến thời gian, hoặc đến output timestamp của Web Audio với finite presentation. Đơn vị ms từ monotonic clock của từng process. RTP lấy mẫu mỗi 120 ms. Đây là proxy quan sát playout trong browser. Không có phép đo tại loa hoặc microphone người dùng và không có mốc browser speech-end để tính full E2E. |
| Interruption, stale và ACK | Worker ghi auto WebRTC, nhận lệnh manual và stale control/final hoặc reply bị suppress. API ghi kết quả ACK trên response đủ điều kiện. Receipt, epoch, revision và consent do luồng nghiệp vụ hiện có xác thực. |
| Handoff, nhập tay và booking | Theo dõi operation/status API, kết quả lệnh graph và cờ booking finished khi worker nhận graph result. Response replay có thể tạo thêm observation. Đối soát booking thực tế bằng DB/journal theo quyền vận hành. |
| Lỗi, tài nguyên và chi phí | Đọc status/provider timing, token usage, số ký tự đầu vào TTS, CPU/RSS process ở cuối job và Cloud Monitoring của host. Ký tự yêu cầu, số token trả về và call counts là chỉ báo sử dụng. Chi phí thực lấy từ usage ledger và billing. |

`rtc_ref` nối API, worker và browser qua cùng phiên; `session_ref` giữ liên hệ qua lần cấp owner mới. Ghép lượt theo `rtc_ref` và speech generation, sau khi Interpret trả reply dùng `native_response_ref`. `audio_epoch` và revision phản ánh fence đang được quan sát. API trả trace context chỉ qua worker WebSocket đã xác thực. Worker dùng context đó cho span hậu xử lý và link cho round trip bắt đầu trước trace API. Ingress/VAD/STT trước đó nối bằng reference và generation. Cloud Logging nhận trace metadata theo project; dùng `time_ms` tại nguồn để điều tra thứ tự khi spool giao trễ. Tỷ lệ sampling Trace không áp cho các bản ghi metadata đã định tuyến tới Logging.

Đo playout trên client gắn với response gần nhất API phát hành. Lời chào do worker tự cấp ID và observation sau khi sang response mới không tạo metric playout theo turn. Cờ client dùng chung origin HTTPS cấp caption với release hiện tại. Origin là điều kiện bổ sung cho kiểm quyền và epoch trên API.

## Cổng phát hành bắt buộc

- T5 vẫn yêu cầu DNS/certificate TURN và vòng đời renew, sửa `/rtc/validate`, cutover listener 443 và rollback, rồi kiểm direct UDP, TURN/UDP và TURN/TLS-only với RTP hai chiều từ ngoài VPC. Giữ private paths, proxy client IP và relay policy đã duyệt. [Cấu hình và quy trình edge](production-edge/README.md)
- Xác minh principal, credential binding, quyền và quota runtime thực tế của Google TTS, DeepSeek, Jev, VietMap và SMTP theo môi trường. Xác minh peak headroom API/worker/SFU/DB/Redis, model mount, đĩa cho image cũ và mới, WAL và spool trên host đích.
- Sau khi được duyệt triển khai, chạy một phiên staging simulated qua UI và microphone, tạo cả lượt nói thường, ngắt, ACK, phục hồi owner và handoff. Kiểm API và worker xuất đúng Cloud project, mở trace chung từ log, đối chiếu epoch và response, kiểm dữ liệu nhạy cảm vắng mặt, tải spool và lỗi exporter trong cửa sổ retention.
- Các tính năng phụ thuộc WAN, UI, Cloud ingestion hoặc quota giữ trạng thái chưa nghiệm thu cho đến khi có bằng chứng trực tiếp. T6 không phê duyệt deploy, migration hoặc rollback.
