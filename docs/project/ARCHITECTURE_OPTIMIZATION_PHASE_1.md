# GSM-08 · Tối ưu kiến trúc giai đoạn 1

Phạm vi gồm ba finding V11, G7 và G4 trên baseline `3703601`. Kết quả bên dưới được kiểm tra bằng test cục bộ. Đợt này chưa triển khai production và chưa đo mức giảm latency.

| Finding | Before | After | Files changed | Verification | Status |
|---|---|---|---|---|---|
| V11 · Cache audio lời chào | Mỗi lời mở đầu đều gọi Google TTS. | Hai mẫu lời mở đầu dùng cache WAV trong adapter. Cache hit bỏ RPC tổng hợp và ghi usage của RPC đó. Cache miss, hết hạn hoặc lỗi cache đi qua Google TTS như cũ. | `src/services/voice_booking/host.py`, `src/services/voice_booking/tts.py`, `tests/test_api/test_voice_host.py`, `tests/test_voice/test_google_voice.py` | Kiểm số lần gọi TTS, TTL, fallback, kích thước, giới hạn nội dung và frame/ACK của lời mở đầu. | Hoàn tất |
| G7 · Prompt Address Judge | Judge đọc tệp prompt mỗi lần đánh giá địa chỉ. | Nạp UTF-8 một lần khi import module. Mỗi lượt vẫn dựng context và schema như trước, giữ nguyên nội dung gửi, model và retry. | `src/agents/voice_address_judge.py`, `tests/test_api/test_voice_ui_qa_map_judge.py` | Chặn đọc đĩa trong request và so sánh payload trên hai lượt, gồm một retry. | Hoàn tất |
| G4 · Đọc quote và confirmation | Graph tải quote và có thể tải confirmation trước khi rẽ vào hai nhánh trả lời độc lập với offer. | Bỏ các lượt đọc này khi khách yêu cầu tổng đài trong lúc làm rõ địa chỉ hoặc từ chối câu hỏi phụ, nếu không có xác nhận đặt xe đang chờ. Giữ ưu tiên tổng đài và điều kiện kiểm tra offer tại các nhánh còn lại. | `src/agents/voice_booking_graph.py`, `tests/test_api/test_voice_booking_graph.py` | Kiểm số lần đọc backend, phản hồi, dữ liệu đặt xe và khả năng quay lại offer. Chạy hồi quy quote hết hạn, dừng/tạm dừng và consent. | Hoàn tất |

## Giới hạn

- **V11.** Cache sống theo adapter, tối đa hai mục, mỗi mục tối đa 512 KiB và TTL 24 giờ. Khóa gồm text, ID model/giọng Google, ngôn ngữ, encoding và sample rate. Chỉ hai lời mở đầu tích hợp sẵn đi qua cache. Lần khởi động lại làm nguội cache và các cache miss đồng thời có thể gọi Google nhiều lần.
- **G7.** Đổi nội dung tệp prompt cần khởi động lại tiến trình. Thiếu tệp prompt sẽ được phát hiện khi import Judge. Các Dockerfile API hiện tại đã sao chép thư mục chứa tệp prompt.
- **G4.** Giữ nguyên lượt đọc ở các nhánh dừng, tạm dừng và khi đang chờ xác nhận đặt xe để bảo toàn kiểm tra quote và dọn state cũ. Các lỗi database tại những lần đọc đã bỏ sẽ không còn chặn hai nhánh độc lập này.


## Kiểm thử và review

- Bản tích hợp đạt **295 test và 367 subtest** trên năm tệp test liên quan. Nhóm Voice Host và Google Voice đạt 59 test. Nhóm booking graph, Address Judge và full transcript đạt 236 test cùng 367 subtest.
- Ruff trên các tệp Python đã sửa và `git diff --check` đều đạt. Review độc lập trên diff tích hợp không phát hiện vấn đề cản trở tích hợp.
- Một test warmup bổ sung, `test_lifespan_serves_during_warmup_and_joins_workers_before_close`, lỗi do fixture thiếu `gsm_obs_enabled`. Lỗi đã tái hiện trên baseline `3703601` và nằm ngoài con số 295 test ở trên.

Các commit riêng để review hoặc rollback gồm V11 `f7dc5e5`, G7 `5eb00ba` và G4 `da2f437`.
