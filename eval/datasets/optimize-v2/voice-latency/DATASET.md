# Độ trễ thoại Optimize V2

## Mục đích

Đo thời gian từ khi khách dứt lời đến âm đầu ở Chromium và đo các chặng xử lý trong cùng lượt.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** **40 lượt dự kiến** dùng audio kịch bản tổng hợp qua mic ảo. Có **15 lượt hợp lệ** trong 3 cuộc gọi và **25 lượt lỗi kết nối trước media**. Tám lượt thiết lập nằm ngoài tập chấm.
- **Cách xây dựng và gán nhãn.** Lịch thử được khóa trước khi chạy, gồm nhập tuyến, chọn địa chỉ, xác nhận tuyến, chọn xe hoặc hỏi giá và phản hồi đề nghị đặt xe. Các lượt hợp lệ có mốc cuối tiếng nói và âm phát. Các lỗi kết nối được ghi riêng trong manifest.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã lượt theo lịch đã khóa. |
| `input` | Đường dẫn WAV, đoạn audio cần phát, bước hội thoại và thứ tự trong cuộc gọi. |
| `ground_truth` | Nhãn bước hội thoại cùng định nghĩa các mốc tham chiếu để đo thời gian. |
| `metadata` | Cuộc gọi, số thứ tự chấm và trạng thái xác minh audio. |

## Trích từ dataset

Bảng hiện đoạn WAV được phát và nhãn bước hội thoại. Cửa sổ phát và các mốc tham chiếu đầy đủ nằm trong Dataset JSON.

| Input · đoạn WAV | Ground truth · bước hội thoại |
|---|---|
| `call-01/fake-microphone.wav` (8–10,8 giây) | `route_entry` |
| `call-01/fake-microphone.wav` (32–33,06 giây) | `address_select_1` |
| `call-01/fake-microphone.wav` (80–81,52 giây) | `route_confirm` |

## Chỉ số sử dụng

Client-side TTFA p50, p95 và trung vị các chặng Graph, VAD, TTS.

## Tệp dữ liệu và kết quả

File JSON có cả **40 lượt dự kiến**, gồm 15 lượt hợp lệ và 25 lượt lỗi kết nối. Mỗi lượt có đường dẫn WAV, vị trí đoạn phát trong file và bước hội thoại đã gán trước. Các mốc đo thực tế nằm trong Results.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/ttfa-v2.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/ttfa-v2.manifest.json)
