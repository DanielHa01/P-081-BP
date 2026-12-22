# GSM-08 · Kiểm tra chéo bộ bằng chứng Demo Day

Claude lập danh mục và gói bản sao từ kết quả Task 2–5. Codex đọc nguồn gốc độc lập, xác minh các bản băm, trích xuất bộ tổng hợp V1, đối chiếu đường dẫn STT và kiểm tra cấu trúc trên worktree của `9972d194`. Claude đọc chéo chỉ mục trung tâm và kiểm lại từng loại đích trong bảng đối chiếu STT. Claude kiểm lại độc lập 280 checksum trong bản trước khi bổ sung tài liệu tham chiếu STT, không có sai khác. Codex xác nhận lại các hash trong bản cuối. Các thay đổi bên dưới chỉ tác động tới locator và bản sao để nộp.

| Kiểm tra | Kết quả |
|---|---|
| Golden v2.1 | SHA-256 khớp bản đã duyệt, 50 ca theo cơ cấu 30/15/5, ledger ghi 50 quyết định APPROVED. Bảy đường dẫn nguồn cũ giữ trong JSONL bất biến và có bảng tra nguồn theo case ID. Nêu rõ 0 ca REAL_USER của sản phẩm. |
| Kiểm thử và reliability | Đối chiếu 24 cặp ban đầu và 50 cặp sau phục hồi. Phạm vi graph, transcript và fixture được giữ riêng. Suite coverage 73,38% dùng mẫu số statements riêng; PG đầy đủ bị treo và kết quả PG bổ sung đứng riêng. |
| Benchmark và chi phí | Giữ báo cáo lịch sử, matched Before/After và kết quả phiên bản nộp theo build. Giữ B2 Phase 3 độc lập với phục hồi After, kết quả chi phí là ước tính từ B2 và có mẫu số phút cuộc gọi. |
| STT | Claude đối chiếu đúng 106 lượt xuất hiện trong chỉ mục cũ, gồm 3 đích repo sẵn có, 24 lần nối lại vào file repo và 79 locator archive cục bộ. Codex cập nhật hash của chỉ mục đã sửa trong crosswalk, gắn nhãn directory riêng và giữ các mục mất nguồn trong crosswalk. |
| Liên kết ngoài repo | Các URL Drive theo ID từ metadata ổ gắn. Kiểm tra SHA-256 trên nội dung các file liệt kê. Connector tài khoản này nhận 404 cho các đích đã thử, reviewer access còn mở. |
| An toàn dữ liệu | Các mẫu credential, token và PII được rà trên file text. Log raw, file nặng và transcript Golden giữ tại kho nguồn, kể cả khi đã tính hash để theo dõi. Dấu vết trên các báo cáo gốc giữ nguyên theo phạm vi nguồn. |

Biên bản số lượng, kết quả dò tự động và các đích còn hạn chế nằm trong [báo cáo kiểm](link-validation-report.json). Nguồn băm và những bản có sửa locator được ghi trong [manifest](evidence-manifest.csv).
