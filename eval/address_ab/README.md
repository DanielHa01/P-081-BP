# Jev và DeepSeek khi chọn địa điểm

Chạy cùng danh sách địa điểm trên hai bộ đánh giá. DeepSeek dùng hàm đánh giá địa điểm của ứng dụng. Jev trả một quyết định cho vai trò điểm đón hoặc điểm đến và một nhãn cho từng ứng viên trong cùng request. Cả hai đi qua cùng hàm chuyển nhãn sang quyết định đề xuất, hỏi lại, giữ nguyên hoặc không có kết quả.

26 ca đã gắn nhãn trong `cases.jsonl` gồm 9 danh sách lấy tối đa ba gợi ý đầu từ VietMap cho địa danh công cộng và 17 danh sách tự tạo. Mỗi ca khóa câu khách nói, hành động và các ID đúng. Các ca có một đáp án đặt kết quả đúng ở cả vị trí 1, 2 và 3. Phần này đo bước judge trước khi ứng dụng xác minh tọa độ.

Lấy key ở [TypeSafe Console](https://console.typesafe.ai/keys). Lưu `TYPESAFE_API_KEY` và `DEEPSEEK_API_KEY` vào `.env` local. Chạy từ gốc repo. Dùng `--provider deepseek` hoặc `--provider jev` để chạy riêng, thêm `--limit 2` để thử kết nối.

```powershell
.venv\Scripts\python.exe -m eval.address_ab.compare --provider both --output .venv/address-ab/comparison.json
```

Report ghi số ca thử, số phản hồi hợp lệ, số đúng cả hành động và ID, số lần đề xuất sai, p50/p95 của phản hồi hợp lệ, token và chi phí ước tính. Phản hồi sai schema tính là một lần sai. `paired` so những ca nhận được phản hồi từ cả hai model, kể cả khi một bên trả sai schema. Lỗi mạng hoặc dịch vụ thiếu phản hồi có số đếm riêng. Một ca làm điểm trên toàn bộ tập thay đổi khoảng 3,8 điểm phần trăm. Đây là tập hồi quy được chọn có chủ đích. Tỉ lệ đo được chỉ mô tả 26 ca này.

Ước tính tháng 11/2026 dùng giá Jev $0.042/triệu input, output miễn phí. DeepSeek Flash dùng giá giờ cao điểm với input chưa cache là $0.30/triệu input và $1.20/triệu output, số thực trả có thể thấp hơn. [Giá TypeSafe](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost) · [Giá DeepSeek](https://api-docs.deepseek.com/quick_start/pricing/) · [TypeSafe API](https://docs.typesafe.ai/introduction/quickstart)
