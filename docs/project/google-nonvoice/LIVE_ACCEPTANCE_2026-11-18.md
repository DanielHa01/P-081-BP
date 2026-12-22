# Nghiệm thu Google live L1–L4 — 18/11/2026

## Kiểm tra lại lúc 17:16 ngày 18/11/2026 (UTC+7)

Trên `Quoosc` tại `19b7c31`, gửi trực tiếp một request HTTPS tới endpoint reverse Geocoding v3 đang dùng trong BE, với server key từ `.env` và tọa độ công cộng Hà Nội của lượt 17:11. Google trả HTTP `200`, body `REQUEST_DENIED`, mảng `results` rỗng. Thông báo yêu cầu bật Billing và không chỉ ra project ID/number. Lượt này chỉ kiểm provider, không dùng fixture hoặc GPS thiết bị.

Theo Quốc, ảnh Billing cho thấy `GSM08-Maps` liên kết `My Billing Account`; người khác cấu hình key. Trong phiên Cloud Console của Quốc, **Billing → Your projects** chỉ hiển thị hai project khác. Người cấu hình key cần xác nhận project sở hữu server key và trạng thái tài khoản Billing của project đó. **L1 FAIL** ở reverse. Places, Routes DRIVE/TWO_WHEELER, Maps JS và hai booking UI chưa chạy lại trong lượt này. Kết quả lần gần nhất cho từng API nằm ở bảng 16:08–16:11 bên dưới.

## Kiểm lại reverse geocoding sau khi liên kết Billing lúc 17:11, 18/11/2026 (UTC+7)

**L1 FAIL (reverse Geocoding) ? L2?L3 BLOCKED trong l??t n?y.** Tr?n Quoosc, HEAD `19b7c31`, probe d?ng server key t? `.env` v? t?a ?? c?ng c?ng H? N?i `21.02452, 105.85614`. Endpoint reverse Geocoding hi?n d?ng trong app tr? HTTP `200`, body `REQUEST_DENIED`, kh?ng c? ??a ch?. Google b?o ?You must enable Billing on the Google Cloud Project at [URL] Learn more at [URL]?. Ph?n h?i kh?ng cung c?p project ID/number ho?c `ErrorInfo.reason`.

Probe ch?n ?o?n c?ng t?a ??/key qua Geocoding v4 tr? HTTP `403 PERMISSION_DENIED`, ?The caller does not have permission?, kh?ng c? `ErrorInfo.reason` hay th?ng tin project. Google Cloud Console kh?ng m? ???c do browser access host kh?ng kh? d?ng v? m?i tr??ng kh?ng c? gcloud/ADC ?? ??c Billing, n?n ch?a x?c nh?n ???c project s? h?u key ho?c tr?ng th?i ho?t ??ng c?a t?i kho?n li?n k?t v?i `GSM08-Maps`.

?i?u ki?n reverse tr? ??a ch? ch?a ??t. Places, Routes hai ch? ??, Maps JS v? hai booking UI ch?a ch?y l?i trong l??t n?y. Gi? `GOOGLE_LIVE_CONFIG_PENDING`.

## Sau cập nhật quyền lần mới — 16:08–16:11, 18/11/2026 (UTC+7)

**L1 FAIL · L2 BLOCKED · L3 BLOCKED một phần · L4 PASS.** Chạy trên `Quoosc`, HEAD `19b7c31` và working tree hiện hành. PostgreSQL 18 development riêng tại `55483` có đủ ba migration. FastAPI tại `127.0.0.1:8000` trả `/ready` HTTP `200`, worker chạy cùng DB. Vite live tại `http://localhost:5173`. Hai key local và key request SDK đều **MATCH**. Terminal chạy FastAPI có `GSM_MANUAL_INPUT_POLICY=NONVOICE_PILOT`. Đăng nhập CUSTOMER và tạo call LIVE thành công. Backend trả `manual_input_allowed=true` và UI mở được nhập tay.

| API | Kết quả mới | Thông báo Google đã che |
|---|---|---|
| Reverse Geocoding, tọa độ công cộng Hà Nội | HTTP `200`, body `REQUEST_DENIED`, không có `ErrorInfo.reason` | “You must enable Billing on the Google Cloud Project at [URL] Learn more at [URL]” |
| Places Text Search (New), hai địa danh công cộng | HTTP `403 PERMISSION_DENIED`, không có `ErrorInfo.reason` | “The caller does not have permission” |
| Routes `DRIVE` | HTTP `403 PERMISSION_DENIED`, `ErrorInfo.reason=ACCESS_DENIED` | “Permission denied on the service.” |
| Routes `TWO_WHEELER` | HTTP `403 PERMISSION_DENIED`, `ErrorInfo.reason=ACCESS_DENIED` | “Permission denied on the service.” |
| Maps JS, `http://localhost:5173` | SDK HTTP `200`, gọi `gm_authFailure`. Chrome Console không phát mã chi tiết trong lượt thử mặc định hoặc lượt có handler theo dõi. | “This page didn't load Google Maps correctly. See the JavaScript console for technical details.” |

