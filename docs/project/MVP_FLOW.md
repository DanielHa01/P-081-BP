# GSM-08 · Luồng đặt xe

## Đặt xe trên web

1. Khách xác minh email bằng OTP. Tên, ảnh đại diện và lịch sử gắn với tài khoản. Khách mở trợ lý hoặc nhập hành trình bằng tay khi phiên cho phép.
2. Ở màn **Lập hành trình**, khách chọn hai địa chỉ. Khi đã biết điểm đón, các gợi ý điểm đến ưu tiên khu vực lân cận. VietMap tính tuyến theo loại phương tiện.
3. Màn chọn xe hiển thị tối đa bốn phương án từ báo giá. Trong nhóm xe đang xem, phương án đủ điều kiện rẻ nhất được chọn sẵn để khách có thể bấm **Tiếp tục**. Khách có thể đổi xe hoặc dừng tại bước xem giá. Đồng hồ tính theo hạn báo giá do backend trả.
4. Khách kiểm tra tóm tắt rồi đồng ý đặt. Backend kiểm giá và xe lần cuối, ghi chuyến và trả `CONFIRMED` cùng mã chuyến. Popup tìm thấy xe cho biết tài xế, dòng xe và mã xe đã chọn từ danh mục.
5. Màn xác nhận vẽ đường hành khách và đường xe đến đón. Trong **Chuyến của tôi → Chi tiết chuyến đi**, nút **Xem vị trí tài xế** mở bản đồ của cùng chuyến. Bản đồ dùng vị trí xe trong danh mục tại lúc phân bổ.
6. Chủ chuyến có thể xác nhận **Hủy chuyến** trong 180 giây sau khi đặt thành công. Chuyến đã hủy còn trong lịch sử. Dừng đặt trước khi xác nhận chỉ kết thúc lượt đặt nháp. **Đặt lại hành trình** mở màn **Lập hành trình** với điểm đón và điểm đến đã điền từ chuyến cũ. Khách có thể sửa địa chỉ hoặc bấm **Xác nhận hành trình & xem giá** để nhận báo giá mới.

## Đặt xe bằng giọng nói

1. Trình duyệt kết nối Native LiveKit và gửi audio tới Voice Agent Worker. ChunkFormer chép lời khi Silero chốt lượt. LangGraph dùng cùng dịch vụ địa chỉ, báo giá và booking với giao diện nhập tay.
2. Khách cung cấp hoặc sửa điểm đón và điểm đến. Agent hỏi thêm khi thông tin chưa đủ, đọc lại tuyến và yêu cầu xác nhận tuyến trước khi lấy báo giá. Đổi một đầu tuyến giữ thông tin đầu còn lại và làm mất hiệu lực báo giá cũ.
3. Khi khách chọn xe, agent đọc phương án, tuyến và tổng cước. Khách đồng ý riêng với nội dung này. Jev hỗ trợ xác minh lời đồng ý. Backend đối chiếu báo giá còn hạn, người dùng và bằng chứng xác nhận trước khi tạo chuyến. Nếu kết quả chưa rõ do mất kết nối, đọc lại trạng thái hoặc đối soát thay vì gửi một lệnh tạo chuyến mới.
4. Khách có thể chuyển sang tổng đài viên. Khi chờ người hỗ trợ, AI ngừng điều khiển ca. Sau khi nhân viên nhận ca và khách chấp nhận lời mời, hai bên trao đổi qua WebSocket. Nhân viên có thể đặt hộ bằng luồng xác nhận dành riêng cho tổng đài.

[Bàn giao giao diện](FE_HANDOFF.md) · [API và điều kiện nghiệp vụ](backend-catalog/INTEGRATION.md) · [Hợp đồng thoại](../contracts/voicecontract.md)

## Quyết định MVP ngày 18/11/2026

Đích của sản phẩm là hỗ trợ đặt xe, hỏi giá và tra chuyến bằng hội thoại tiếng Việt. Quốc phụ trách ứng dụng và backend để nhóm voice/agent tích hợp sau. Sol làm và bàn giao backend trước. Mentor đối chiếu code với các ca nghiệm thu, báo kết quả cho Quốc. Terra bắt đầu refactor UI sau khi Quốc nhận bản review backend.

### Hành trình của khách tại mốc 18/11

1. Khách đăng nhập bằng số điện thoại và OTP. Backend cấp phiên và đọc vai trò từ PostgreSQL. Khách vào trang gọi, tổng đài viên vào hàng chờ.
2. Khách nói yêu cầu. Nếu nhận dạng chưa rõ, agent hỏi lại, sau đó cho nhập tay hoặc chuyển người hỗ trợ. Luồng nhập tay dùng được độc lập từ đầu. Hai kênh dùng chung ngữ cảnh và các phép tính của backend.
3. Với đặt xe hoặc hỏi cước, khách chốt điểm đón và điểm đến. Đặt cho mình có thể dùng GPS một lần để gợi ý điểm đón. Đặt hộ cần xác nhận địa chỉ cho người đi. Google Places tìm địa điểm, Google Routes tính đường đi theo từng loại xe.
4. Backend xét xe khả dụng theo loại, quãng đường xe đến điểm đón, quãng đường chở khách và pin dự phòng. Cước khách trả dùng quãng đường đón → đến theo biểu giá của loại xe. Trả các phương án đủ điều kiện, tối đa ba. Khách chọn phương án theo loại xe và cước. Nếu hết xe, báo lý do. Nếu nhà cung cấp bản đồ lỗi, báo sự cố dịch vụ. Hỏi giá hoặc từ chối kết thúc ở đây, số booking mới bằng 0.
5. Khách chọn phương án, đọc hoặc nghe tóm tắt, rồi đồng ý bằng nút hoặc giọng nói. Backend kiểm tra lại giá còn hiệu lực, bằng chứng đồng ý và xe đủ điều kiện. Khi giao dịch ghi thành công, **phản hồi xác nhận đầu tiên chứa booking_id, booking_code, cước đã chốt và trạng thái CONFIRMED**. Đây là điểm kết thúc của MVP. UI hiển thị mã ngay. Nếu yêu cầu bị gửi lại sau mất mạng, đối soát bằng cùng khóa để lấy cùng chuyến.
6. Khách tra chuyến của mình theo danh sách hoặc mã, xem giá lịch sử. Đặt lại dùng hai địa chỉ làm bản nháp, chốt lại và nhận giá mới. Khách có thể chủ động yêu cầu nhân viên. Hàng chờ cho phép rút khi còn chờ, nhân viên nhận ca kèm ngữ cảnh rồi trả về trợ lý hoặc kết thúc.

### Phạm vi nghiệm thu tại mốc 18/11

Quyết định này thay bước tạo booking chờ điều phối đối với mọi booking **mới**. Mô hình đội xe/pin seed được phép ở MVP. Tài xế nhận cuốc, theo dõi tài xế và vận hành sau đặt nằm ngoài phạm vi. Lịch sử cũ vẫn cần đọc được.

OpenAPI 1.4.0 mô tả booking xác nhận trong một giao dịch. BE_HANDOFF ghi kiểm thử B01–B09 và kết quả hậu kiểm của REST 1.4.0. [Hợp đồng API](../contracts/apicontract.md) · [Kết quả nghiệm thu](BE_HANDOFF.md).

[Bàn giao backend](BE_HANDOFF.md) · [Bàn giao frontend](FE_HANDOFF.md) · [Kiến trúc kỹ thuật](../architecture/technical-reference.md)
