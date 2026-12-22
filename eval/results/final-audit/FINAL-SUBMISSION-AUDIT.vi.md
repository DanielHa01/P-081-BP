# GSM-08 · Audit cuối hồ sơ nộp Demo Day

**Quyết định · CONDITIONAL GO.** Bản ứng viên tài liệu sẵn sàng cho chủ dự án duyệt. Việc nộp phụ thuộc vào đối chứng thủ công, chấp thuận provenance Golden, quyền Drive và xác nhận các phần pilot còn thiếu.

**Main đã fetch** `a05bcba65f44ba4f6c745c97ac92295417dfecc9`. Bản ứng viên là worktree tách riêng tại commit này, với thay đổi tài liệu chưa commit. Các kết quả Golden và coverage vẫn ghim `9972d194`. Baseline lịch sử, benchmark ghép V1 và pilot giữ phạm vi và mốc riêng. [Báo cáo chính](../report.md) · [Ma trận tuân thủ](FINAL-COMPLIANCE-MATRIX.md)

## Những gì đã xác minh

| Hạng mục | Kết quả |
|---|---|
| Tích hợp | Đưa hồ sơ Task 6–7.1 lên nền main mới. README dẫn trực tiếp tới báo cáo, Production Baseline, Optimized V1 và chỉ mục. Giữ các điểm dẫn từ tài liệu cũ tới bằng chứng trước pilot. Không có thay đổi source so với main đã fetch. Các file pilot giữ nguyên byte theo Git. |
| Chương 10 và số liệu | Đúng sáu mục và thứ tự. Tính và truy nguyên 97 dòng tuyên bố kỹ thuật, đối chiếu 12 dòng pilot với bảng buổi thử, khảo sát và nhật ký sửa. Golden đủ 50 cặp trong phạm vi graph/fixture, Pass@2 37/50 và Pass^2 34/50. Line coverage là 8.696/11.850 (73,38%) trên phạm vi backend đã ghi. |
| Golden và manifest | File Golden khớp SHA-256 `89d5e4366679b09ef163dde8de00ea7fc46d302fba51006e4ccd5f576c8e6381`, đủ 50 phê duyệt. 282 hash file repo, 20 file Drive qua ổ gắn và 8 file gốc hạn chế nội bộ đều khớp. Trong manifest Task 6, chỉ dòng README được cập nhật để phản ánh main mới và link mới. |
| Đường dẫn | Đã kiểm README, báo cáo và liên kết bằng chứng trong repo ở mức file và fragment. Bốn điểm dẫn lịch sử đến báo cáo cũ vẫn có đích. Trong báo cáo gốc giữ nguyên, còn 274 lượt link theo layout STT standalone và 11 lượt fragment Markdown V1. Dùng chỉ mục STT/crosswalk và bản HTML V1 để truy bằng chứng tương ứng. |
| Drive | Thử không đăng nhập trên toàn bộ 25 URL trong danh mục. 5 thư mục chuyển tới đăng nhập, 20 file trả HTTP 401. Khớp hash trên ổ của chủ sở hữu chỉ xác minh nội dung lưu, chưa xác minh được quyền của reviewer. |
| Rà soát dữ liệu | Dò các mẫu credential, key, bearer token, email và số điện thoại trên file văn bản trong phạm vi ứng viên và hồ sơ pilot liên kết. Không phát hiện mẫu thuộc các nhóm đó. Các locator máy cũ còn trong Golden nguyên byte và các hàng provenance gốc, có bảng tra trong repo. File ảnh/PDF chỉ vào danh mục nhị phân và nội dung bên trong archive ngoài repo không được quét bằng biểu thức chính quy. |

[Link validation](final-link-validation.json) · [Integrity và phạm vi quét](final-integrity-verification.json) · [Bằng chứng ngoài repo](../../submission/EXTERNAL-EVIDENCE.md) · [Kiểm tra chéo](claude-codex-cross-review.md)

## Việc chủ dự án cần xử lý

| Điều kiện còn mở | Hành động trước khi nộp |
|---|---|
| **Đối chứng thủ công chưa thực hiện** | Duyệt chạy một người theo luồng thủ công hiện hành và agent trên đúng 10 ca khóa, ghi thời gian, chất lượng, chi phí theo protocol. Hai mươi dòng template vẫn trống. Nếu không kịp, xin quyết định của BTC về phần bắt buộc còn thiếu. [Protocol](../manual-baseline/MANUAL-BASELINE-PROTOCOL.vi.md) |
| **Provenance Golden chưa có chấp thuận của BTC** | Hỏi BTC liệu bộ 50 ca đã duyệt, gồm 5 mẫu public, 9 adapted, 36 synthetic và 0 ca REAL_USER GSM-08, có đáp ứng yêu cầu về nguồn hay không. Không thay dữ liệu hoặc ground truth trong ứng viên này. [Nguồn Golden](../../submission/golden/DATASET-PROVENANCE.md) |
| **Reviewer chưa được xác minh quyền Drive** | Dùng tài khoản reviewer thực tế để mở các thư mục và file được liên kết, tải mẫu cần kiểm và đối chiếu SHA-256. Chỉ cấp quyền cho đúng đối tượng, giữ giấy đồng ý và log hạn chế ở kho phù hợp. Đối với tài sản chỉ có locator nội bộ, xác nhận cách cung cấp khi cần. [Danh mục Drive](../../submission/EXTERNAL-EVIDENCE.md) |
| **Pilot có số liệu, phần truy nguyên và retest còn mở** | Hồ sơ nêu 5 người thử và CSAT 3,8/5, với 5/5 đặt được nếu tính hỗ trợ và 2/5 tự hoàn thành. Người phụ trách xác nhận SHA tại ngày thử, đối tượng ngoài nhóm, quyền trích dẫn, các ô ghi chú còn thiếu và kết quả thử lại sau sửa. Không suy ra đã retest từ test kỹ thuật hoặc commit mới. [Hồ sơ pilot](../../../docs/pilot/results.md) |

Không chạy benchmark mới. Không thay đổi tài nguyên cloud, sản phẩm hoặc dữ liệu đã xác minh. Chưa commit, push hoặc merge.