Thông báo reverse đã đổi từ lỗi referer ở lượt trước sang yêu cầu Billing. Cả hai phiên đặt từ UI dừng ở tìm địa chỉ. Chưa có quote hay booking ô tô/xe máy để đối chiếu mã chuyến với PostgreSQL. Đặt hộ, handoff cơ bản và nhập tay khi GPS không có vị trí hoặc ngoài vùng vẫn chạy được. Giá cấu hình `PROJECT_DEMO`, worker `SIMULATED`. `GOOGLE_LIVE_CONFIG_PENDING`.

## Kiểm tra riêng L1 và nguồn key — 18/11/2026

**L1 FAIL.** FastAPI và Vite khởi động mới trên `Quoosc`, HEAD `19b7c313716f75f7b32a215594d2276fd828a3f1` cùng working tree hiện hành. FastAPI tại `http://127.0.0.1:8000`, Vite tại cổng `5173`, PostgreSQL 18 development riêng tại cổng `55483` với ba migration và worker chung DB. `/ready` trả `200`.

- FastAPI so key của settings đang chạy với `.env` ngay trong process API: **MATCH**.
- Vite so cấu hình bundle trình duyệt và key trong request tải Maps JS với `frontend/.env.local`: **MATCH** trên cả `127.0.0.1:5173` và `localhost:5173`.
- Hai tên biến key đều vắng trong Windows scope Process, User và Machine. Không quan sát thấy biến cũ ghi đè file local.

| API/probe | HTTP và status Google | ErrorInfo.reason | Thông báo Google đã che |
|---|---|---|---|
| Reverse Geocoding | `200 REQUEST_DENIED` | Không có | “API keys with referer restrictions cannot be used with this API.” |
| Places Text Search (New), hai địa danh công cộng Hà Nội | `403 PERMISSION_DENIED` | `ACCESS_DENIED` | “Permission denied on the service.” |
| Routes `DRIVE` | `403 PERMISSION_DENIED` sau khi phân giải DNS và thử lại | `ACCESS_DENIED` | “Permission denied on the service.” |
| Routes `TWO_WHEELER` | `403 PERMISSION_DENIED` sau khi phân giải DNS và thử lại | `ACCESS_DENIED` | “Permission denied on the service.” |
| Maps JS, cả hai origin Vite | SDK `200`, callback chạy, gọi `gm_authFailure`, có lớp báo lỗi | Không có reason từ Console | “This page didn't load Google Maps correctly. See the JavaScript console for technical details.” |

Chrome 157.0.8103.79 được theo dõi qua Console và DevTools Protocol trên cả hai origin. Cả lượt có handler chẩn đoán và lượt chạy lại với Console mặc định đều không phát mã `*MapError` hoặc thông báo lỗi Google Maps trong Console. `gm_authFailure` là callback quan sát được, không phải mã Console. Marker, tuyến và attribution vẫn chưa kiểm chứng. L2/L3 dừng tại điều kiện L1 nên lượt này không tạo booking. `GOOGLE_LIVE_CONFIG_PENDING`.

## Lượt chạy lại sau cập nhật quyền Google Cloud

**L1 FAIL · L2 BLOCKED · L3 BLOCKED · L4 PASS.** Cả hai key được nạp trực tiếp từ cấu hình local. Lượt chạy dùng Google thật, giá cấu hình `PROJECT_DEMO` và worker `SIMULATED`. `GOOGLE_LIVE_CONFIG_PENDING` vẫn áp dụng.

