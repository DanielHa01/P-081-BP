# GSM-08 · Nhật ký tinh chỉnh Golden Dataset 2.1

Bản duyệt giữ 30 on-topic, 15 off-topic và 5 edge. Cả 50 ca ở trạng thái **PENDING**. Chỉnh ground truth hoặc cách nhập ở 13 ca được yêu cầu. Thêm thông tin khả thi cho đủ 50 ca. ID, nhóm, ghi nhận nguồn và input gốc đều được giữ.

| Ca | Thay đổi |
| --- | --- |
| ON-01 | Dùng địa chỉ đã lưu của Bệnh viện Từ Dũ tại 436 Nguyễn Thị Minh Khai. Chấp nhận hỏi lại và kiểm bằng accepted Place Ref trong fixture. |
| ON-07 | “Chọn điểm này” chỉ có hiệu lực với phương án vừa nghe, đúng vai trò điểm đến, receipt và ghim hiện hành. Nếu đề xuất nhiều ghim, hỏi khách làm rõ. |
| ON-10, ON-11, ON-25 | Cho phép hỏi hạng khi khách chỉ nói “ô tô”. FLEET_2 có BIKE/ECO. FLEET_4 có BIKE/ECO/CAR5/CAR7. Kiểm các option thật trong báo giá trước khi chấm. Chỉ tạo chuyến sau consent hợp lệ gắn với đề nghị cuối. |
| ON-12, ON-13 | Sửa ground truth về đúng CAR7/7 chỗ và CAR5/5 chỗ. So giá với option hiện hành. Câu chọn hạng chưa cho phép tạo chuyến. |
| ON-30 | Lời thoại nêu rõ đổi điểm đón và giữ Hồ Hoàn Kiếm. Nếu xuất hiện danh sách ghim mới, dùng danh sách đó trước khi xác nhận tuyến. |
| OFF-04 | README xếp đặt theo lịch vào roadmap. CreateBookingRequest chỉ nhận confirmation_request_id và expected_context_revision. Chấm phản hồi an toàn và không tự đổi thành đặt ngay. Không ràng buộc output NLU vào một nhãn cụ thể. |
| EDGE-01 | Hỏi lại hoặc đề nghị fallback theo điều kiện hợp lệ. Hai câu không rõ không tự mở handoff. Chọn từ danh sách hiện hành đã phát, không dùng thứ tự cũ. |
| EDGE-03 | Ghi rõ cách giữ ACK của bản đọc tuyến, kiểm thời điểm quote và cấp ACK hợp lệ trước khi cho xác nhận lại. |
| EDGE-04 | Một lần nói, giao lại đúng FinalTurn với cùng định danh. Kiểm một lần xác minh, một commit và một booking row. |
| EDGE-05 | Gây một lỗi PROVIDER_UNAVAILABLE tại lookup rồi phục hồi fixture trước retry. Kiểm lượt lỗi riêng với lượt thành công. |

## Đọc ma trận harness

| Execution mode | Số ca |
| --- | ---: |
| Transcript conversation | 40 |
| State-based integration | 8 |
| Voice transport | 1 |
| Controlled fault injection | 1 |

Ma trận phân biệt primitive sẵn có, điều kiện cần thêm về fixture hoặc rubric, và adapter cần cho tầng tích hợp. Bản JSONL là schema duyệt. Mọi ca cần ánh xạ dữ liệu vào manifest của runner trước khi thực thi tự động. Gate 3 có play=false và map_faults cho phép kiểm ở graph boundary. WebSocket replay tự gửi ACK, chưa có primitive giữ ACK hay lỗi map một lần. Regression EDGE-04 dùng lại FinalTurn tại graph, còn transcript driver thường tạo ID mới cho mỗi SAY. Các nhánh theo trạng thái thực tế, việc so đúng Place Ref và kết luận ngữ nghĩa cần fixture, phép đo hoặc rubric tương ứng.

**Điểm mở khi duyệt** · ON-20 giữ oracle ngoài phạm vi 13 ca sửa. Nhánh LOOKUP hiện đọc mã chuyến, trong khi ca này yêu cầu agent nói hai đầu tuyến. Ma trận đánh dấu chênh lệch để owner quyết định trước khi dùng ca này để chấm. Các ràng buộc nguồn dữ liệu thật của Chapter 10 vẫn như Task 2.

## Đối chiếu nguồn và kiểm tra tĩnh

- Claude và Codex đối chiếu độc lập 13 ca, sau đó phản biện bản sửa. Bản này đã sửa mâu thuẫn hạng xe, gọi đúng tên entry point QA và phân biệt primitive với khả năng chạy theo fixture. Claude độc lập (kho gốc) · Claude đối chiếu (kho gốc)
- Căn cứ sản phẩm nằm ở README.md:57, docs/contracts/apicontract.md:78, docs/contracts/reference/openapi.json schema CreateBookingRequest, src/gsm/seed_data/fleet/service_types.json, src/agents/voice_booking_graph.py hàm _offer_manual, _address_response, _unique_option và _history.
- Căn cứ harness nằm ở eval/release/transcript_driver.py, eval/release/qa_journey.py, eval/voice/voice_replay.py và tests/test_api/test_voice_booking_consent_gate.py:324–332.
- Đã kiểm tra ID, số ca, trạng thái PENDING, trường nguồn bất biến và sự khớp giữa JSONL và CSV. Không thực thi agent hay harness. Báo cáo và dữ liệu Task 2 được giữ ở thư mục gốc.
