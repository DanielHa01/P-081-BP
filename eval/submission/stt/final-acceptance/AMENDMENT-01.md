# AMENDMENT-01 · Reliability quan sát cho chọn thành phần STT

**2026-12-03 · Chỉ đạo trước outcome · Chờ Reviewer duyệt độc lập.** Người dùng chọn tiếp tục panel 500 mẫu để chọn thành phần STT cho kiểm thử tích hợp GSM-08 và sửa đúng hai quy tắc reliability. Giới hạn chi cho cùng kế hoạch là **USD 1,492 tổng cộng**, gồm mọi khoản áp dụng. Chỉ đạo (kho gốc)

## Quy tắc quyết định

| Gate | Trước sửa | AMENDMENT-01 |
| --- | --- | --- |
| Failed/Empty | Cận trên một phía 95% ≤1% | FP32 trên đúng R 400 cặp chính hợp lệ. Đếm hợp failed hoặc empty theo rubric. Đạt khi `100 × count ≤ 400` |
| Incomplete | Cận trên một phía 95% ≤1%, tính uncertain ở cận trên | Cùng R và mẫu số. Quyết định bi quan bằng incomplete xác nhận + uncertain hợp lệ. Đạt khi `100 × count ≤ 400` |

0–4 đạt, 5 trở lên trượt. Báo known-only và pessimistic, với 3 confirmed + 1 uncertain cho 4/400 đạt, 4 confirmed + 1 uncertain cho 5/400 trượt. Báo cận KL theo cụm một phía 95% và sensitivity singleton; cận chỉ làm thông tin báo cáo, có ghi rõ proxy hay nhóm đã xác minh. Fail/empty và incomplete vẫn rời theo rubric. Invalid evidence hoặc thiếu primary pair làm mất tính hợp lệ của block. Cách ly block, lưu nguyên trace chẩn đoán, báo ID thiếu/invalid/quarantine và dừng quyết định reliability khi không đủ 400 cặp chính hợp lệ. Các thống kê trên phần quan sát có mẫu số riêng. Không tách người nói trùng, thay clip, bỏ ca dài, đếm replay hoặc chạy lại.

SyER giữ cận trên **CI ghép cặp hai phía 95% ≤ +3 đpt**. CER, hai mẫu p95 latency, bốn gate entity, RTF, workload và cap CPU/RAM, coverage, quyền, ngưỡng và tiêu chí khác, quota, weights và dependency giữ nguyên. Hai cờ reliability quan sát có thể đạt dù U95 vượt 1%. Kết luận kỹ thuật chỉ phục vụ chọn thành phần để kiểm thử tích hợp khi mọi tiêu chí khác và toàn vẹn cũng đạt. Quyền kiểm thử, quyền triển khai/trọng số/dữ liệu và chứng nhận reliability production cần bằng chứng và phê duyệt riêng.

## Bản áp dụng và bộ kiểm

- SPEC (kho gốc) và PLAN (kho gốc) bản hiện tại. Bản trước giữ nguyên byte ở SPEC cũ (kho gốc) SHA-256 `155ece933eb5e7c86820485080cd9ac927fc0bb54bd1ebeef50ee42e6578b1e4` và PLAN cũ (kho gốc) SHA-256 `2d10f3d47fa74ffcd3681c932646f8c9e8b361a75c9c53b1c71e3427f3f957b9`. Bản candidate, precision, code và bằng chứng trước sửa được lưu cùng thư mục lịch sử.
- Freeze và reviewer evidence dùng `methodology_revision=AMENDMENT-01`. Bộ phân tích chặn revision cũ hoặc lệch nhau. Artifact có thể kiểm lại bằng `& ../.venv/Scripts/python.exe -B -m unittest -v test_phase2 test_amendment01`. Fixture sửa đổi chạy qua join, trace, phân loại, chấm và report trên PCM thủ tục, kiểm 0/4/5, uncertain quanh ngưỡng, denominator/ID trùng, invalid block và trần phí. Không có dữ liệu kê khai như kết quả benchmark.
- Báo giá itemized được giữ nguyên byte làm bằng chứng về 5.595 giây kênh. Trần USD 2 trong hồ sơ chi lịch sử không cấp thêm ngân sách cho sửa đổi này. `financial_preflight` trong candidate và kiểm authorization fixture áp USD 1,492. Có 500 eval + 5 smoke, một physical attempt/mục, 0 retry. Đối soát cước và quyền (kho gốc)

Reviewer phải duyệt phương pháp đã sửa. Acoustic quality, quyền theo hoạt động, bằng chứng project/billing/transport, freeze ký và cấp quyền smoke/full là các xác minh riêng. Candidate chưa được phép chạy. Candidate (kho gốc)
