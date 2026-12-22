# T-032 · Reliability · 07/12/2026

**Phụ trách thực hiện và bàn giao:** Phạm Trấn Quốc. **Chạy tự động:** SOL. Ca kiểm dùng danh tính thử và địa danh tổng hợp.

| Môi trường | Thông tin xác minh |
|---|---|
| Local QA | Chromium 148, 1440 × 900, Windows, Vite :5483 → FastAPI :58081 → PostgreSQL 16 cô lập. Đăng nhập seed/cookie thật cho R1, R2, R4. `NONVOICE_PILOT`, giá đồ án và điều phối mô phỏng. Places/Routes dùng HTTP fixture. |
| Phiên bản local | REST 1.16.0. API `/ready.release.sha` = `6987ea160d232e2e6549e9db62ba9cdfcdc58d49-dirty`. Bản build thử có cùng thẻ `gsm-release-sha`. Kịch bản chạy qua Vite từ cùng checkout. API QA chạy từ source nên `release.built_at` trống. |
| Host Gate 3 | `g08va.duckdns.org` hết thời gian chờ ở `/ready` và `/login`. Chưa biết SHA, giờ build hoặc HTTP status. Chưa yêu cầu gửi OTP. Docker local :8080 cũng không phản hồi. |

Giờ bên dưới là UTC+7. Số booking được truy vấn trực tiếp trên PostgreSQL theo lượt đặt thử do mỗi ca tạo. Nhật ký chỉ ghi kết quả đối chiếu mã, không ghi mã hay định danh ca.

| Ca | Số lượt | Kết quả local | Booking thừa |
|---|---|---|---|
| R1 · Mất mạng lúc đặt | 2 mỗi biến thể | Đạt cả trước khi POST đến API và sau commit 201 | 0 |
| R2 · Tải lại | Hai vòng đủ năm mốc sau sửa | Đạt sau sửa lỗi BUG-014 | 0 |
| R3 · OTP | 2 mỗi biến thể | Đạt UI với HTTP fixture và đồng hồ mô phỏng. Quốc đã xác nhận luồng email thật ở mục R3. | Không áp dụng |
| R4 · Bản đồ | 2 mỗi biến thể local | Đạt tìm địa chỉ thủ công khi chặn mạng trình duyệt và khi dịch vụ giả lập trả 503. Chưa chạy thoại. | 0 |

## R1 · Mất mạng lúc xác nhận

| Lượt | Giờ xác nhận kết quả kiểm | Tình huống | Phản hồi từ lúc bấm | Cách khôi phục | Booking |
|---|---|---|---|---|---|
| 1 | 15:42:35 | R1b · API đã ghi và trả 201, Chromium làm mất phản hồi | 3.966 ms, hiện thông báo đang kiểm tra kết quả | Khi có mạng lại, app tìm operation `SUCCEEDED` và hiện đúng mã | 0 → 1 |
| 1 | 15:43:04 | R1a · Chromium hủy POST trước API | 10.133 ms, có nút gửi lại khi chưa tìm thấy yêu cầu | Đối soát operation 404, gửi lại đúng body và khóa idempotency | 0 → 0 → 1 |
| 2 | 15:44:41 | R1b · API đã ghi, mất phản hồi | 2.721 ms | Operation `SUCCEEDED`, mã hiển thị đúng | 0 → 1 |
| 2 | 15:45:02 | R1a · POST bị hủy trước API | 6.303 ms | Operation 404, gửi lại cùng body và khóa | 0 → 0 → 1 |

## R2 · Tải lại giữa luồng

| Mốc F5 | Lượt 1 | Lượt 2 | Kết quả ở cả hai lượt | Booking |
|---|---|---|---|---|
| R2a · Sau đăng nhập | 15:43:06 | 15:45:04 | Phiên cookie phục hồi, không cần đăng nhập lại | 0 |
| R2b · Sau khi lưu hai điểm | 15:43:21 | 15:45:18 | Tải đúng cuộc gọi cũ. Mở nhập tay và thấy nguyên hai điểm | 0 → 0 |
| R2c · Đang xem giá | 15:43:26 | 15:45:24 | Báo giá còn dùng được sau khi tải lại | 0 → 0 |
| R2d · Trước xác nhận cuối | 15:43:32 | 15:45:31 | Phục hồi màn xác nhận, vẫn cần thao tác đặt | 0 → 0 |
| R2e · Ngay sau phản hồi 201 | 15:43:37 | 15:45:36 | F5 rồi mở lịch sử, thấy đúng mã chuyến | 0 → 1 |

