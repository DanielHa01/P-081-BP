# Semantic observability cho QA Voice

Dùng profile `APP_ENV=test`, `GSM_OBS_ENVIRONMENT=qa`, `GSM_OBS_ENABLED=true` và `GSM_OBS_SEMANTIC_DEBUG=true` cho môi trường cô lập với tài khoản và chuyến mô phỏng. Mặc định capture tắt. Phiên phải được cấp marker HMAC ngắn hạn khớp call UUID và đi qua xác thực của ứng dụng. Worker cần công tắc QA riêng, quyền worker hiện có và xác nhận grant đúng RTC session trước khi ghi. Bật `GSM_LIVEKIT_SEMANTIC_CONTENT=1` nếu cần interim/final text từ worker. Giữ khóa và marker trong launcher vận hành có quyền, tránh URL, frontend storage hay console.

## Tra một phiên

```text
python scripts/qa_reconstruct_session.py semantic.jsonl worker-semantic.jsonl --session <call-or-rtc-session-uuid> --json
```

`--session` nhận call UUID, RTC session UUID hoặc HMAC session reference. Với WebSocket có thể truyền riêng `semantic.jsonl`. Export Cloud Logging dạng JSON có `jsonPayload` cũng đọc được. Lệnh gom turn, join worker theo RTC session và speech generation, join playback/browser qua response UUID, và giữ sự kiện đầu/cuối phiên thiếu turn ở `session_events`. `seq` tăng theo từng `producer_instance`. Thứ tự giữa tiến trình dựa vào timestamp nhận và dấu liên kết nghiệp vụ. Mốc đồng hồ trên các máy cần đồng bộ. Log thiếu, event vượt giới hạn và raw choice bị cắt cần được đọc theo trạng thái `missing`, `truncated` hoặc `parts_missing`.

## Schema theo nhóm

| Nhóm | Sự kiện và khóa |
|---|---|
| Phiên, browser, transport | `session.link`, `turn.link`, `turn.lifecycle`, `client.diag`, `voice.interaction`. Liên kết theo call, RTC session, turn, response, audio epoch hoặc generation. |
| STT và playback | `stt.final`, `voice.text_detail`, `reply.sent`, `playback.ack`. Worker bổ sung interim/final, VAD, flush và TTS CANCEL/PCM theo generation. WebSocket dùng STT unary, nên không có interim hợp lệ để ghi. |
| LLM | `llm.message`, `llm.response`, `llm.call`, `llm.parse` dùng `attempt_id`; raw response là nội dung choice/model trả về sau masking. System prompt dùng SHA-256 và giữ vai trò, bỏ phần văn bản. |
| Workflow và tool | `graph.node.input`, `graph.node` với update/after/diff, `graph.decision`, `tool.call`, `booking.transition`. Giữ lỗi theo mã hoặc loại. |
| VietMap | `vietmap.request/result/candidate/selection`. Có tham số ngữ nghĩa, trạng thái cache, bounded candidate list trước lọc, lý do lọc và Place verification. Dùng reference băm. |

## Bảo vệ và lưu giữ

[Schema JSON](semantic-event-schema.json) mô tả envelope. Danh sách payload nằm trong `src/observability/semantic.py` và `src/observability/worker.py`. Bản ghi được chiếu qua allowlist, mask, và giới hạn 64 KiB mỗi dòng. Mỗi spool tối đa 64 MiB, queue hữu hạn, mặc định tự hết hạn cục bộ sau 24 giờ qua `GSM_OBS_SEMANTIC_RETENTION_HOURS` (1–168). Không xuất audio, credential, header hoặc tọa độ thô. Nội dung lời thoại và địa danh vẫn có khả năng nhận dạng nếu dùng dữ liệu thật, vì vậy chỉ cấp quyền cho fixture tổng hợp đã duyệt.

Profile Ops Agent tách log ngữ nghĩa khỏi operational JSONL. Trước khi bật export, phải cấu hình bucket QA riêng với retention 7 ngày hoặc ngắn hơn, view chỉ cấp cho người được duyệt và exclusion trên `_Default` cùng các sink khác nếu cần. Chỉ mount spool trong staging. Kiểm quyền xem ngoài nhóm bị từ chối, xác minh runtime cùng build và so trace/spool/Cloud Logging trước khi nhận dữ liệu. Mẫu cấu hình và relay trong repo đã kiểm cục bộ. IAM, retention cloud và delivery GCP còn chờ phê duyệt để thử.

Worker xác nhận grant theo chu kỳ 2 giây, cache tối đa 4 giây từ lúc gửi yêu cầu và dừng ghi khi nhận từ chối hoặc hết hạn. Sự kiện worker trước lần xác nhận đầu bị bỏ. Trace worker riêng có thể nối qua session, generation và response ngay cả khi chưa có backend span. Phát hiện playout bên worker/browser được phân biệt với âm thanh vật lý.
