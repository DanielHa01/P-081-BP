# Hiểu yêu cầu đặt xe Optimize V2

## Mục đích

Đo khả năng nhận diện ý định và xác định vai trò điểm đón, điểm đến từ văn bản tiếng Việt.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** **50 câu GSM tổng hợp**, dùng lại từ tập 205 câu miền đặt xe. Đây là **tập dev**, gồm các tình huống như đặt mới, sửa tuyến và chọn ứng viên.
- **Cách xây dựng và gán nhãn.** Từng câu được gán nhãn ý định, trạng thái và thao tác của slot. Bộ chấm F1 chiếu slot tuyến về cùng schema để so nhãn. Các giá trị văn bản nội bộ được giữ ở nguồn gốc.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã câu trong tập dev. |
| `input` | Câu nói, ngữ cảnh và các lượt thoại trước. |
| `ground_truth` | Ý định, nhãn slot và danh sách slot chuẩn. |
| `metadata` | Tập dev, nhóm kịch bản, nguồn nhãn và điều kiện đủ để chấm. |

## Trích từ dataset

Bảng hiện câu nói, intent và những slot được gán giá trị. Ngữ cảnh, lượt trước và toàn bộ nhãn slot nằm trong Dataset JSON.

| Input · câu nói | Ground truth · intent | Ground truth · slot được gán giá trị |
|---|---|---|
| Anh cần một chuyến xe ngay bây giờ. | `BOOK` | — |
| Nối máy cho tôi gặp tổng đài viên nhé. | `HANDOFF` | — |
| Cuốc liền trước ấy, chị muốn đi lần nữa, em đặt lại giúp chị. | `REBOOK` | `booking_for = SELF` |

## Chỉ số sử dụng

Intent Accuracy và Route Slot F1.

## Tệp dữ liệu và kết quả

File JSON có 50 bản ghi ghép câu đầu vào, ngữ cảnh và các lượt trước với intent, nhãn slot và điều kiện chấm. Các giá trị địa chỉ và mã đặt chuyến nội bộ được đánh dấu ngay trong bản ghi.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/nlu-v2.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/nlu-v2.manifest.json)
