# Truy xuất địa điểm VietMap Optimize V2

## Mục đích

Mỗi mẫu là **một câu truy vấn địa điểm** gửi tới VietMap Autocomplete. VietMap trả về danh sách địa điểm theo thứ hạng. Bộ chấm tìm kết quả đầu tiên có mã nằm trong danh sách đáp án của truy vấn đó.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** **50 truy vấn địa điểm công khai**, gồm 44 truy vấn lấy từ kịch bản hội thoại đặt xe, 4 truy vấn về địa danh đã xác minh và 2 truy vấn từ đợt kiểm tra địa chỉ trước đó.
- **Cách xây dựng và gán nhãn.** Với từng truy vấn, nhóm khóa trước các mã VietMap được chấp nhận. Nếu có nhiều mã trong đáp án, VietMap chỉ cần trả về một mã trong số đó. Manifest lưu các mã ở dạng ẩn danh.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã truy vấn Autocomplete. |
| `input` | Câu truy vấn đi vào VietMap. |
| `ground_truth` | Tập mã địa điểm hợp lệ và tên, địa chỉ nếu đã xác minh đủ để công bố. |
| `metadata` | Nhóm nguồn, phiên bản nhãn và trạng thái công bố. |

## Trích từ dataset

Bảng hiện tên của mọi địa điểm được chấp nhận. Các mục trùng tên vẫn được giữ riêng. Địa chỉ tương ứng nằm trong Dataset JSON.

| Input · truy vấn | Ground truth · tên địa điểm |
|---|---|
| Bảo tàng Mỹ thuật | Bảo Tàng Mỹ Thuật Thành Phố Hồ Chí Minh Phó Đức Chính |
| Bảo tàng Chứng tích Chiến tranh | Bảo Tàng Chứng Tích Chiến Tranh<br>Bảo Tàng Chứng Tích Chiến Tranh Cổng Chính Đường Võ Văn Tần<br>Bảo Tàng Chứng Tích Chiến Tranh Cổng Phụ Đường Lê Quý Đôn |
| Sân vận động Mỹ Đình | Sân Vận Động Mỹ Đình Cổng Đón Trả Khách Đường Lê Đức Thọ<br>Sân Vận Động Mỹ Đình Cổng Phụ Đường Lê Đức Thọ<br>Sân Vận Động Mỹ Đình Cửa Khán Đài A Phố Nguyễn Cơ Thạch |
| Bảo tàng Dân tộc học Việt Nam | Bảo Tàng Dân Tộc Học Việt Nam Đường Nguyễn Văn Huyên<br>Bảo Tàng Dân Tộc Học Việt Nam Đường Nguyễn Văn Huyên |

## Chỉ số sử dụng

VietMap Exact Place ID Top-1 và Top-5.

## Tệp dữ liệu và kết quả

File JSON có 50 bản ghi và danh sách mã đáp án tương ứng. Có 21 truy vấn xem được nguyên văn. 29 truy vấn được đánh dấu hạn chế công bố. Tên và địa chỉ của toàn bộ đáp án được xác minh cho 4 truy vấn địa danh và có trong trường `accepted_places`. Các tập đáp án còn lại giữ mã ẩn danh.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/vietmap-v2.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/vietmap-v2.manifest.json)
