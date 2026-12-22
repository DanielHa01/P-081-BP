# GSM-08 · Đối chiếu Claude–Codex

Claude chạy bộ pytest tại commit `9972d194c0a7451a5bbe0881e4f424c4c502ab60` và lưu dữ liệu thô. Codex lập ma trận test-to-feature từ mã test ở cùng commit, đối chiếu riêng coverage JSON, XML và JUnit, rồi chạy bổ sung một nhóm test PostgreSQL với container cục bộ riêng. Claude đối chiếu ngược cả 48 dòng CSV với mã nguồn đã ghim và hai tệp JUnit. [Ghi chú đo](claude-coverage-notes.md) · [Rà soát của Claude](claude-feature-spotcheck.md)

| Kiểm tra | Kết quả |
| --- | --- |
| Line coverage suite chính | JSON, XML và tổng từng tệp đều cho 8.696/11.850 dòng (73,38%). |
| Kết quả suite chính | JUnit có 1.272 testcase (1.106 PASS, 12 FAIL, 154 SKIP), khớp log. 378 subtests đạt được báo riêng. |
| Traceability | 48 test ID hoặc tên spec duy nhất và đúng dòng nguồn. 25 mục unit, 18 integration, 5 browser/E2E hoặc lịch sử. |
| Phép chạy PostgreSQL bổ sung | JUnit có 14 testcase, 12 PASS và 2 FAIL; JSON/XML khớp 4.219/11.683 dòng (36,11%) trên profile hẹp. |
| Trạng thái trong CSV | Biến thể tham số gộp theo tên hàm, outcome chính và bổ sung tách riêng. 8/18 điểm integration có thực thi; không có browser test mới. |

Cả hai bên giữ phán quyết FAIL của pytest, gồm cả assertion câu đọc mã chuyến trong hai biến thể mất kết quả commit. Việc test đã đi qua assertion một booking, idempotency SUCCEEDED và snapshot đúng ID được mô tả như bằng chứng ở phần đã thực thi. Test graph tra lịch sử dùng backend fixture và không được dùng để chứng minh phân quyền. Phân quyền lịch sử và chi tiết có bằng chứng ở test PostgreSQL hủy/tra chuyến trong nhóm bổ sung.

Suite toàn phần với PostgreSQL bị chặn ở biến thể False của `test_live_ticket_audio_drain_barge_in_and_booking_share_postgres`, tại lần đọc WebSocket. Không có kết quả coverage từ lần đó. Kết quả chính dùng archive, còn kết quả PostgreSQL chọn lọc có mẫu số riêng. Hai tập dữ liệu không được cộng thành coverage toàn phần. Log bị chặn (kho gốc) · Trace (kho gốc)
