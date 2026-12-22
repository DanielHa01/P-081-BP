# Frontend GSM-08 · desktop

Thiết kế desktop lấy source Figma làm chuẩn. C3 mở bản đồ trước báo giá. Trạng thái provider, đăng nhập và luồng đã nghiệm thu được ghi trong [bàn giao Voice Agent](VOICE_AGENT_HANDOFF.md).

Thiết kế tham chiếu là bản export Figma Make 1440×900 sáng/tối. Quyết định bố cục, chữ, màu và tương tác nằm trong [DESIGN.md](../../frontend/DESIGN.md). Xem [review 12 frame](FE_DESKTOP_CORRECTIONS_REVIEW.md) để mở đúng trạng thái và [bàn giao](FE_HANDOFF.md) để chạy lại các ca kiểm.

Thoại AI nhận media qua Native LiveKit/WebRTC. Relay tổng đài dùng WebSocket sau khi khách chấp nhận lời mời. Xem [hợp đồng Voice](../contracts/voicecontract.md) và [kiến trúc kỹ thuật](../architecture/technical-reference.md).

## Luồng trên web

- A1/A2 đăng nhập bằng OTP email. Popup **Thông tin cá nhân** đọc email đã xác minh, tên và avatar của tài khoản. Lịch sử và hồ sơ đã cập nhật được tải lại khi đăng nhập lần sau.
- C1/C2 mở phiên thoại. Khi cần, khách nhập tay ở C3 hoặc chuyển H1. C3–C6 giữ mic và quyền ngắt AI trong cùng phiên.
- C4 chọn sẵn phương án có thể đặt rẻ nhất trong nhóm đang xem. Khách được đổi xe trước khi tiếp tục. Khi giá hết hạn, khách lấy báo giá mới. C5 trình bày tóm tắt để khách đồng ý. Ở luồng tự đặt, C5.5 hiển thị kết quả sau thời gian quét tối thiểu và phản hồi `CONFIRMED`. Khi mất phản hồi, FE đối soát cùng khóa.
- C6 hiển thị xe đã phân, đường xe đến đón và hành trình của khách. C8/C9 đọc chuyến đã lưu. **Xem vị trí tài xế** quay về C6 của đúng chuyến. Chủ chuyến có 3 phút để hủy sau khi đặt thành công. **Đặt lại hành trình** cần chốt địa chỉ và lấy báo giá mới.
- H1 hiển thị hành trình, giá và mã chuyến khi nhân viên cập nhật. O1 cho nhân viên nhận ca. Trong O2, nhân viên nhập điểm đón và điểm đến, đọc lại để khách xác nhận bằng lời, rồi lấy báo giá và chọn xe. Khi nghe khách đồng ý với phương án và giá vừa đọc, nhân viên bấm đặt xe. Chuyến thuộc tài khoản khách và xuất hiện trong Chuyến của tôi.
- Trong ca đã nhận, khách có thể gửi một vị trí hoặc bật chia sẻ trực tiếp. Nhân viên thấy ghim, giờ đo và sai số. Hai ô địa chỉ của O2 dùng chung thành phần gợi ý với C3. Với chuyến đặt cho chính khách, nhân viên có thể tra địa chỉ gần ghim rồi chọn một kết quả làm điểm đón. Hai phía dùng chung điều khiển micro cho cuộc gọi hỗ trợ.

Các hành vi fallback, pin, giá và consent dùng [quy tắc nghiệp vụ](business-logic.md). Cấu hình demo/live/voice và cách chạy trình duyệt nằm trong [hướng dẫn FE](../../frontend/README.md).

## 1. Giữ khung, phân bố code

| Khu vực hiện có | Việc làm |
|---|---|
| src/app/providers, router, layouts | Chọn dependencies mock/real, auth/session lifecycle, route guards/layout |
| pages/auth/LoginPage | Login thật qua gateway; demo chọn tài khoản rõ nhãn, role từ session |
| pages/customer/CallPage | Một call coordinator kết hợp voice/booking/handoff; không nhiều hook mở mic |
| pages/customer/TripPage | Danh sách/chi tiết booking, giá và trạng thái; đặt lại route chưa chốt |
| pages/operator/QueuePage, CallWorkspacePage | Hàng chờ, claim, context, hỗ trợ, resolve |
| modules/*/api | Interface + mock/live implementations và DTO mapping; xuất public index |
| modules/voice/transport | LiveKitVoiceTransport cho thoại AI, WebSocketVoiceTransport cho relay tổng đài, DemoVoiceTransport cho UI demo |
| shared/api/http.ts, errors.ts | Một HTTP client; parse envelope, code/recovery_action; token inject từ app |
| shared/ui/styles/lib | UI dùng chung, không nhét logic đặt xe vào shared |

Không có sibling-module import; page/app là điểm ghép. Không rename module trips chỉ vì backend dùng bookings. Generated types nếu dùng tạo từ contract chuẩn; không sửa tay generated files.

## 2. Mock/live — yêu cầu bắt buộc

Trong thư mục frontend, `npm run dev:demo` bật fixture có trạng thái. `npm run dev` và `npm run dev:live` dùng gateway thật. Bản production dùng gateway thật.

App composition chọn một bộ dependencies nhất quán. Mock và real cùng interface/DTO/state; UI gọi gateway được inject. Không để component tự fetch, tự chọn mock hoặc catch lỗi live rồi trả fixture. Không comment code call API thật.

Mock store in-memory có trạng thái call→route→quote→confirmation→booking; mock mutation trả đúng hình dạng HTTP/gateway, giả lập latency có kiểm soát. Mock routes/cước là fixtures, không đưa công thức nghiệp vụ vào FE. Giữ reference IDs/revision/idempotency đúng. Data fixture nguồn chung nằm trong reference/examples.json; bổ sung kịch bản có schema đúng khi cần.

Scenario controls chỉ trong demo/test: happy path, address unclear, quote expired, no vehicle, pending→confirmed, unknown booking, API failure, human waiting/claimed/withdraw. Đây là panel dành cho kiểm thử, không thay voice-first UI trong live. Mock auth/data tách theo tài khoản; đổi tài khoản xóa query cache/context. Không lưu PII/token/audio localStorage.

Real implementation đầy đủ auth/calls/address/quotes/confirmation/bookings/trips/handoff; không để unavailableGateway làm kết quả cuối. Backend chưa chạy thì hiển thị lỗi kết nối đúng, không kết luận phải dừng làm real gateway. Dùng HTTP/WS test doubles để kiểm tra requests/errors mà không yêu cầu BE thật đã hoàn thành.
