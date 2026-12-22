# Danh mục đội xe GSM-08

## Bộ mô phỏng toàn quốc

Với `GSM_SERVICE_REGION=VIETNAM`, catalog nạp [fleet_vietnam.csv](fleet_vietnam.csv) gồm đúng 3.000 xe, sáu mẫu và bốn hạng tại 71 điểm tập kết Bắc, Trung, Nam và đảo. [Generator](build_national_fleet.py) dùng seed 20261203, chia số xe theo trọng số các điểm tiếp cận công cộng được liệt kê với tọa độ WGS84. Trọng số và trạng thái là giả định QA. Tất cả xe tại cùng điểm dùng chung vị trí tập kết. Sáu mẫu có ít nhất một xe sẵn sàng tại mỗi điểm trong file ban đầu. Có 2.238 xe sẵn sàng, 396 xe đang đi, 244 xe đang sạc và 122 xe ngoại tuyến. Kiểm lại bằng `python -m src.gsm.seed_data.fleet.build_national_fleet --check`.

Catalog toàn quốc dùng biểu giá chung `PROJECT_DEMO`. Xe cần đủ tầm chạy tới điểm đón, hết tuyến và còn dự phòng. Ước tính quãng đón là đường chim bay × 1,35, giới hạn 15 km cho ô tô và 10 km cho xe máy. Các ngưỡng này tránh điều xe từ một đô thị xa chỉ vì còn đủ pin. Khoảng cách này là ước tính, tuyến tới điểm đón qua phà hoặc địa hình đặc thù có thể khác.

Mỗi xe có một tên tài xế do bộ sinh dữ liệu của đồ án cấp theo `vehicle_ref`. Hai xe có thể có cùng tên. Chuỗi `VN-SIM-*` là mã nhận diện trong danh mục. Dữ liệu này không xác minh danh tính người lái hoặc biển số đăng ký ngoài thực tế.

ID `SIMV-VN-*` tách khỏi bộ `SIMV-HN-*`. Khi chạy lại `seed-pilot-catalog`, các dòng cũ thiếu tên được bổ sung từ CSV theo đúng xe. Tên đã có, cờ sẵn sàng và xe đang phân cho chuyến được giữ lại. Dòng Hà Nội và chuyến đã đặt được giữ để đọc lịch sử, còn lựa chọn quốc gia đọc pool quốc gia. Feed quốc gia đã kích hoạt thay toàn bộ pool mô phỏng. Nếu chỉ có feed Hà Nội hoạt động, yêu cầu đón trong khung Hà Nội dùng feed đó, yêu cầu ngoài khung dùng pool quốc gia. Snapshot quan sát không được trộn với xe mô phỏng trong cùng lần chọn.

Khi đặt xe thành công, migration 018 lưu tọa độ danh mục của xe được chọn cùng booking. Bản đồ dùng tọa độ này để vẽ **Xe đang đến** và lấy tuyến VietMap tới điểm đón. Bộ dữ liệu chỉ cung cấp vị trí tĩnh. [Schema](../../../../docs/database/DATABASE.md) · [Bản đồ xe đến đón](../../../../docs/project/vietmap/RUNBOOK.md)

## Bộ kiểm thử Hà Nội

Bộ dữ liệu mô phỏng 48 xe điện (24 ô tô, 24 xe máy) để thay 8 xe `SIM-FLEET-*` giống hệt nhau trong seed hiện tại. Dùng khi ghép API tìm kiếm và khả dụng xe. Thông số mẫu xe lấy từ nguồn công khai. Biển số, tài xế, vị trí và mức pin là dữ liệu tự sinh, không phải xe hay người thật. Dataset không phải dữ liệu của bất kỳ hãng vận tải nào.

| File | Nội dung |
|---|---|
| [vehicle_models.json](vehicle_models.json) | 6 mẫu xe VinFast: pin, quãng đường công bố, số chỗ, tốc độ, nguồn |
| [service_types.json](service_types.json) | 4 loại dịch vụ khớp bảng `service_types`, ánh xạ sang mẫu xe |
| [fleet_vehicles.csv](fleet_vehicles.csv) | 48 xe. 8 cột đầu khớp đúng bảng `fleet_vehicles`, các cột sau là mở rộng |
| [fleet_vehicles.json](fleet_vehicles.json) | Cùng dữ liệu, kèm seed và giả định, dùng làm fixture API |
| [build_fleet.py](build_fleet.py) | Script sinh dữ liệu tất định và tự kiểm |

## Mẫu xe