| Mục | Kết quả chạy lại |
|---|---|
| L1 | **FAIL.** Đăng nhập CUSTOMER, tạo phiên LIVE và mở nhập tay theo `NONVOICE_PILOT`. Đã thử tìm Nhà hát Lớn Hà Nội và Văn Miếu – Quốc Tử Giám qua UI. Lần đầu Places gặp lỗi kết nối do DNS. Sau khi Windows phân giải được host, Google trả `403` cho cả hai truy vấn. Reverse Geocoding, Routes và Maps JS có kết quả riêng bên dưới. |
| L2 | **BLOCKED.** Hai phiên khách được tạo nhưng cả hai dừng ở tìm địa chỉ. Chưa có quote để đối chiếu hoặc đổi xe. Chưa có booking, mã chuyến, ảnh hai loại xe hoặc đối chiếu UI/DB. Worker đã khởi động trên cùng DB và chưa có booking của lượt này để xử lý. |
| L3 | **BLOCKED một phần.** Đặt hộ qua UI trả `200`, checkbox được chọn và GPS ẩn. Handoff được tạo ở `WAITING`, operator nhận `404` khi đọc call trước claim, sau claim đọc được call và trả về AI thành công. Chưa kiểm ngữ cảnh tuyến/quote, receipt khi đổi xe, replay và lịch sử/đặt lại vì chưa có quote. |
| L4 | **PASS.** Kết quả, phiên bản mã nguồn và môi trường được ghi bên dưới. Chỉ lưu trạng thái HTTP, mã lỗi và kết quả kiểm tra. |

| API / phạm vi | Kết quả đã che thông tin nhạy cảm |
|---|---|
| Places API (New), Text Search | Ban đầu Windows `getaddrinfo` lỗi `11001`, FastAPI trả `503 PROVIDER_UNAVAILABLE`. Khi DNS hoạt động lại, Google trả `403 PERMISSION_DENIED`, ErrorInfo `ACCESS_DENIED`. FastAPI trả `503 PROVIDER_REQUEST_DENIED`. |
| Geocoding API, reverse | Browser override trong Hà Nội đi qua `POST location-candidates`. Google HTTP `200` với body `REQUEST_DENIED`, thông báo liên quan referrer. FastAPI trả `503 PROVIDER_REQUEST_DENIED`. |
| Routes API, `computeRoutes` | Probe trực tiếp bằng adapter thật và hai điểm công cộng. `DRIVE` và `TWO_WHEELER` đều trả Google HTTP `403 PERMISSION_DENIED`, ErrorInfo `ACCESS_DENIED`, adapter trả `503 PROVIDER_REQUEST_DENIED`. |
| Maps JavaScript API, `http://127.0.0.1:5173` và `http://localhost:5173` | SDK HTTP `200` và callback chạy trên cả hai origin. Khi khởi tạo map độc lập, cả hai gọi `gm_authFailure` và hiển thị lớp lỗi. Marker và attribution không hiện. Lượt này Chromium không ghi mã Maps cụ thể hơn. Chưa thể kiểm tuyến trên màn báo giá. |

GPS thiết bị: Chromium được cấp quyền, không override và không phát request vị trí trong thời gian thử. Chưa xác định thiết bị ở trong hay ngoài vùng. GPS override trong Hà Nội tới reverse Geocoding thật và bị từ chối như trên. Override ngoài vùng trả `422 LOCATION_INVALID`. Cả ba ca đều mở được nhập tay.

- Windows, 18/11/2026, Asia/Bangkok, nhánh `Quoosc`, HEAD `19b7c313716f75f7b32a215594d2276fd828a3f1` với working tree hiện hành. Chromium dùng FE live tại `http://127.0.0.1:5173` và FastAPI tại `http://127.0.0.1:8000/api/v1`. Cả hai key nạp từ `.env` và `frontend/.env.local`.
- Cổng PostgreSQL cấu hình mặc định `5432` chưa chạy. Dùng PostgreSQL 18 development riêng tại cổng `55483`, migrate đủ 3 phiên bản, seed CUSTOMER/OPERATOR và chạy worker cùng DB. `/ready` trả `200`. Runtime `GOOGLE`, `HANOI`, `NONVOICE_PILOT`, `GSM_ENABLE_MOCK=false`. Tiến trình thử đã dừng sau khi kiểm tra.
- SHA-256 `src/gsm/google_maps.py` `e9d2ab8faa78699fa0014b3d0d3cce63af681ff765c3bf68631d19a6280a6602`, `frontend/src/modules/booking/ui/GoogleRouteMap.tsx` `bd798c199c5bbedccb5d839168703562cf509cf04736ca1cb64dba41693be03a`, `frontend/src/pages/customer/CallPage.tsx` `1ffa3caba11ec7b11315af6e0f226e7521083af1ffed05bd509288a963717ea7`.

