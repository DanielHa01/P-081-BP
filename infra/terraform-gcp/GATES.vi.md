# GSM-08 · Kiểm các điều kiện còn lại trước cutover

Ngày 06/12/2026. AWS tiếp tục phục vụ và giữ quyền ghi. GCP chỉ chạy rehearsal trên tài nguyên cô lập. Đây là lần kiểm bổ sung cho [báo cáo migration](REPORT.vi.md).

**Kết luận độc lập của Claude: GO để đặt lịch cửa sổ cutover sau khi chủ dự án phê duyệt.** Firewall được kiểm lại sau review và chỉ còn SSH qua IAP. Bản ghi A của production vẫn là `52.77.151.153` phía AWS. File review là `CLAUDE-GATE-REVIEW.md` trong thư mục bằng chứng.

| Điều kiện | Kết quả và bằng chứng |
| --- | --- |
| App trên DB đã restore | **PASS.** Exact image `3703601e`, mạng Docker internal, không publish. Restore từ dump đọc trên đĩa snapshot. Hai lần migrate giữ 18 migrations, 32 users, 24 bookings và 730 idempotency records. Token test ký riêng cho môi trường clone xác thực một khách hàng đã có và đọc được booking cũ. Bằng chứng `followup-preview-evidence.txt`. |
| Redis và sổ usage | **PASS.** Cùng RDB AWS được kiểm và nạp vào hai Redis cô lập. 8/8 khóa được nạp, các mốc hết hạn tuyệt đối khớp giữa hai bản restore. Google giữ 1.484 dòng journal và DeepSeek 475 dòng, đối chiếu byte/SHA. Bằng chứng `followup-state-tls-evidence.txt`. |
| TLS được CA công khai tin cậy | **PASS.** GCP phục vụ chứng chỉ AWS hiện có, Let's Encrypt YE1, hạn 26/02/2027 03:36 UTC. HTTPS qua local override giữ đúng hostname `g08va.duckdns.org`, `Verify return code: 0`, cùng SHA API. GCP chưa mở public ingress. DNS A production tiếp tục trỏ AWS. Bằng chứng `followup-tls-check.txt`. |
| Voice booking dương tính | **PASS trong phạm vi mô phỏng.** Test WebSocket hiện có trên mã đã deploy, provider voice/NLU/map được mô phỏng. Transaction PostgreSQL thật trên schema synthetic. Sau khi cố ý làm mất phản hồi của commit, hệ thống khôi phục trạng thái và chỉ ghi một booking `CONFIRMED`. Bằng chứng `followup-voice-rollback-evidence.txt`. |
| Restart app và VM | **PASS.** Boot ID đổi sau reboot thật. Docker, Caddy và Ops Agent tự chạy. API, PostgreSQL và Redis healthy. HTTPS trả `ready` đúng release, WSS 101, Redis PONG. Hai database của diễn tập rollback vẫn có đúng một booking đã xác nhận mỗi bên. Bằng chứng `followup-post-reboot-evidence.txt`. |
| Restore từ snapshot | **PASS.** Tạo đĩa 50 GB từ snapshot rehearsal, gắn chỉ đọc và mount `ro,noload`. Dump trên snapshot khớp byte với dump đã kiểm. Restore dump từ đĩa đó lên PostgreSQL clone và chạy kiểm app như trên. Đây là phục hồi dữ liệu từ snapshot trên VM cô lập. Bằng chứng `followup-preview-evidence.txt`. |
| Rollback sau ghi mô phỏng | **PASS trong phạm vi mô phỏng.** Đóng lượt ghi synthetic, dump schema GCP đã nhận ghi, restore vào database đích riêng. Khớp multiset 20 bảng. Cả nguồn và bản restore có 1 booking xác nhận và 7 idempotency records. Bằng chứng `followup-voice-rollback-evidence.txt`. |
| Credit và billing thực tế | **PASS.** Billing Console ghi **₫7.383.131,29**, còn **74 ngày** trial. Tổng chi phí tài khoản theo ngày sử dụng 01–06/12 khoảng ₫354.000, tiết kiệm ₫354.000, chi phí ròng ₫0. Đây là số dashboard đã làm tròn. Bằng chứng `followup-billing-evidence.txt`. |

Bằng chứng tại `D:/Dev/vinai/build-phase/gsm08-production-migration`. Đĩa restore tạm đã xóa. Snapshot gốc còn `READY`. Mốc thoại production-like 3,90 s trước đó chỉ tính từ lúc server bắt đầu xử lý lượt đến PCM đầu tiên server gửi. Trace `7588c626518bf1de4e7be2245f1343c7`.

Trước khi chuyển thật cần đóng nguồn ghi AWS và lấy final backup nhất quán, đồng bộ lại Redis, usage và chính sách giữ phiên hiện hành, chốt gia hạn chứng chỉ và mở ingress theo runbook. Rollback sau ghi phải chuyển dữ liệu từ GCP về trước khi mở ghi lại ở AWS.
