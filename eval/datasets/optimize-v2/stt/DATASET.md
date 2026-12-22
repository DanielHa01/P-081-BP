# Nhận dạng giọng nói Optimize V2

## Mục đích

Đo lỗi chép lời tiếng Việt của ChunkFormer Native FP32 bằng audio đã khóa và transcript chuẩn.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** 100 clip gồm **70 clip tiếng Việt tổng quát từ nguồn công khai** (GigaSpeech2, ViMD) và **30 clip tổng hợp từ câu đặt xe** (không trộn thêm nhiễu).
- **Cách xây dựng và gán nhãn.** Đây là tập đánh giá ngoại tuyến được chọn từ kho STT đã đóng băng. Hai nhóm được giữ riêng để xem lỗi trên tiếng nói tổng quát và câu đặt xe.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã clip trong tập đánh giá. |
| `input` | Đường dẫn file PCM, kiểu mã hóa, tần số lấy mẫu và số mẫu PCM. |
| `ground_truth` | Transcript nguyên văn dùng để chấm lỗi nhận dạng. |
| `metadata` | Nhóm nguồn, điều kiện audio và tần số lấy mẫu của nguồn. |

## Trích từ dataset

Bảng hiện tên file và transcript chuẩn. Đường dẫn và thông số PCM nằm trong Dataset JSON.

| Input · file PCM | Ground truth · transcript |
|---|---|
| `13-31.pcm` | RỒI DƯA LEO NÈ RỒI XÚC XÍCH NÈ Á PHẢI CHO SỐT VÔ NỮA |
| `63_0272.wav.pcm` | Thì vụ việc xảy ra thì phải nói rằng là cũng không phải là lớn mà cũng không phải là nhỏ. |
| `syn-39.pcm` | Mình muốn đặt một chuyến xe số, kiểm tra giúp mình. |

## Chỉ số sử dụng

WER, SyER và CER trên 100 clip. WER miền đặt xe trên 30 clip tổng hợp (không trộn thêm nhiễu).

## Tệp dữ liệu và kết quả

File JSON có 100 bản ghi. Mỗi bản ghi chứa đường dẫn PCM đã kiểm tra trong kho dữ liệu gốc và transcript chuẩn, cùng nhóm mẫu để nhận diện 30 clip đặt xe.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/stt-v2.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/stt-v2.manifest.json)