**BUG-014 (Cao/P1).** Vòng đầu trước sửa, khoảng 15:32–15:34, R2b trắng ô điểm đón dù đã lưu và phiên web khôi phục thành công. API log ghi `createCall` mới sau khi khách mở nhập tay. Đường khởi tạo bằng tay chỉ nhớ ID trong bộ nhớ React, trong khi reload dựa vào tham chiếu theo người đăng nhập trong tab. [CallPage](../../../frontend/src/pages/customer/CallPage.tsx) cập nhật tham chiếu khi đổi cuộc gọi, xóa khi về Home. API vẫn đọc và kiểm quyền cho cùng ID. Ca hồi quy và [tracker](../../../project_management.xlsx) đã cập nhật.

## R3 · OTP hết hạn

Hai lượt Chromium từ **15:42:08–15:43:02**, tổng **8/8** (ba biến thể Reliability và một ca focus/dán mã, mỗi ca hai lần). Cấu hình phát hành dùng hạn 180 giây và chờ gửi lại 60 giây. Lượt này kiểm hành vi UI bằng fixture nên không đo thời gian nhận thư hay thời gian hết hạn thực tế.

| Bước | Kết quả cả hai lượt | Đồng hồ hoặc lớp lỗi |
|---|---|---|
| R3a · Hết hạn và yêu cầu mã mới | Có báo mã không hợp lệ, sau đó UI báo hết hạn và khóa xác minh. Xin mã mới rồi đăng nhập thành công. | Đồng hồ test nhảy 56 giây tới hạn fixture và thêm 6 giây để bật gửi lại. |
| R3b · Gửi lại sớm | Server fixture trả 429 kèm 95 giây, UI hiện thời gian đợi. Bốn lần submit nhanh phát đúng một request. | HTTP fixture và đồng hồ test. |
| R3c · F5 lúc nhập mã | Trang phục hồi metadata challenge, cho nhập và xác minh tiếp. | Reload thật trong Chromium, API OTP được mô phỏng. |

**Kiểm thủ công bằng email.** Phạm Trấn Quốc xác nhận đã đăng nhập bằng OTP email, chờ mã hết hạn, yêu cầu gửi lại và đăng nhập thành công bằng mã mới. Bằng chứng là xác nhận trực tiếp của Quốc; thời điểm cụ thể, SHA, số lượt và phản hồi của server khi nhập mã cũ chưa được ghi nhận.

## R4 · Lỗi dịch vụ địa chỉ

Khi người dùng bắt đầu sửa điểm đón, hệ thống đã bỏ lựa chọn cũ của chính ô đó theo cơ chế chống báo giá từ ghim cũ. Điểm đến đã lưu vẫn giữ nguyên qua lỗi và hồi phục. Ca kiểm giới hạn ở tìm và chọn địa chỉ thủ công. Ca thoại với provider lỗi còn chờ môi trường voice QA.

| Lượt | Giờ xác nhận kết quả kiểm | Lớp tạo lỗi | Phản hồi | Khôi phục | Booking |
|---|---|---|---|---|---|
| 1 | 15:43:54 | R4a · Chặn request gợi ý và tìm tại Chromium | 752 ms, hiện trạng thái cần kiểm tra yêu cầu | Gỡ chặn, kiểm operation 404, gửi lại cùng yêu cầu và chọn được điểm | 0 → 0 |
| 1 | 15:43:58 | R4b · Dịch vụ địa chỉ kiểm thử trả 503 qua FastAPI | 1.339 ms, có lỗi tại ô | Tìm lại thành công, giữ điểm còn lại | 0 → 0 |
| 2 | 15:45:53 | R4a · Chặn ở Chromium | 694 ms | Tìm và chọn lại được, giữ điểm còn lại | 0 → 0 |
| 2 | 15:45:57 | R4b · Upstream fixture trả 503 | 1.212 ms | Tìm lại được, giữ điểm còn lại | 0 → 0 |

Lệnh diễn tập với PostgreSQL QA đã cấp `GSM_INTEGRATION_DB_ADMIN` và Vite trỏ tới API loopback:

```powershell
$env:GSM_INTEGRATION_MODE='pilot-fixture'
$env:GSM_INTEGRATION_UI='http://127.0.0.1:5483'
$env:GSM_INTEGRATION_SCENARIO='reconcile,replay-after-404,reliability-reload,reliability-maps'
python -X utf8 -m scripts.gsm_integration.run
# Trong frontend/
npx playwright test --config playwright.live.config.ts otp.spec.ts --workers=2 --repeat-each=2
```

[Runner trình duyệt](../../../scripts/gsm_integration/browser.cjs) · [Mẫu nghiệm thu](TEMPLATE.md)

**Kết luận: Hoàn thành T-032 theo phạm vi Quốc chốt.** R1, R2, R4 có bằng chứng local ở trên; R3 bổ sung xác nhận dùng OTP email thật. Không quy kết các lượt local thành lượt trên host.