| Mẫu | Loại | Dịch vụ | Chỗ | Pin | Quãng đường công bố |
|---|---|---|---|---|---|
| VinFast Minio Green | CAR | `ECO` | 4 | 18,64 kWh | 215 km NEDC |
| VinFast Herio Green (từ VF 5) | CAR | `CAR5` | 5 | chưa công bố | 326 km NEDC |
| VinFast Nerio Green (từ VF e34) | CAR | `CAR5` | 5 | 41,9 kWh | 318 km NEDC |
| VinFast Limo Green | CAR | `CAR7` | 7 | LFP, chưa công bố kWh | 450 km NEDC |
| VinFast Feliz S | MOTORBIKE | `BIKE` | 2 | 3,5 kWh LFP | 198 km |
| VinFast Evo Grand | MOTORBIKE | `BIKE` | 2 | 2,4 kWh × 1–2 pin | 134 km / 262 km |

Số xe: Minio Green 8, Herio Green 6, Nerio Green 6, Limo Green 4, Feliz S 14, Evo Grand 10.

Dòng ô tô "Green" là bản VinFast làm cho kinh doanh vận tải (ra mắt 02/2025). Nhà vận hành không công bố mẫu xe máy cố định. Feliz S và Evo Grand được chọn vì báo chí ghi nhận tài xế xe công nghệ đang dùng. Nguồn từng số liệu và chỗ các nguồn mâu thuẫn ghi trong `vehicle_models.json`.

## Phân bố và giả định

- **Trạng thái:** 32 xe `AVAILABLE`, còn lại `ON_TRIP`, `CHARGING`, `OFFLINE`. `available = (status == AVAILABLE)`.
- **Vị trí:** quanh 13 quận/huyện trong khung mô phỏng Hà Nội.
- **Quãng đường còn lại:** `rated_range_km × battery_pct × 0,80`. Hệ số 0,80 quy đổi số công bố ra mức chạy nội đô. 6 xe sẵn sàng có pin 7–11% để thử bộ lọc quãng đường.
- **Dự phòng:** giữ như `FLEET_INPUTS` hiện tại, ô tô 10 km, xe máy 5 km.
- **Quãng tới đón và ETA:** khi báo giá và đặt xe, `src/gsm/fleet.py` tính từ `lat`/`lng` của xe tới điểm đón thật: đường chim bay × 1,35; ETA dùng 22 km/h cho ô tô, 20 km/h cho xe máy, cộng 60 giây điều phối. Cột `approach_m`/`eta_s` trong dataset tính tới điểm tham chiếu Hồ Hoàn Kiếm, chỉ dùng khi không có điểm đón hoặc xe thiếu tọa độ.

Đổi giả định ở đầu `build_fleet.py`, chạy lại `python src/gsm/seed_data/fleet/build_fleet.py`. CI hoặc reviewer chạy `--check` để xác nhận file khớp script.

## Nạp vào PostgreSQL

Migration `008_fleet_dataset` thêm thuộc tính đội xe. Migration `009_quote_four_options` nâng giới hạn `quote_options.rank` từ 3 lên 4. Với DB cũ, chạy migrate rồi seed lại để nạp dữ liệu và biểu giá demo hiện hành. Seed tạo `CAR5` và `CAR7` ở trạng thái bật và bật lại các dòng đã bị tắt theo seed cũ, kể cả khi `ON CONFLICT (code) DO NOTHING` bỏ qua lệnh INSERT.

Seed đọc 48 xe từ `fleet_vehicles.csv`. `ON CONFLICT (vehicle_ref) DO NOTHING` giữ dữ liệu và cờ `available` của xe đã có, kể cả xe đang được phân bổ. Xe mới nhận cờ `available` từ CSV. Seed có lệnh riêng đặt `available=false` cho các xe `SIM-FLEET-*` đời cũ để giữ lịch sử.

```bash
python -m src.gsm.db migrate
python -m src.gsm.db seed
```

Test PostgreSQL tính kỳ vọng từ dataset (xe có quãng dư lớn nhất, số xe khả dụng), không còn dựa vào `SIM-FLEET-*`. Đổi dataset rồi chạy `build_fleet.py` thì test vẫn đúng.

Mỗi báo giá có tối đa bốn phương án `ECO`, `CAR5`, `CAR7` và `BIKE`. Một phương án chỉ xuất hiện khi dịch vụ bật, có biểu giá hiệu lực trong vùng, có tuyến cho loại xe và còn xe phù hợp hạng với đủ tầm chạy tới điểm đón, hết hành trình và phần dự phòng.

## Việc cần làm để ghép API

1. ~~**Migration 008 và seed**~~ · đã xong: các cột `service_code`, `model_code`, `vehicle_label`, `plate_display`, `driver_display_name`, `battery_pct`, `lat`, `lng`; seed đọc dataset.
2. ~~**Tách 4/5/7 chỗ khi chọn xe**~~ · đã xong: `fleet.candidate`/`allocate` lọc theo `service_code`.
3. ~~**Quãng tới đón theo từng điểm đón**~~ · đã xong: haversine × 1,35 từ `lat`/`lng` của xe tới điểm đón.
4. ~~**Snapshot điều xe**~~ · đã xong: `vehicle_label`, `driver_display_name` lấy từ xe được phân bổ.
5. ~~**Bật dịch vụ mới**~~ · đã xong: `CAR5` (`gsm-car5-tier-1`) và `CAR7` (`gsm-car7-tier-1`), giá demo; báo giá tối đa 4 phương án (REST 1.10.0).
6. ~~**Màn quét xe**~~ · đã xong: frontend giữ C5.5a "Đang tìm xe" tối thiểu 4 giây tính từ lúc bấm đặt (`VEHICLE_SCAN_MIN_MS` trong `frontend/src/modules/booking/model/use-scan-reveal.ts`), rồi mới hiện xe ở C5.5b. Server vẫn xác nhận và phân bổ ngay trong một giao dịch.

