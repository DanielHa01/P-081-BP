# VietMap cho bản đồ web GSM-08

## Cấu hình local

- Tạo root `.env` từ mẫu, điền cấu hình PostgreSQL/JWT và `VIETMAP_API_KEY` phía server. Đặt `GSM_MAP_PROVIDER=VIETMAP` và vùng dịch vụ đã chốt. Key server cần quyền Autocomplete, Place, Reverse và Route v4. `/ready` báo `map_provider=VIETMAP` và `maps_configured=true` khi đã nạp key và DB đạt readiness.
- Khởi động PostgreSQL, chạy `python -m src.gsm.db migrate` và `python -m src.gsm.db seed`, rồi mở `uvicorn src.main:app --port 8000 --no-access-log`. Compose `docker compose -f compose.pilot.yml up --build` chọn VietMap và tự chạy migration.
- Tạo `frontend/.env.local` từ mẫu, đặt `VITE_API_BASE_URL` và `VITE_VIETMAP_TILEMAP_KEY`. Dùng key tile/style riêng, public và giới hạn theo origin đã đăng ký. SDK VietMap GL JS render dữ liệu VietMap Street `tm` và Dark `dm`. Khởi động lại Vite sau khi đổi biến.
- `GSM_MANUAL_INPUT_POLICY=NONVOICE_PILOT` dành cho smoke nhập tay. Profile thoại tích hợp giữ Google Cloud STT/TTS, cấu hình host và chính sách `VOICE_FIRST` theo [runbook voice](../../google-llm-v1/agent-flow.md).
- Khi nâng từ cấu hình thử nghiệm cũ, đổi `MAPBOX_VALHALLA` hoặc `VIETMAP_VALHALLA` thành `VIETMAP` trong file môi trường dành cho lần chạy. Cấu hình local dùng file riêng với cấu hình phát hành HTTPS. `GSM_RELEASE_VOICE_MODE` chỉ áp dụng cho cấu hình phát hành. `MAPBOX` và `VALHALLA` vẫn hợp lệ trong dữ liệu tuyến đã lưu của chuyến cũ.

## Phạm vi bản đồ và cấu hình cũ

Mặc định VietMap tra cứu địa chỉ, reverse GPS và tính tuyến trên phần đất Việt Nam có trong dữ liệu biên giới. Khung `GSM_SERVICE_BOUNDS` giới hạn thêm theo thứ tự tây, nam, đông, bắc. Bước kiểm tọa độ dùng đa giác để loại điểm ở nước láng giềng dù vẫn nằm trong khung. Bản đồ nền mở ở mức toàn quốc khi chưa có ghim.

Để chuyển một máy đang giữ cấu hình pilot cũ, thay **cả hai dòng** trong root `.env` bằng các giá trị sau. Kiểm tra biến môi trường của tiến trình và Compose vì chúng có thể ghi đè file. Khởi động lại API hoặc tạo lại container API. Giữ nguyên cấu hình cũ nếu chủ đích vẫn chạy pilot hẹp.

```dotenv
GSM_SERVICE_REGION=VIETNAM
GSM_SERVICE_BOUNDS=[102,8,118,24]
```

`HANOI` dùng khung pilot Hà Nội khi không đặt bounds. Các khung thu hẹp đã cấu hình vẫn có hiệu lực. Chế độ `VIETNAM` dùng chính sách giá `PROJECT_DEMO` và đội xe mô phỏng thuộc catalog `HANOI`. Có kết quả tìm địa chỉ hoặc giá tham khảo ở tỉnh khác không bảo đảm có xe. Xe có vị trí phải đủ tầm tới điểm đón, đi hết tuyến và còn dự phòng. Xe mẫu Hà Nội thiếu tọa độ chỉ dùng khoảng cách đón giả định trong khung pilot.

Đường biên lấy từ `vnm_admin0.geojson`, bộ Viet Nam COD-AB v02 của Tổng cục Thống kê Việt Nam (GSO), do OCHA ROAP công bố trên HDX, kỳ 25/09/2025, giấy phép CC BY 3.0 IGO. File nguồn cấp quốc gia có 713.436 đỉnh, 27.020.501 byte (SHA-256 `494705d9255ba292273b3b529637c2fb779a7d82a0a7a90b3c4be2ffb93dd183`). `src/gsm/vietnam_boundary.json` chỉ giữ geometry. Khi chuẩn bị file, dùng Shapely để rút gọn có giữ topology với dung sai 0,0003° (khoảng 33 m theo vĩ độ), rồi đặt lưới tọa độ 0,00001°. GeoJSON kết quả hợp lệ, gồm 2.666 đa giác, 64.288 đỉnh và 1.340.967 byte. Backend đọc file một lần và dùng thư viện chuẩn Python khi phục vụ.

