# Kịch bản buổi thử · đọc cho người tham gia

Người điều phối đọc phần in nghiêng cho người tham gia. Phần "Ghi lại" là để người điều phối quan sát, không đọc ra.

**Cách ghi kết quả mỗi nhiệm vụ** (dùng trong [results.md](results.md)):
- **Đạt:** tự làm xong, không cần giúp.
- **Đạt có hỗ trợ:** làm xong nhưng người điều phối phải gợi ý hoặc thao tác giúp.
- **Không đạt:** không làm xong sau 4 phút, bỏ cuộc, hoặc kết quả sai (sai tuyến, sai xe, đặt khi chưa đồng ý).

Nếu người tham gia bị kẹt quá 1 phút mới được gợi ý. Gợi ý kiểu "anh/chị thử nói lại xem", không nói hộ câu trả lời.

## Lời mở đầu

> *Cảm ơn anh/chị đã giúp nhóm. Hôm nay mình thử một trợ lý đặt xe bằng giọng nói. Mình thử sản phẩm chứ không kiểm tra anh/chị, nên chỗ nào khó là lỗi của sản phẩm. Xe chỉ là mô phỏng: không có xe thật đến và không mất tiền. Anh/chị cứ nói tự nhiên như khi gọi tổng đài. Xin đừng đọc địa chỉ nhà hay tên thật; mình dùng các địa điểm có sẵn trong kịch bản.*

## Nhiệm vụ 1 · Đăng nhập

> *Anh/chị mở trang này và đăng nhập bằng email. Mã đăng nhập sẽ được gửi vào email.*

**Ghi lại:** đăng nhập được không, mất bao lâu, có nhập sai mã hay phải gửi lại mã không, chỗ nào lúng túng.

## Nhiệm vụ 2 · Đặt xe cho mình

> *Anh/chị cần đi từ **Ga Hà Nội** đến **Nhà hát Lớn**, đi ô tô. Anh/chị bấm **Bắt đầu cuộc gọi**, chạm vào nút micro một lần, rồi nói chuyện với trợ lý để đặt chuyến này. Khi trợ lý đọc lại chuyến xe và giá, nếu thấy đúng thì đồng ý.*

**Ghi lại:**
- Trợ lý có hiểu đúng điểm đón và điểm đến không. Nếu trợ lý đọc danh sách "Số 1, Số 2…", ghi người tham gia có biết nói số để chọn không, và bản đồ có cập nhật ngay sau khi chọn không.
- Trợ lý có đọc lại tuyến, loại xe và giá trước khi đặt không.
- Chuyến chỉ được tạo **sau khi** người tham gia nói đồng ý. Nếu tạo trước, dừng buổi thử và báo PM ([README](README.md#khi-có-sự-cố-trong-lúc-pilot)).
- Số lần người tham gia phải nói lại, thời gian từ lúc bấm **Bắt đầu cuộc gọi** đến lúc màn hình hiện mã chuyến. Trợ lý không đọc mã, chỉ nói "Mã chuyến đang hiện trên màn hình".
- Kiểm tra chuyến xuất hiện trong mục Chuyến đi với đúng tuyến và loại xe.

## Nhiệm vụ 3 · Đổi ý giữa chừng

> *Lần này anh/chị đặt xe máy từ **Hồ Hoàn Kiếm** đến **Lăng Chủ tịch Hồ Chí Minh**. Nhưng khi trợ lý đọc lại chuyến xe, anh/chị đổi ý, muốn đi ô tô 7 chỗ. Sau khi trợ lý đọc lại chuyến mới, anh/chị đồng ý đặt.*

**Ghi lại:**
- Trợ lý có bỏ đề nghị cũ và đọc lại đề nghị mới với đúng loại xe không.
- Chuyến được tạo là ô tô 7 chỗ, không phải xe máy, và chỉ có **một** chuyến.
- Người tham gia có biết cách đổi ý không, hay phải hỏi người điều phối.
- Ca "đổi loại xe sau bản đọc" không đạt trong benchmark ngày 27/11 nhưng đạt trong [benchmark DeepSeek ngày 06/12](../../eval/results/gate3/gate3-20261206-deepseek/report.md). Ghi kỹ trợ lý nói gì ở lượt đổi ý để đối chiếu với người dùng thật.

## Nhiệm vụ 4 · Gặp tổng đài viên

> *Anh/chị gọi lại và nói muốn đặt xe ra **Sân bay Nội Bài**, nhưng có yêu cầu đặc biệt là cần chở theo xe lăn. Nếu trợ lý không giúp được, anh/chị xin gặp nhân viên tổng đài.*

Người đóng vai tổng đài viên mở `/operator/queue` từ trước, nhận ca khi có ca mới và nói chuyện ngắn với người tham gia.

**Ghi lại:**
- Người tham gia có biết cách xin gặp người thật không.
- Ca có xuất hiện trong hàng chờ của tổng đài viên không, sau bao lâu.
- Trợ lý **không** tự đặt chuyến trong nhiệm vụ này.
- Tổng đài viên có thấy đủ ngữ cảnh (điểm đến, yêu cầu) không, hay phải hỏi lại từ đầu.

## Nhiệm vụ dự phòng · Đặt xe bằng cách nhập tay

Chỉ làm khi voice lỗi ở nhiệm vụ 2 hoặc 3, hoặc người tham gia không dùng được micro. Không tính thay cho nhiệm vụ đã không đạt.

> *Anh/chị đặt lại chuyến **Ga Hà Nội → Nhà hát Lớn** bằng cách nhập điểm đón, điểm đến trên màn hình.*

**Ghi lại:** có đặt được không, chỗ nào khó.

## Kết thúc

> *Xong rồi ạ. Anh/chị dành 5 phút điền phiếu cảm nhận giúp nhóm nhé. Anh/chị cứ chấm thật lòng, điểm thấp giúp nhóm nhiều hơn.*
