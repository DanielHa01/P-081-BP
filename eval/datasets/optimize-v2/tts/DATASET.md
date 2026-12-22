# Văn bản tổng hợp giọng nói Optimize V2

## Mục đích

Đo thời gian VieNeu tạo khung PCM đầu tiên và chi phí mô hình theo phút âm thanh.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** **30 câu** lấy từ phản hồi của các phiên đặt xe mô phỏng, gồm sáu nhóm, mỗi nhóm năm câu gồm câu ngắn, địa chỉ, menu, tuyến, giá và xác nhận đặt xe.
- **Cách xây dựng và gán nhãn.** Nhóm khóa văn bản dùng chung cho ba cấu hình TTS. Một mẫu có thể là cả phản hồi hoặc một đoạn nguyên văn. Văn bản đầu vào là nội dung tham chiếu cần đọc.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã câu dùng để tổng hợp. |
| `input` | Văn bản truyền vào adapter VieNeu và vị trí trong file nguồn. |
| `ground_truth` | Văn bản cần được đọc, trùng với văn bản đầu vào. |
| `metadata` | Nhóm phản hồi, phạm vi trích và trạng thái công bố văn bản. |

## Trích từ dataset

Văn bản gốc vừa là đầu vào vừa là nội dung cần đọc.

| Input và ground truth · văn bản |
|---|
| Nói số, tên, hoặc địa chỉ khác để tìm lại. |
| Bác chọn loại nào ạ? |
| Bác có muốn đặt chuyến này không? |

## Chỉ số sử dụng

TTS First Audio p50 và TTS Model Cost per Audio Minute.

## Tệp dữ liệu và kết quả

File JSON có 30 bản ghi. Văn bản tham chiếu trùng với đầu vào cần đọc. Có 10 câu xem được nguyên văn. Với 20 câu nội bộ, bản ghi ghi rõ hạn chế công bố và chỉ tới dòng tương ứng trong nguồn.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/tts-v2.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/tts-v2.manifest.json)
