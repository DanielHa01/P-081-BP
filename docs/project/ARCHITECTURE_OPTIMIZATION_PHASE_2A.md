# GSM-08 · Phase 2A — VietMap Cache

Baseline `89ce1f2` trên `Ama2352/flow-debug`. Phase này chỉ chạm vào cache cho Autocomplete và Place v4. Chưa deploy.

## Kiến trúc

Trước đây adapter gọi VietMap mỗi khi cần Autocomplete hoặc Place. Sau thay đổi, adapter thử đọc Redis trước khi gọi VietMap. Khi cache miss, adapter gọi provider và chỉ lưu kết quả hợp lệ. Cache lỗi thì adapter gọi VietMap theo luồng hiện tại.

```mermaid
flowchart LR
    A[Autocomplete] --> B{Redis}
    B -->|Hit| D[Danh sách ứng viên và Address Judge]
    B -->|Miss hoặc lỗi| C[VietMap Autocomplete v4]
    C --> D
    D --> E{Redis Place}
    E -->|Hit| G[Xác minh địa chỉ hiện có]
    E -->|Miss hoặc lỗi| F[VietMap Place v4]
    F --> G
    G --> H[LangGraph]
```

Backend giữ nguyên dữ liệu và thứ tự ứng viên từ provider khi lấy từ cache. Trong luồng thoại, Judge vẫn đánh giá từng lượt theo context hiện tại. Place vẫn qua các bước đối chiếu số nhà, khu vực và tọa độ. Luồng nhập địa chỉ trên web dùng cùng adapter và vẫn xếp hạng ứng viên theo logic hiện tại. Reverse và Route đi thẳng tới provider.

## Điều kiện bật cache

Tài liệu tích hợp iOS của VietMap khuyến nghị cache gợi ý Autocomplete trong 30–60 giây. Tài liệu Place v4 mô tả cách dùng `ref_id` nhưng chưa nêu TTL cache hoặc quyền lưu và tái sử dụng phản hồi Place theo gói GSM-08. Hướng dẫn backend chung của VietMap có đề cập caching. Cấu hình mặc định tắt cho cả hai API trong khi chờ xác nhận quyền lưu, tái sử dụng và thời hạn cho từng API. [Hướng dẫn iOS của VietMap](https://maps.vietmap.vn/docs/sdk-mobile/vietmap-google-sdk/ios/) · [Place v4](https://maps.vietmap.vn/docs/map-api/place-v4/) · [Hướng dẫn Maps API](https://maps.vietmap.vn/docs/vi/map-api/overview/)

TTL giới hạn thời gian đọc lại qua Redis. Cấu hình Redis pilot hiện có dùng AOF nên cần đối chiếu cả thời gian dữ liệu còn tồn tại trong file và bản sao lưu trước khi bật ghi phản hồi địa chỉ. [Cấu hình Compose](../../compose.pilot.yml) · [Runbook VietMap](vietmap/RUNBOOK.md)

## Khóa và cấu hình

- Khóa Redis có dạng `gsm08:vietmap:v1:<endpoint>:<HMAC-SHA256>`. HMAC dùng khóa API VietMap, phân tách cache theo tài khoản hoặc khi xoay khóa, đồng thời giữ query, tọa độ và `refid` bên ngoài chuỗi khóa Redis.
- Dữ liệu băm gồm URL và phiên bản API, vùng dịch vụ, bounds, cấu hình mã quốc gia và tập tham số thực sự gửi. Autocomplete giữ nguyên text, `focus`, `display_type` và các bộ lọc khác nếu có. Place giữ nguyên `refid` và toàn bộ tham số. Tên tham số được sắp xếp, còn thứ tự giá trị của tham số lặp được giữ nguyên.
- `VIETMAP_AUTOCOMPLETE_CACHE_TTL_S` và `VIETMAP_PLACE_CACHE_TTL_S` mặc định `0`. Mỗi biến nhận số nguyên từ 0 đến 3.600 giây. Giá trị dương là giới hạn cấu hình của ứng dụng. Thời hạn thực tế còn chịu giới hạn cache trong header phản hồi. Cache dùng `REDIS_URL` hiện có và bỏ qua Redis nếu biến này trống.
- Kết nối cache dùng pool riêng tối đa bốn kết nối, với timeout kết nối và timeout socket 50 ms, không retry. Đây là timeout từng thao tác socket. Tổng thời gian có thể gồm DNS, handshake và nhiều thao tác. Redis đọc lỗi thì gọi thẳng VietMap và bỏ ghi lại trong lần đó. Redis ghi lỗi thì trả kết quả VietMap vừa nhận. Entry có TTL và payload tối đa 128 KiB. Cache miss đồng thời có thể gọi provider riêng.
- Chỉ lưu phản hồi HTTP 200 qua kiểm tra cấu trúc, có danh sách Autocomplete khác rỗng hoặc Place có tọa độ hợp lệ. Provider error, timeout và các header cấm cache đều bỏ qua ghi.

## Observability

Span `vietmap.autocomplete.cache.lookup` và `vietmap.place.cache.lookup` đo thời gian đọc và kiểm tra payload. Các span `vietmap.autocomplete` và `vietmap.place` đo đường gọi provider. Sự kiện cache tách hit, miss, payload cache không hợp lệ và lỗi Redis. Mỗi hit ghi `api_calls_avoided=1`. Telemetry dùng tên endpoint, trạng thái và số đo, giữ địa chỉ, tham số và khóa ngoài log/trace.

## Tệp thay đổi

| Tệp | Thay đổi |
|---|---|
| `src/gsm/vietmap.py`, `src/gsm/vietmap_cache.py` | Tích hợp cache tại biên adapter và kiểm tra payload trước khi lưu hoặc dùng lại. |
| `src/config.py`, `.env.example` | Khai báo TTL riêng, mặc định tắt. |
| `src/observability/outcomes.py`, `src/observability/runtime.py` | Xuất cache events và lookup spans qua telemetry hiện có. |
| `tests/test_api/test_gsm_vietmap_cache.py` | Kiểm cache-aside, phân tách khóa, TTL, lỗi Redis/provider và kết quả địa chỉ. |
| `tests/test_api/test_observability_providers.py` | Kiểm số lời gọi tránh được và giới hạn trường telemetry. |

## Kiểm chứng và giới hạn

- **357 test và 367 subtest đạt.** Nhóm cache, VietMap, Address Judge, full transcript và observability đạt 160 test. Nhóm booking graph đạt 197 test và 367 subtest. Ruff và `git diff --check` đều đạt.
- Review độc lập xác nhận khóa cache phân biệt đúng request, fallback qua provider khi Redis lỗi, và các bước xác minh địa chỉ vẫn chạy. Đã bổ sung ca kiểm thử và bỏ ghi Redis khi header có chỉ thị freshness lặp.

Trong test lặp cùng request cho từng endpoint, lượt đầu gọi Autocomplete và Place một lần mỗi API. Lượt lặp lại phục vụ cả hai từ cache, tránh đúng hai lời gọi provider giả lập. Số này đo số lời gọi được tránh trong test, chưa có số liệu cache hit rate hoặc chi phí production.

Các ca TTL và fallback dùng Redis giả lập. Chưa xác minh với Redis production. Chưa chạy benchmark cold/warm với VietMap thật trong khi quyền lưu dữ liệu còn chờ xác minh. Do đó chưa có số liệu latency cold/warm hoặc E2E. Token và dữ liệu địa điểm có thể thay đổi trong thời gian TTL. Redis dùng chung có thể tăng I/O và dung lượng lưu trữ khi bật cache.
