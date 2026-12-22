# GSM-08 · Phase 2B — Phân giải hai địa chỉ song song

Baseline `59f8706` trên `Ama2352/flow-debug`. Phạm vi giới hạn ở finding G3. Phase 2A giữ hai TTL cache VietMap mặc định bằng 0.

## Kiến trúc

Trước đây, hai địa chỉ trong cùng lượt đặt xe đi qua hai chuỗi Autocomplete → Address Judge → Place → xác minh địa chỉ theo thứ tự. Sau thay đổi, hai chuỗi đủ điều kiện có thể chồng lấp. Graph nhận kết quả theo từng role và tiếp tục xử lý state trên luồng chính.

```mermaid
flowchart TD
    A[Lượt đặt xe có địa chỉ mới] --> B{Hai địa chỉ độc lập?}
    B -->|Có| C[Đọc và xác minh pickup]
    B -->|Có| D[Đọc và xác minh dropoff]
    B -->|Không| E[Phân giải tuần tự như trước]
    C --> F[Thu kết quả theo role]
    D --> F
    F --> G[Kiểm trạng thái phiên, epoch và revision]
    E --> H[Xử lý ứng viên hoặc yêu cầu làm rõ]
    G --> H
    H --> I[Graph cập nhật state qua backend hiện có]
```

Mỗi địa chỉ vẫn có chuỗi xử lý riêng, dùng Judge, Place và quy tắc xác minh hiện hành. Các worker chỉ làm tra cứu provider và trả kết quả. Bước gắn ứng viên, xử lý làm rõ và ghi trạng thái vẫn thực hiện theo thứ tự trên graph.

## Khi nào chạy song song

- Chỉ ở đường VietMap có Address Judge trong luồng đặt xe thoại. Cả pickup và dropoff phải là `SET` có truy vấn lấy từ lời khách và dấu hiệu vai trò rõ. Graph dùng kiểm tra vai trò hiện có để xác định điều kiện chạy.
- Nhánh tra một địa chỉ, truy vấn tham chiếu như “gần đó”, “đối diện”, “cùng tòa nhà”, lượt có đề xuất trước, lượt có yêu cầu xác nhận đặt xe hoặc thay đổi người đi, luồng hỏi giá và tra cứu thủ công giữ cách xử lý tuần tự.
- Mỗi lượt gửi tối đa hai tác vụ, dùng pool bốn worker chung trong tiến trình. Mỗi worker có session DeepSeek riêng và giữ trace context của lượt. Bộ giới hạn request vẫn dùng chung ledger, với phần giữ quota được tuần tự hóa trong tiến trình. VietMap tiếp tục dùng client và giới hạn đồng thời hiện có.

## Ranh giới cập nhật

- Khi một địa chỉ cần làm rõ, graph giữ địa chỉ đã xác minh làm điểm đi kèm trong đề xuất hiện có. Lượt làm rõ phải tiếp tục qua quy tắc chọn ứng viên.
- Khi provider lỗi, graph giữ fallback hiện hành và bảo toàn bản nháp trước lượt đó. Nếu một nhánh lỗi sớm, nhánh đã khởi chạy bên kia vẫn có thể tiêu thụ lượt gọi provider.
- Nhánh song song đọc thêm snapshot sau khi thu kết quả để đối chiếu trạng thái phiên, revision và audio epoch trước khi dùng ứng viên. Backend vẫn giữ kiểm tra tại điểm ghi. Các thao tác xác nhận và tạo booking tiếp tục đi qua tool hiện có.

## Quan sát và đo thử

- Span `graph.address_resolution.pickup` và `graph.address_resolution.dropoff` đo từng nhánh. Span `graph.address_resolution.parallel` đo từ lúc gửi tác vụ đến khi hai nhánh hoàn tất, gồm thời gian chờ worker. Span `graph.address_resolution.sequential` đo nhánh chạy lần lượt. Span `graph.address_resolution.results` đo xử lý kết quả sau phần I/O song song. Lỗi theo role, lượt chưa phân giải và lượt chỉ thành công một phần được ghi qua telemetry hiện có.
- Microbenchmark cục bộ chạy graph với backend giả lập, hai địa danh công cộng và ba bước chờ cố định 30/40/30 ms cho mỗi địa chỉ. Mỗi chế độ có bảy lượt đo sau warm-up. Test kiểm hai role, tối đa một nhánh đồng thời khi chạy tuần tự và đúng hai khi chạy song song.

| Chế độ | Trung vị | Khoảng đo |
|---|---:|---:|
| Tuần tự | 206,7 ms | 205,6–242,9 ms |
| Song song | 111,2 ms | 104,4–130,7 ms |

Đây là thời gian chạy graph trên dữ liệu giả lập. Chưa đo latency provider thật, latency thoại E2E hay tác động khi nhiều phiên tranh worker.

Khi pool đã bận, các lượt mới có thể chờ worker. RPC đang chạy có thể hoàn tất sau khi lượt bị hủy. Khi quota gần cạn, nhánh giữ được lượt gọi cuối cùng có thể khác theo thứ tự worker. Giới hạn theo phiên và theo ngày vẫn có hiệu lực.

## Tệp thay đổi

| Tệp | Thay đổi |
|---|---|
| `src/agents/voice_booking_graph.py` | Chọn nhánh song song, kiểm kết quả theo role và đối chiếu phiên trước khi tiếp tục. |
| `src/services/voice_booking/{host,deepseek}.py` | Nối callback song song cho VietMap và tách session DeepSeek theo worker. |
| `src/services/voice_booking/{audit,support}.py` | Bảo vệ bộ đếm audit và thao tác giữ quota khi nhiều worker cùng chạy. |
| `src/observability/{runtime,outcomes}.py` | Cho phép xuất span phân giải địa chỉ và sự kiện kết quả một phần. |
| `tests/test_api/{test_voice_booking_graph,test_gsm_vietmap_cache}.py` | Kiểm concurrency, role, làm rõ, lỗi provider, revision/epoch và cache. |
| `tests/test_api/test_gsm_voice_understanding.py`, `tests/test_llm_request_limit.py` | Kiểm session từng worker và giới hạn request dùng chung. |

## Kết quả kiểm thử

- **350 test và 385 subtest đạt.** Một test Groq live opt-in được bỏ qua. Ruff và `git diff --check` đạt.
- Kiểm thử đồng bộ hai worker bằng barrier, cho dropoff hoàn tất trước, sau đó kiểm kết quả đúng role. Ca làm rõ giữ điểm đã xác minh. Ca timeout giữ bản nháp. Ca đổi revision hoặc audio epoch loại kết quả đang chờ.
- Fixture chạy chuỗi Judge và VietMap với provider giả lập cho cả hai chế độ cache. Hai lượt giống nhau gọi tám lần khi cache tắt và bốn lần khi bật. Hai chế độ lưu ứng viên có cùng nhãn, tọa độ và role.
- Review độc lập phát hiện các mô tả tương đối còn lọt vào điều kiện song song. Bản cuối bổ sung điều kiện giữ tuần tự và test cho các cụm đó.
