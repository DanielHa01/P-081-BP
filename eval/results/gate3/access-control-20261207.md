# T-033 · Phân quyền nhận ca và xem chuyến · 07/12/2026

**Phụ trách thực hiện và bàn giao:** Phạm Trấn Quốc. **Chạy tự động:** SOL, với bốn danh tính tổng hợp độc lập (NV A, NV B, Khách A, Khách B). Chỉ dùng ca và chuyến được tạo trong cơ sở dữ liệu QA.

Hai lượt FastAPI TestClient và PostgreSQL 16 loopback trên Windows, bắt đầu lúc **15:37:40** và **15:39:18** (UTC+7), mỗi lượt **8/8 đạt**. Bộ kiểm dùng phiên hợp lệ và gọi REST trực tiếp. Nguồn kiểm là `Quoosc@6987ea160d232e2e6549e9db62ba9cdfcdc58d49` với thay đổi chưa commit, REST 1.16.0 và migrations đến 018.

| Vai trò | Trạng thái trước → sau | Operation | HTTP kỳ vọng → thực nhận, cả hai lượt | Dữ liệu quan sát | Kết quả local |
|---|---|---|---|---|---|
| NV A | `WAITING` → `WAITING` | `GET /operator/handoffs` | 200 → 200 | Hàng chờ trả dữ liệu rút gọn và không trả quote của khách. | Đạt |
| NV A | `WAITING` → `CLAIMED` | `POST /operator/handoffs/{id}/claim` | 200 → 200 | Nhận đúng ca thử. | Đạt |
| NV A | `CLAIMED` → `CLAIMED` | `GET /handoffs/{id}` | 200 → 200 | Chi tiết ca được phân xuất hiện cả trước và sau khi NV B thử nhận. | Đạt |
| NV B | `CLAIMED` của NV A → giữ nguyên | `GET /handoffs/{id}` | 404 → 404 `NOT_FOUND` | Không trả `data` hay ngữ cảnh ca. | Đạt |
| NV B | `CLAIMED` của NV A → giữ nguyên | `POST /operator/handoffs/{id}/claim` | 409 → 409 `HANDOFF_ALREADY_CLAIMED` | Chỉ lỗi xung đột. NV A vẫn đọc được, NV B vẫn nhận 404. | Đạt |
| Khách B | Một chuyến `CONFIRMED` → giữ nguyên | `GET /bookings/{id}` | 200 → 200 | Mã trong chi tiết trùng mã chuyến do chính phiên Khách B đặt thử. | Đạt |
| Khách A | Một chuyến `CONFIRMED` của B → giữ nguyên | `GET /bookings/{id}` | 404 → 404 `NOT_FOUND` | Không trả `data` hoặc mã chuyến B. | Đạt |

Lệnh dùng PostgreSQL QA cô lập đã cấp `GSM_TEST_DATABASE_URL`:

```powershell
python -m pytest tests/test_api/test_gsm_postgres.py -k 'operator_verbal_consent_books or operator_workspace_ownership or two_customers_compete or claim_and_withdraw_race or booking_cancellation_deadline' -q
```

Các ca cùng nhóm kiểm quyền ghi chú, đặt hộ, nhận/rút ca đồng thời, tranh chấp phân xe cuối cùng và hủy trái quyền. [Kiểm thử](../../../tests/test_api/test_gsm_postgres.py) · [Hợp đồng REST](../../../docs/contracts/apicontract.md)

## Nghiệm thu web trên host · 07/12/2026

**Kết quả: Đạt trong phạm vi Quốc xác nhận** với hai khách A/B và một tổng đài viên. SOL thao tác trên web từ 16:30 đến 16:42 (UTC+7). Quốc cung cấp mã xác minh từ các hộp thư đã cấp quyền. Lượt kiểm chỉ tạo một chuyến điều phối mô phỏng và một ca hỗ trợ QA với hai địa danh công cộng tại Hà Nội.

Host `https://gsm-va2.duckdns.org` trả HTTP 200 cho `/ready` và `/login` lúc 16:20 và 16:42:32 UTC+7. Web và API cùng SHA `8a5658a34e64bc9a719c03d427c327bc007601df`. API công bố `built_at=2026-12-06T13:50:50Z` (20:50:50 UTC+7). OpenAPI tại SHA này ghi REST 1.16.0. Host trả 404 ở `/api/v1/openapi.json`, nên phiên bản hợp đồng được đối chiếu từ commit phát hành.

| Giờ (UTC+7) | Vai trò và thao tác | Quan sát trên web | Kết quả |
|---|---|---|---|
| 16:30–16:31 | Khách B gửi lại một mã và xác minh | Trang chuyển sang bước OTP và đăng nhập thành công. | Đạt |
| 16:34:05 | Khách B đặt một chuyến và mở lịch sử | Mở được chi tiết với cùng mã chuyến và đúng hai địa danh trên biên nhận. | Đạt |
| 16:37:07 | Khách A tìm đúng mã chuyến QA của B trong lịch sử | Không có kết quả và không xuất hiện thẻ chi tiết của chuyến. | Đạt |
| 16:37:15 | Khách A mở đúng liên kết chi tiết của chuyến QA vừa tạo | Trang báo “Không tìm thấy chuyến hoặc bác không có quyền xem chuyến này.” Không hiện mã hoặc hành trình của B. | Đạt |
| 16:40:09–16:41:01 | Tổng đài viên làm mới hàng chờ, nhận ca QA và mở chi tiết | Có đúng một ca mới khớp thời điểm và lý do của phiên B. Hàng chờ ghi “Xem sau khi nhận”. Sau thao tác nhận, workspace mở đúng ca và hiện hai điểm. Khách B thấy “Nhân viên đã tiếp nhận”. | Đạt |
| 16:41:41 | Tổng đài viên kết thúc ca QA | Quay về hàng chờ, ca vừa nhận không còn nút nhận. Phiên B nhận trạng thái kết thúc. | Đạt |

Các dòng trên là quan sát trình duyệt trên host qua giao diện thông thường. Mã HTTP 404/409 của ma trận quyền được chứng minh bằng FastAPI/PostgreSQL cô lập ở phần trên. Chưa ghi nhận trực tiếp status REST của các thao tác đã xác thực trên host. Ca tổng đài viên thứ hai bị từ chối chỉ chạy local theo phạm vi đã chốt. Chuyến mô phỏng vẫn nằm trong lịch sử của tài khoản QA. Không lưu mã OTP, phiên, email, mã chuyến hay định danh ca vào báo cáo.