Đây là đường biên hành chính có đảo và vùng biển theo nguồn. Độ chính xác sát biên và bờ biển phụ thuộc nguồn và dung sai rút gọn. Ứng dụng còn kiểm khung cấu hình và quốc gia khi VietMap cung cấp trường đó. Khả năng tìm được đường đi phụ thuộc Route v4. [Dữ liệu HDX](https://data.humdata.org/dataset/cod-ab-vnm) · [Gói GeoJSON dùng để trích](https://data.humdata.org/dataset/3cb544a9-9d04-4f54-94e2-93230efd8ceb/resource/048a6012-a8c2-4fa9-be87-cb6c01e9afbf/download/vnm_admin_boundaries.geojson.zip) · [Giấy phép](https://creativecommons.org/licenses/by/3.0/igo/).

## Đối chứng VietMap ngày 29/11/2026

Profile `VIETNAM` được kiểm qua Autocomplete và Place thật bằng địa danh công cộng. Cột quận lấy từ `data_old` của Autocomplete. Place trả phường và thành phố theo địa chỉ mới.

| Điểm | Phường và thành phố | Quận trong dữ liệu cũ | Tọa độ Place (vĩ, kinh) |
| --- | --- | --- | --- |
| Chợ Bến Thành | Bến Thành, TP Hồ Chí Minh | Quận 1 | 10.77252, 106.69802 |
| Dinh Độc Lập | Bến Thành, TP Hồ Chí Minh | Quận 1 | 10.77699, 106.69530 |
| Ga Hà Nội | Văn Miếu-Quốc Tử Giám, Hà Nội | Đống Đa | 21.02506, 105.84118 (ghim nhà ga) |

Reverse tại ghim chợ trả phường Bến Thành, TP Hồ Chí Minh. Route v4 trả tuyến ô tô dài 1.436 m giữa hai ghim TP Hồ Chí Minh. Truy vấn “Tháp Eiffel ở Paris” và “Tháp Eiffel Paris” trả 0 ứng viên qua adapter dù VietMap có địa danh trùng tên trong nước. Điểm tại Phnom Penh (11.56, 104.93) bị loại trước khi gửi yêu cầu reverse. Phép thử dừng ở tra cứu và tính tuyến.

Kiểm bổ sung địa chỉ có ngõ, địa giới cũ, đảo và hai phía biên giới:

- VietMap trả đúng “2 Phố Huế, phường Cửa Nam, Hà Nội” cho truy vấn có dấu phẩy sau số nhà. Khi khách thêm “ngõ 3”, các kết quả chỉ có số 2 mặt phố bị loại. “Chợ Bến Thành tại quận 1” trả địa chỉ có Quận 1 trong cả Autocomplete và Place qua `display_type=6`.
- Tìm và chốt được Sân bay Côn Đảo (8.73116, 106.62873), Cảng Phú Quý (10.50447, 108.95173) và Đảo Tuần Châu (20.93097, 106.98999). Reverse trả nhãn đặc khu Côn Đảo, đặc khu Phú Quý và phường Tuần Châu ở các ghim kiểm tra.
- Hekou (22.515, 103.965) và Dongxing (21.548, 107.970) bị loại. Điểm (22.510, 103.955) ở Duyên Hải, phía Lào Cai, được giữ theo đa giác; cả VietMap reverse và OpenStreetMap trả địa chỉ Việt Nam cho tọa độ này. [Đối chiếu Duyên Hải](https://www.openstreetmap.org/?mlat=22.510&mlon=103.955#map=17/22.510/103.955) · [Đối chiếu Hekou](https://www.openstreetmap.org/?mlat=22.515&mlon=103.965#map=17/22.515/103.965).

## Kiểm bản đồ sau khi đặt

1. Dùng hai địa danh công cộng và đặt một chuyến đủ điều kiện. Tại popup tìm thấy xe, mở thông tin chuyến. Kiểm biểu tượng xe đúng loại, ghim điểm đón và hai chặng riêng trên C6.
2. Tuyến hành khách đi từ đón đến đích. Nét đứt **Đường xe đến đón** đi từ tọa độ danh mục của xe đã phân tới điểm đón. Ô tô và xe máy dùng profile VietMap tương ứng. Khi trùng điểm, ghim ghi **Xe tại điểm đón**. Khi thiếu đường, khách vẫn thấy ghim hợp lệ và có thể thử lại.
3. Từ chi tiết chuyến mở **Xem vị trí tài xế**, tải lại trang và đối chiếu mã chuyến. Sau khi hủy, mở lại liên kết của chuyến đó để kiểm trạng thái đã hủy. Chạy trên cả 8080 và 5173 với cùng API. [Các ca đã kiểm](../FE_HANDOFF.md) · [Hợp đồng](../../contracts/apicontract.md)

## Kiểm và diễn giải kết quả

1. Chạy [harness Chromium](../../../scripts/gsm_integration/README.md) với `pilot-fixture` để kiểm dữ liệu và lỗi đã biết. Dùng `pilot-provider` với hai địa danh công cộng trong vùng để thử desktop thật. Kiểm nhãn đã resolve, hai ghim, attribution và hai theme. Kiểm VietMap `vietmap/car` và `vietmap/motorcycle`, đổi xe trên cùng quote và bấm “Chỉ xem giá”.
2. Gõ số nhà và tên đường, sau đó thử trường hợp trùng đường ở hai địa bàn. Gợi ý Autocomplete chưa phải ứng viên có tọa độ. Chỉ khi chọn mới gọi một Place. Tìm trực tiếp hoặc nói với trợ lý gọi tối đa ba Place. Khi tìm điểm đến, `focus` ưu tiên điểm đón đã lưu, kể cả điểm đón của người đi trong chuyến đặt hộ. Khi chưa chốt điểm đón, chỉ chuyến SELF được dùng ứng viên GPS hợp lệ còn hạn. `focus` ưu tiên kết quả gần và vẫn giữ địa danh được chỉ rõ ở tỉnh khác. Nếu có dưới ba ứng viên phù hợp, backend thử mở rộng bằng một lượt Autocomplete không `focus`.
3. Route v4 nhận từng tham số `point=lat,lng` và profile `car` hoặc `motorcycle`. Backend đổi polyline5 sang GeoJSON `[lng,lat]`, giữ đơn vị mét và đổi mili giây sang giây. Có tuyến chưa đủ để cấp quote. Backend còn kiểm xe và tầm chạy từng nhóm.
4. `PROVIDER_NOT_CONFIGURED` báo thiếu cấu hình. `PROVIDER_REQUEST_DENIED` báo 401/403. `PROVIDER_ACCESS_LIMITED` báo 423 khi chưa rõ quyền hay quota. `PROVIDER_QUOTA_EXCEEDED` báo 429 hoặc body `OVER_DAILY_LIMIT`. Body `ZERO_RESULTS` thành `NO_ROUTE`. Khi một profile lỗi, nhóm còn lại vẫn có thể trả quote nếu đủ điều kiện. Khi thiếu key tile/style, giao diện cho nhập địa chỉ hoặc gặp nhân viên.
5. QA kiểm riêng nhãn Hoàng Sa và Trường Sa trên Street/Dark ở zoom vùng rồi phóng tới zoom nơi provider hiện nhãn. Ghi style, zoom, viewport và ảnh khi đã che dữ liệu nhạy cảm. Báo thiếu nhãn theo kết quả render và dữ liệu nguồn.

VietMap trả `ref_id` opaque và dùng lại qua Place v4. Tài liệu công khai không nêu TTL cố định cho ref. Ứng dụng dùng token ký hạn 5 phút và giữ dữ liệu đã resolve theo chính sách retention hiện có. Chủ dự án đối chiếu quyền lưu địa chỉ/tọa độ lịch sử với điều khoản gói đang dùng. Evidence gồm status, loại lỗi ổn định, nhãn địa danh công cộng và ảnh UI. Giữ key, URL có query, JWT, ref thô, số điện thoại và địa chỉ riêng ngoài log, trace và ảnh.

[Autocomplete v4](https://maps.vietmap.vn/docs/map-api/autocomplete-version/autocomplete-v4/) · [Place v4](https://maps.vietmap.vn/docs/map-api/place-v4/) · [Reverse v4](https://maps.vietmap.vn/docs/map-api/reverse-version/reverse-v4/) · [Route v4](https://maps.vietmap.vn/docs/map-api/route-version/route-v4/) · [Tilemap](https://maps.vietmap.vn/docs/map-api/tilemap/).
