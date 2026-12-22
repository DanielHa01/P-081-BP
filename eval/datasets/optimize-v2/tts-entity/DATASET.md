# Thực thể trong âm thanh TTS Optimize V2

## Mục đích

Kiểm tra xem các thực thể quan trọng còn nhận ra được sau khi ChunkFormer chép lại audio do VieNeu tổng hợp.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** **12 WAV trên mỗi cấu hình**, chọn từ 30 văn bản của bộ đo TTS. Tập con có hai mẫu từ mỗi nhóm phản hồi, tổng cộng **55 lượt thực thể tham chiếu** mỗi cấu hình.
- **Cách xây dựng và gán nhãn.** Ba cấu hình dùng chung 12 nội dung và cùng nhãn thực thể. Danh sách tham chiếu được gán theo câu và đối chiếu với bản chép lời. Manifest ghi các trường nội bộ bằng tham chiếu để đối chiếu.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã nội dung của mẫu WAV. |
| `input` | Đường dẫn WAV VieNeu, tần số lấy mẫu, số kênh và độ rộng mẫu. |
| `ground_truth` | Danh sách thực thể chuẩn có thể công bố, số thực thể và nguồn nhãn đầy đủ. |
| `metadata` | Nhóm phản hồi và trạng thái công bố nhãn. |

## Trích từ dataset

Bảng hiện tên WAV và toàn bộ thực thể chuẩn của từng mẫu được trích. Thông số audio nằm trong Dataset JSON.

| Input · file WAV | Ground truth · thực thể |
|---|---|
| `menu-01.wav` | số 1, số 2, số 3, nhà hát thành phố, đường đồng khởi, cổng chính |
| `price-01.wav` | 4 chỗ, 5 chỗ, 7 chỗ, xe máy, bốn mươi chín nghìn, năm mươi tám nghìn, bảy mươi lăm nghìn, hai mươi bảy nghìn, 8 phút, 9 phút |
| `price-02.wav` | 4 chỗ, 5 chỗ, 7 chỗ, xe máy, ba mươi bốn nghìn, bốn mươi nghìn, năm mươi hai nghìn, mười tám nghìn, 2 phút |

## Chỉ số sử dụng

Entity Match sau STT.

## Tệp dữ liệu và kết quả

File JSON ghép 12 WAV VieNeu thực tế với danh sách thực thể được phép công bố, tổng số nhãn chuẩn và bản ghi chấm gốc cho từng WAV. Các nhãn nội bộ được giữ ở nguồn.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/tts-v2.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/tts-entities-v2.manifest.json)
