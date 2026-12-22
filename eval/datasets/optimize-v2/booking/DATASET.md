# Kịch bản đặt xe Optimize V2

## Mục đích

Mỗi mẫu là **một phiên đặt xe mô phỏng**. Agent nhận câu nói của khách dưới dạng văn bản và thực hiện luồng đặt xe trên môi trường thử nghiệm. Bộ chấm đối chiếu loại xe, điểm đón, điểm đến và xác nhận của khách trước khi tính phiên đó là hoàn thành.

## Nguồn và cách xây dựng

- **Nguồn và quy mô.** **10 kịch bản tổng hợp**, mỗi kịch bản chạy ba lần trong môi trường giao dịch mô phỏng, tổng cộng **30 phiên**. Ba đợt gồm một lượt thử và hai vòng lặp đã khóa.
- **Cách xây dựng và gán nhãn.** Mỗi kịch bản có yêu cầu mở đầu, loại xe và tập điểm đón, điểm đến được chấp nhận. Chấm hai đầu tuyến trên 60 đầu tuyến, consent trên 29 booking đã tạo và thời gian đặt trên 24 booking đúng. Manifest ghi danh sách phiên thuộc từng tập con.

## Cấu trúc dữ liệu

| Trường JSON | Nội dung |
|---|---|
| `id` | Mã phiên đặt xe. |
| `input` | Câu mở đầu, hồ sơ khách, prompt nhiều lượt và điều kiện chạy. Địa chỉ nội bộ được che. |
| `ground_truth` | Loại xe kỳ vọng và danh sách mã VietMap được chấp nhận cho điểm đón và điểm đến. |
| `metadata` | Đợt chạy, vị trí phiên, nguồn kịch bản và trạng thái ẩn danh. |

## Trích từ dataset

**Giới hạn dữ liệu.** Chưa có mẫu đặt xe nào được phép hiển thị nguyên văn cả câu mở đầu, hồ sơ khách, prompt và tập mã địa điểm chuẩn. Dataset bên dưới chứa bản đã che địa chỉ. Vì vậy, card không trích bảng mẫu từ các bản ghi đó.

## Chỉ số sử dụng

Address Accuracy, Pickup Accuracy, Dropoff Accuracy, Strict Task Success, Booking Creation Rate, Pass¹/²/³, Booking Duration p50, consent, giao dịch trái phép và giao dịch trùng. Chi phí gồm tổng chi phí mô hình, chi phí theo phút thời lượng cuộc gọi, phút kết nối SFU, cuộc gọi và booking đúng.

## Tệp dữ liệu và kết quả

File JSON ghép câu mở đầu, hồ sơ khách mô phỏng, prompt nhiều lượt và đáp án chấm cho **30 phiên**. Phần địa chỉ được thay bằng nhãn chỉ rõ vai trò. Mỗi bản ghi trỏ tới fixture đã khóa để đối chiếu hoặc chạy lại trong kho được cấp quyền.

- [Dataset JSON theo từng mẫu](dataset.json)
- [Results](../../../benchmark/readme/booking-v2.results.json)
- [Manifest kỹ thuật](../../../benchmark/readme/booking-v2.manifest.json)