Đối chiếu tiếp trong project Google Cloud của từng key: quyền Places API (New), Geocoding và Routes của server key, application restriction cho web service và IP egress của FastAPI. Với browser key, kiểm tra Maps JavaScript API và website restrictions cho origin Vite thực dùng. Google chỉ trả `ACCESS_DENIED` cho Places/Routes, nên lần này chưa tách được API restriction, billing hoặc trạng thái API. [Hạn chế API key của Google](https://developers.google.com/maps/api-security-best-practices)

## Lượt đầu — trước cập nhật quyền

**GOOGLE_LIVE_CONFIG_PENDING.** Các request đã tới Google thật. Google từ chối quyền truy cập trước bước báo giá. `NONVOICE_GOOGLE_LIVE_VERIFIED` chưa đạt.

| Mục | Kết quả | Evidence |
|---|---|---|
| L1 | **FAIL** | Đăng nhập CUSTOMER và tạo phiên `LIVE` thành công. Tìm địa danh công cộng đầu tiên qua UI nhận `503 PROVIDER_REQUEST_DENIED`. Probe độc lập xác nhận lỗi tại Places, reverse Geocoding và cả hai travel mode của Routes. Maps JS tải SDK và geometry nhưng bị từ chối ở hai origin local. Chưa xác nhận được hai địa điểm, marker, polyline hoặc attribution trên màn báo giá. |
| L2 | **BLOCKED** | Hai lượt riêng đều qua login và tạo call. Không có báo giá hợp lệ để so tuyến, khoảng cách, thời gian, giá, hoặc kiểm số request khi đổi loại xe. Không tạo booking. Worker đã khởi động trên cùng DB, chưa có booking để kiểm `PENDING_DISPATCH → CONFIRMED` hay mã chuyến UI/DB. |
| L3 | **BLOCKED** | UI chọn đặt hộ gửi `POST booking-context` → `200`, snapshot `OTHER`, GPS biến mất. UI chuyển hỗ trợ → `201 WAITING`, operator chưa claim nhận `404` khi đọc call, claim → `200`, call được cấp quyền đọc và giữ `OTHER`, trả về AI → `200`. Ngữ cảnh tuyến và quote khi claim, đổi loại sau xác nhận, receipt/consent, replay cùng key, lịch sử booking và đặt lại với báo giá mới đều chờ một quote hợp lệ. |
| L4 | **PASS** | Ghi nhận môi trường, mã nguồn, kết quả đã che thông tin nhạy cảm và cấu hình cần chỉnh bên dưới. Giá theo policy seed `PROJECT_DEMO`, dispatch do worker `SIMULATED`. |

## Chẩn đoán Google

| API | Kết quả quan sát | Cấu hình cần kiểm tra |
|---|---|---|
| Places API (New), Text Search | Google `403 PERMISSION_DENIED`, ErrorInfo `ACCESS_DENIED`. API app `503 PROVIDER_REQUEST_DENIED` khi tìm điểm đón từ UI. | Trong project của server key, kiểm tra API đã bật, billing hoạt động và key cho phép Places API (New). Kiểm tra application restriction cho web service. |
| Geocoding API, reverse | Google HTTP `200` nhưng body `REQUEST_DENIED`, thông báo liên quan referrer. API app `503 PROVIDER_REQUEST_DENIED` khi gửi vị trí Hà Nội giả lập từ Chromium. | Dùng server key có API restriction cho Geocoding và application restriction theo IP egress của FastAPI. Google web service không dùng website referrer restriction. |
| Routes API, `computeRoutes` | `DRIVE` và `TWO_WHEELER` đều trả Google `403 PERMISSION_DENIED`, ErrorInfo `ACCESS_DENIED`, khi gọi riêng adapter với hai điểm công cộng. | Kiểm tra Routes API, billing và API restriction trên server key. `ACCESS_DENIED` chưa xác định riêng điều kiện nào trong project sai. |
| Maps JavaScript API | Từ `http://127.0.0.1:5173` và `http://localhost:5173`, tải SDK `200`, callback chạy, geometry có mặt. Khởi tạo map độc lập báo `RefererNotAllowedMapError` và hiện lớp báo lỗi. | Với browser key, bật Maps JavaScript API và cho phép origin sẽ dùng trong website restrictions. Ví dụ `http://127.0.0.1:5173/*` hoặc `http://localhost:5173/*`. |

[Hạn chế API key của Google](https://developers.google.com/maps/api-security-best-practices) · [Mã lỗi Maps JavaScript](https://developers.google.com/maps/documentation/javascript/error-messages)

GPS thiết bị trong vùng **chưa kiểm được**. Chromium không override và đã cấp quyền không trả vị trí trong lượt thử. Override tọa độ Hà Nội gửi được request reverse đến Google nhưng bị từ chối như trên. Override tọa độ ngoài vùng trả `422 LOCATION_INVALID`. Cả hai ca giả lập và ca không có vị trí đều mở được ô nhập tay. Chưa xác định vị trí vật lý của thiết bị.

## Môi trường và nguồn

- 18/11/2026, Asia/Bangkok, Windows, nhánh `Quoosc`, HEAD `19b7c313716f75f7b32a215594d2276fd828a3f1` cùng thay đổi local. Chromium Playwright chạy UI live tại `http://127.0.0.1:5173` và FastAPI tại `http://127.0.0.1:8000/api/v1`.
- PostgreSQL development tại cổng cấu hình `5432` không có listener. Dùng PostgreSQL 18 development riêng trên `127.0.0.1:55483`, chạy `src.gsm.db.migrate()`, `src.gsm.db.seed()` và `check_readiness()` thành công với ba migration. FastAPI `/ready` trả `200` và `maps_configured=true`. Worker chạy `python -m src.gsm.dispatch` trên cùng DB. Dừng các tiến trình thử nghiệm sau lượt chạy.
- Runtime `HANOI` với bounds từ runbook, provider `GOOGLE`, policy `NONVOICE_PILOT`, `GSM_ENABLE_MOCK=false`. Probe adapter và Chromium gửi lưu lượng thật, không dùng Google fixture hay chặn/sửa Google response. Dữ liệu probe là hai địa điểm công cộng.
- `GSM_GOOGLE_MAPS_SERVER_KEY`, `VITE_GOOGLE_MAPS_BROWSER_KEY`, `GSM_JWT_SECRET` và hai tài khoản seed đều đã nạp vào tiến trình cần dùng. Key Google nằm trong hai file mẫu ở working tree, chưa có trong Git index/HEAD của các file mẫu. Lượt chạy truyền riêng chúng qua process env. Cấu hình lưu tại `.env` cho FastAPI và `frontend/.env.local` cho Vite sẽ tự nạp ở lần chạy thường và giữ file mẫu trống.
- SHA-256 `src/config.py` `13f34c71784a0e1e632f34dc130aed9263b1bec10111d852a48cd8d6ad95ea39`, `src/gsm/google_maps.py` `e9d2ab8faa78699fa0014b3d0d3cce63af681ff765c3bf68631d19a6280a6602`, `frontend/src/modules/booking/ui/GoogleRouteMap.tsx` `bd798c199c5bbedccb5d839168703562cf509cf04736ca1cb64dba41693be03a`, `docs/contracts/reference/openapi.json` `a0f40788c7278aa5d668ff67cba2954177acbe270b50aee21bd0ed5cf7a33a4c`.

## Phạm vi lưu dữ liệu của bản Google lịch sử

Không lưu raw Google response hay encoded polyline trong PostgreSQL, idempotency receipt, tool trace hoặc consent hash. Geometry chỉ là projection hiển thị cho quote active. Mốc năm phút là vòng đời kỹ thuật của quote, **không phải bằng chứng được Google cho phép cache**. Không đánh dấu retention compliant từ TTL này.

Địa chỉ đã khách chọn, tọa độ và distance/duration được lưu làm snapshot nghiệp vụ để bảo vệ consent/booking/history; nhãn địa chỉ và route metrics có nguồn Google vẫn là nội dung cần rà quyền lưu theo agreement/billing region thực tế. **Trước pilot Google thật trên dữ liệu người dùng, cần xác minh quyền lưu address/metrics và quyền projection bộ nhớ theo điều khoản áp dụng; nếu không được phép, phải chuyển sang place ID + fetch/display tạm, hoặc có thỏa thuận phù hợp. Chưa có bằng chứng quyền lưu dài hạn các trường này trong lượt code.** Không nhận đã giải quyết retention hoặc provider live chỉ vì adapter đã viết. Không đưa địa chỉ thật/transcript/audio vào evidence công khai.

Google map phải có attribution. Nếu hiển thị route TWO_WHEELER, FE cần hiển thị cảnh báo route thử nghiệm từ warnings theo tài liệu Google; Google không cung cấp giá Green SM, xe hay pin.

Nguồn đã đọc cho implementation: [Text Search New](https://developers.google.com/maps/documentation/places/web-service/text-search), [reverse geocoding](https://developers.google.com/maps/documentation/geocoding/requests-reverse-geocoding), [computeRoutes](https://developers.google.com/maps/documentation/routes/compute_route_directions), [two-wheeler](https://developers.google.com/maps/documentation/routes/route_two_wheel), [Routes policies](https://developers.google.com/maps/documentation/routes/policies). Các nguồn này mô tả API/điều khoản, không cấp ngoại lệ retention cho dự án.
