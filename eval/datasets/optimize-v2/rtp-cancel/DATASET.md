# Dừng phát RTP Optimize V2

## Mục đích

Đo thời gian worker dừng phát RTP khi khách chen lời trong phép thử trên replica.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** **Một lượt** từ cấu hình RTP cancel overlay. Đầu vào là WAV thử nghiệm chồng lên phản hồi đang phát.
- **Cách xây dựng và gán nhãn.** Nhóm dùng cùng kịch bản cho lần đối chứng và lần thử overlay. Card này mô tả lượt overlay được trình bày trong README. Mốc chấm lấy từ lần dừng phát ở worker.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã lượt thử dừng phát trên replica. |
| `input` | Tên fixture chen lời, phản hồi đang phát và cấu hình thử. File WAV gốc chưa xác định. |
| `ground_truth` | Mốc dừng phát tại worker. Chưa xác minh được nhãn đầu ra khóa trước lần chạy. |
| `metadata` | Trạng thái thiếu audio và lý do. |

## Trích từ dataset

**Giới hạn dữ liệu.** Bộ dữ liệu có một lượt. Chưa tìm thấy WAV của lượt đó hoặc nhãn đầu ra được khóa trước khi đo, nên card không có cặp input và ground truth để trích.

## Chỉ số sử dụng

Worker RTP Cancel Time.

## Tệp dữ liệu và kết quả

File JSON chứa đúng một lượt, với tên fixture và điều kiện chen lời từ hồ sơ lần đo. Chưa tìm được WAV chính xác của lượt này nên trường audio để trống.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/rtp-cancel.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/rtp-cancel-v2.manifest.json)
