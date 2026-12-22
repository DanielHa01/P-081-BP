## Bài toán

Khi đặt xe qua tổng đài, khách thường phải mô tả địa chỉ, nghe báo giá và xác nhận nhiều thông tin bằng lời. Nếu địa danh trùng tên hoặc khách đổi điểm đến giữa chừng, chuyến có thể bị đặt sai tuyến hoặc sai giá. GSM-08 giúp khách thực hiện các bước này bằng tiếng Việt ngay trên web và cho phép tổng đài viên tiếp tục hỗ trợ từ phần hành trình khách đã khai báo.

## Trải nghiệm đặt xe

Khách nói với trợ lý Bé Xanh hoặc nhập tay để chọn điểm đón và điểm đến. Trợ lý hỏi lại khi có nhiều địa điểm phù hợp, đọc lại hành trình và báo giá theo hạng xe. Khách có thể chỉ xem giá, đổi phương án hoặc xác nhận đặt. Khi khách yêu cầu hỗ trợ, tổng đài viên nhận ca cùng thông tin hành trình và gửi lời mời thoại. Sau khi khách chấp nhận, hai bên có thể trò chuyện ngay trên web. Nhân viên đọc lại hai địa chỉ để khách xác nhận, sau đó đọc hạng xe và tổng cước để khách đồng ý lần cuối trước khi đặt. Chuyến được lưu vào lịch sử của khách để xem chi tiết hoặc đặt lại.

## Giải pháp kỹ thuật

- **Giọng nói và hội thoại.** Trình duyệt truyền âm thanh PCM qua WebSocket. Máy chủ dùng Silero VAD để phát hiện lúc khách ngừng nói, Google Speech-to-Text Chirp 2 để nhận dạng từng lượt nói và Google Text-to-Speech Chirp 3 HD để đọc phản hồi. LangGraph điều phối hội thoại, còn DeepSeek nhận diện ý định và thông tin khách muốn thay đổi.
- **Bản đồ, cước và phân xe.** VietMap tìm địa chỉ, tra địa chỉ từ GPS và tính tuyến riêng cho ô tô, xe máy. Backend tính cước theo quãng đường và hạng xe. Bản MVP sử dụng 3.000 xe điện mô phỏng thuộc 4 hạng tại 71 điểm tập kết. Khi phân xe, hệ thống xét trạng thái sẵn sàng, quãng đường tới đón và tầm chạy còn lại để xe có thể hoàn thành chuyến với mức dự phòng.
- **Giao dịch đặt xe.** Ví dụ, khi khách nói “đổi điểm đến sang Nội Bài”, hệ thống giữ điểm đón và tra lại điểm đến. Khi hành trình thay đổi, báo giá cũ mất hiệu lực. Backend chỉ ghi chuyến khi xác nhận của khách khớp với hành trình, hạng xe và báo giá còn hiệu lực. Nếu chuyến đã được ghi nhưng khách mất mạng trước khi nhận mã, ứng dụng có thể gửi lại yêu cầu với cùng khóa chống xử lý trùng để lấy kết quả của lần đặt đó.
- **Kiến trúc.** Hai giao diện khách hàng và tổng đài viên dùng React, TypeScript và Vite, cùng gọi API viết bằng Python/FastAPI. PostgreSQL lưu dữ liệu chuyến, Redis quản lý yêu cầu OTP email và giới hạn lượt thử. Hệ thống được đóng gói bằng Docker, dùng Nginx để phục vụ web và chuyển tiếp kết nối WebSocket.

## Tính khả thi và hướng phát triển

MVP đã tích hợp luồng từ tìm địa chỉ đến nhận mã chuyến và tra cứu lịch sử. Nhóm dùng pytest và Playwright để kiểm thử. Trong môi trường QA, hai phiên Chromium độc lập đóng vai khách và tổng đài viên, dùng âm thanh và GPS mô phỏng để kiểm tra thoại hai chiều, kết nối lại sau khi ngắt mạng và đối chiếu chuyến do nhân viên đặt với lịch sử của khách.

Hướng phát triển tiếp theo là hỗ trợ đặt xe theo lịch, kết nối với tổng đài điện thoại qua SIP/PSTN và tích hợp dữ liệu vận hành của đội xe để cập nhật vị trí tài xế trên bản đồ.
