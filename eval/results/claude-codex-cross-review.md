# GSM-08 · Kiểm tra chéo báo cáo Demo Day

Biên bản này ghi kết quả kiểm tra trên snapshot Task 7 trước khi tích hợp phản hồi pilot từ main. [Kiểm tra Task 8](final-audit/claude-codex-cross-review.md)

Claude viết bản hợp nhất đầu tiên từ các báo cáo và manifest đã lưu. Codex đọc độc lập Chương 10, kiểm tra bằng chứng và tích hợp bản nộp. Claude đọc lại bản tích hợp cùng ma trận yêu cầu và xác nhận thứ tự sáu mục. Các file Task 6, baseline, V1, dataset đã đóng băng và tài liệu feedback được giữ nguyên.

| Hạng mục | Kết quả kiểm tra chéo |
|---|---|
| Cấu trúc | Sáu đề mục khớp nguyên văn §10.5. Tóm tắt đặt trước mục 1. Test Coverage nằm trong “Kết quả định lượng”, manual và competitor chung mục “So sánh”. |
| Baseline và V1 | Mốc 4,558 s là QA lịch sử, một phiên và bốn lượt có audio. B1 được tính lại từ JSON nguồn. 40 cặp, p50 8,750 → 4,269 s và giảm 51,2%. B3 khớp 5/40 → 21/40. B4a giữ cả mẫu số công bố và archive. |
| B2 và Cost | Tách 29 cặp Phase 3 khỏi bảng tổng hợp phục hồi. Đối chiếu kết quả 5 ca phục hồi, sign test, mẫu số theo loại metric và cả chín receipt B2 After. Loại khẳng định về một trần lượt lớn hơn áp dụng chung cho recovery vì báo cáo các ca dùng cách ghi khác nhau. Tính lại cost từ số USD và tổng phút thoại. |
| Golden và coverage | Tính SHA-256 dataset và đếm ledger, rồi tái tính Pass@2, Pass^2, Outcome Consistency và tỷ lệ theo nhóm từ danh sách verdict từng ca. Đối chiếu mẫu số coverage, các test fail/skip, subtests và profile PostgreSQL riêng. |
| Manual, feedback và provenance | Hai bên chưa tìm được đối chứng thủ công ghép đủ 10 ca. Khi Task 7 được kiểm trên snapshot cũ, hồ sơ pilot còn là mẫu điền. Bản ứng viên Task 8 đã tích hợp bảng 5 buổi thử, khảo sát và các giới hạn công bố. [Pilot hiện tại](../../docs/pilot/results.md) Ma trận ghi riêng điều kiện nguồn Golden, giữ dữ liệu đã phê duyệt. |
| Liên kết và điều kiện còn mở | Đã bổ sung hai tệp còn trống khi Claude xem bản tích hợp. Đã kiểm 92 lượt liên kết tương đối, gồm 17 fragment, cùng 97 dòng tuyên bố và 282 hash Task 6. Kiểm lại bằng phiên không đăng nhập cho thư mục STT và B2 phục hồi đều chuyển sang đăng nhập. Link file báo cáo B2 trên Drive trả HTTP 401. Quyền của tài khoản reviewer cụ thể chưa xác nhận. Các con số vendor là số đã tra cứu trong Task 5 và đứng riêng theo ranh giới đo. |

[Ma trận yêu cầu và checklist](CHAPTER10-REQUIREMENT-MAPPING.md) · [Tuyên bố và nguồn](consolidated-claim-evidence.csv) · [Task 6 kiểm liên kết](../submission/link-validation-report.json)