## Nhập snapshot đội xe đã thu thập

Migration `013_fleet_measurements` thêm đường nhập riêng. Seed demo vẫn chạy như trước. Dùng DB đã migrate và đã có catalog dịch vụ dự án.

```bash
python -m src.gsm.db migrate
python -m src.gsm.fleet_import /private/fleet.json --validate-only
python -m src.gsm.fleet_import /private/fleet.json
python -m src.gsm.fleet_import /private/fleet.json --activate
```

Mỗi file là snapshot đầy đủ của một vùng khớp `GSM_SERVICE_REGION`, từ một nguồn được phép cung cấp dữ liệu. Cấp cho mỗi xe một mã giả danh ổn định, duy nhất trong nguồn. Đặt file riêng ngoài repo. Chỉ cung cấp mã nguồn ổn định, dữ liệu vận hành cần thiết và vị trí xe được phép sử dụng. Timestamp ISO 8601 phải có múi giờ. Ví dụ dưới dùng dữ liệu tổng hợp và timestamp minh họa.

```json
{
  "schema_version": 1,
  "source_id": "synthetic-qa",
  "region_code": "HANOI",
  "captured_at": "2026-12-01T09:00:00+07:00",
  "range_basis": "SOURCE_ESTIMATE",
  "price_basis": "PROJECT_DEMO",
  "vehicles": [
    {
      "vehicle_id": "qa-001",
      "service_code": "ECO",
      "model_code": "VF_MINIO_GREEN",
      "observed_at": "2026-12-01T08:59:30+07:00",
      "status": "AVAILABLE",
      "battery_pct": 15,
      "remaining_range_m": 10000,
      "reserve_m": 2000,
      "lat": 21.02,
      "lng": 105.85
    }
  ]
}
```

- `lat` và `lng` là tọa độ WGS84 dạng độ thập phân. `battery_pct` là phần trăm nguyên từ 0 đến 100. `remaining_range_m` là tầm chạy ước tính tại lúc quan sát, trước khi trừ phần dự phòng `reserve_m`. Cả hai dùng mét nguyên. Giữ nguyên phương pháp ước tính đã đối soát với nguồn khi chuẩn hóa.
- Ghép `service_code` và `model_code` theo [catalog](service_types.json). `AVAILABLE` được xét phân xe. `BUSY`, `CHARGING` và `OFFLINE` được lưu nhưng không được phân. Các bản ghi quá 15 phút hoặc ở tương lai bị từ chối khi nhập. Mốc quan sát xe không được sau mốc chụp snapshot. Xe pin 0% không được phân và không thể khai báo tầm chạy dương.
- Chạy `--validate-only` để chạy cùng kiểm tra với lần nhập thật rồi hoàn tác mọi thay đổi. Chạy lệnh mặc định để lưu dữ liệu trước lần bật. `--activate` chuyển vùng sang xét snapshot đã nhập. Sau khi bật, các lần nhập tiếp theo áp dụng ngay. Xe vắng mặt trong snapshot mới mất khả dụng. Snapshot rỗng khi feed đang bật thể hiện hết xe và không chuyển về seed.
- Chỉ dùng file đầy đủ mới nhất khi bật. Chọn xe cần tọa độ đón và quan sát dưới 15 phút. Xe đủ điều kiện khi tầm chạy ước tính bao phủ quãng tới đón, hành trình và dự phòng. Quãng tới đón và ETA vẫn do thuật toán demo ước tính. Snapshot trùng byte không cấp lại xe. Xe đã phân giữ trạng thái đã dùng khi nguồn gửi lại trạng thái `AVAILABLE`, theo vòng đời phân một lần của MVP. Hệ thống hiện không có thao tác xóa dấu phân xe hoặc cấp lại cùng mã xe.
- Database giữ mã nguồn, thời điểm chụp, SHA-256 của snapshot hiện hành và thời điểm quan sát của từng xe. Tại nguồn được phép, giữ bản gốc riêng để đối soát. Giá cho phép đặt vẫn là `PROJECT_DEMO` và dispatch vẫn là `SIMULATED`. Radar minh họa vị trí và không hiển thị GPS của xe trong feed. Công cụ chỉ nhập file do người vận hành cung cấp, chưa nối Green SM hoặc hệ thống điều xe.
