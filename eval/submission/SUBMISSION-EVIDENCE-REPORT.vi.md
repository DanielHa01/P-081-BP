# GSM-08 · Bàn giao bằng chứng Demo Day

Bộ hồ sơ review nằm trong `eval/submission/` của worktree riêng tại commit `9972d194c0a7451a5bbe0881e4f424c4c502ab60`. Reviewer bắt đầu từ [chỉ mục theo tuyên bố](EVIDENCE-INDEX.md). Các báo cáo Production Baseline, Optimized V1 và STT gốc tiếp tục ở `eval/reports/`. Thay đổi ở đó giới hạn ở chỉ mục STT.

## Cấu trúc hồ sơ

| Thư mục | Nội dung |
|---|---|
| `eval/reports/` | Báo cáo Baseline, V1, STT, NLU, thoại và các tệp hiện có dùng để đối chiếu. |
| `eval/submission/benchmark/`, `b2/`, `stt/` | Kết quả máy đọc, báo cáo B2 gốc và sau phục hồi, crosswalk STT. |
| `eval/submission/golden/`, `task3/`, `task3.1/` | Dataset đóng băng, phê duyệt, provenance, 24 cặp gốc và 50 cặp sau phục hồi. |
| `eval/submission/task4/`, `task5/`, `cost/` | Coverage, ma trận tính năng, đối chiếu ngành và kiểm toán chi phí. |
| [Danh mục Drive](EXTERNAL-EVIDENCE.md) và [locator lưu kho](archive-locators.csv) | Vị trí bằng chứng lớn, quyền đọc và các tham chiếu gốc không được nhân bản vào repo. |

## Kết quả kiểm tra

Gói mới khoảng 4,2 MB trước các file danh mục sinh tự động. Toàn bộ nhóm tài liệu và bằng chứng được lập hash trong repo khoảng 18,5 MB. Manifest có thêm 20 file Drive đã băm, 5 thư mục Drive và 8 tệp gốc hạn chế truy cập. Hai ảnh B2 được mở để kiểm tra trực quan và chỉ hiển thị tổng hợp thử nghiệm.

## Xác minh và khoảng trống

- Golden v2.1 khớp SHA-256 `89d5e4366679b09ef163dde8de00ea7fc46d302fba51006e4ccd5f576c8e6381`. Ledger có 50 phê duyệt ngày 09/12/2026. Bảng tra 7 ca nối các locator Windows trong bản đóng băng với bằng chứng nguồn theo ID. [Ledger](golden/OWNER-REVIEW.csv) · [Bảng tra](golden/source-ref-bridge.csv)
- Chỉ mục STT cũ có 106 lượt liên kết. Có 3 lượt vốn dùng được và 24 lượt được nối đến bản repo. 79 lượt còn lại được phân loại là tài sản archive cục bộ và có locator trong crosswalk. Báo cáo STT gốc còn liên kết theo layout standalone, dùng crosswalk để tra. [Chỉ mục STT](../reports/stt-benchmark/ARTIFACT-INDEX.md) · [Crosswalk](stt/link-crosswalk.csv)
- Bản sao dành cho reviewer sửa locator và bỏ liên kết trực tiếp đến log hoặc transcript chưa có đích phù hợp. Hash của bản gốc và bản nộp được lưu khi có nguồn. Bản đóng băng và các điểm số được giữ nguyên. Tài sản ngoài repo đã có URL thì dùng ID Drive xác định từ kho gốc. Quyền reviewer chưa xác minh được vì connector trả 404 cho các đích đã thử. [Manifest](evidence-manifest.csv) · [Chi tiết ngoài repo](EXTERNAL-EVIDENCE.md)
- Bộ kiểm tự động dò dấu hiệu thông tin xác thực, token, PII và đường dẫn máy trên file văn bản, đồng thời lập danh mục file nhị phân. Kết quả được báo ở mức file và loại dấu hiệu. Phép dò văn bản chưa bao phủ dữ liệu bên trong ảnh hay archive ngoài repo. [Kết quả kiểm](link-validation-report.json)

Các số đếm và dung lượng lấy từ [kết quả kiểm dạng JSON](link-validation-report.json). [Biên bản kiểm tra chéo](claude-codex-cross-review.md)
