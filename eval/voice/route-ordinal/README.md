# Khách nói số sau khi nghe tuyến

Từ gốc repo, kích hoạt môi trường Python của dự án rồi chạy lệnh dưới đây. Lịch sử Git trên máy cần chứa hai commit trong bảng.

```shell
python -B eval/voice/route-ordinal/replay.py
```

Mỗi phiên bản chạy 13 ca trong một tiến trình Python riêng. Màn hình hiện mã từng ca, các điều kiện trượt và tổng số ca đạt. Trong thư mục kết quả mới, `baseline.json` và `candidate.json` lưu lời agent, ID điểm đón và điểm đến, nội dung được xác nhận đã phát, thao tác gọi công cụ và kết quả ở lượt tiếp theo. Bộ kiểm dùng `VoiceBookingGraphTests` với câu khách tổng hợp, diễn giải định sẵn và backend trong bộ nhớ. Phép thử chạy offline.

| Commit sản phẩm | Số ca đạt đã ghi nhận |
|---|---|
| `1c53eb41f77d6bc703c3d18d81fee37af085da79` | 7/13 |
| `b1a189747b9634d197bf2152ad88adcc72d1e993` | 13/13 |

Bản cũ hỏi lại địa chỉ hoặc mở lại danh sách cũ trong năm ca `no_list_pickup`, `no_list_dropoff`, `stale_single`, `stale_multi_pickup` và `stale_multi_dropoff`. Khách nói “Đúng rồi” ngay sau đó vẫn chưa nhận được báo giá. Trong ca `route_recall`, hệ thống giữ đúng tuyến và báo giá ở lượt sau, nhưng lời nhắc lại thiếu tên cả hai điểm. Bản sửa đạt sáu ca này và bảy ca đối chứng.

QA độc lập khóa ngữ cảnh, câu khách, diễn giải, hành vi mong đợi và lượt tiếp theo trước khi sửa. Mỗi dòng chạy trong một cuộc gọi mới. Bộ kiểm báo cho graph khi lời agent đã phát xong, rồi đối chiếu ID trong cả hai lượt của cùng cuộc gọi. ID có thể khác giữa các lần chạy. Số ca đạt mô tả hành vi với các diễn giải đã khóa. [Ca và tiêu chí chấm](frozen-oracle.json) · [Mã chấm](probe.py)

Trình chạy kiểm SHA-256 của bộ ca (`d405c6a8a67686634c6298e8d6af97324d871274594379334ce70b7bb8dd97ba`) cùng mã Git của graph và bộ kiểm trước khi nạp mã sản phẩm. Lệnh trả mã lỗi nếu dữ liệu hay phiên bản sai, nếu các điều kiện trượt trên bản cũ khác lịch sử, hoặc nếu bản sửa trượt bất kỳ điều kiện nào. Khi chạy từ thư mục khác, truyền `--repo <đường-dẫn-repo>` cho `replay.py`.
