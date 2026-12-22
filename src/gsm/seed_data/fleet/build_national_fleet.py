"""Generate the deterministic 3,000-vehicle Vietnamese dispatch fixture."""

import argparse
import csv
import io
import random
from collections import Counter

from src.gsm.coverage import NATIONAL_REGION, classify_vietnam
from src.gsm.seed_data.fleet import build_fleet as sample

SEED = 20261203
TOTAL = 3000
PATH = sample.HERE / "fleet_vietnam.csv"
FAMILY_NAMES = ("Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Phan", "Vũ", "Đặng", "Đỗ", "Bùi", "Hồ", "Đinh")
GIVEN_NAMES = (
    "Minh An", "Ngọc Anh", "Quốc Bảo", "Thùy Chi", "Tiến Dũng", "Hương Giang", "Thanh Hà",
    "Quang Hải", "Trung Hiếu", "Gia Huy", "Minh Khoa", "Bảo Lâm", "Khánh Linh", "Đức Long",
    "Ngọc Mai", "Hoàng Nam", "Thanh Phong", "Minh Phúc", "Đức Quang", "Trường Sơn", "Minh Tâm",
    "Phương Thảo", "Thu Trang", "Anh Tú", "Minh Tuấn", "Quốc Việt",
)
# Public urban access points and transport landmarks, WGS84. All vehicles assigned
# to a landmark share its staging point. No random offset can put a car in water.
HUBS = (
    ("Bắc · Ga Hà Nội", 21.02440, 105.84110, 13),
    ("Bắc · Bến xe Mỹ Đình", 21.02892, 105.77850, 8),
    ("Bắc · Sân bay Nội Bài", 21.21831, 105.80466, 5),
    ("Bắc · Bãi đỗ VinUniversity, Gia Lâm", 20.99036, 105.94537, 5),
    ("Bắc · Ga Văn Điển", 20.94431, 105.84554, 2),
    ("Bắc · Trung tâm Sơn Tây", 21.14506, 105.50642, 2),
    ("Bắc · Ga Hải Phòng", 20.85405, 106.68690, 6),
    ("Bắc · Trung tâm Hạ Long", 20.95169, 107.08241, 3),
    ("Bắc · Ga Bắc Ninh", 21.17951, 106.06697, 3),
    ("Bắc · Ga Từ Sơn", 21.12307, 105.96253, 2),
    ("Bắc · Trung tâm Việt Trì", 21.32212, 105.40245, 2),
    ("Bắc · Ga Vĩnh Yên", 21.30445, 105.59815, 2),
    ("Bắc · Trung tâm Thái Nguyên", 21.59380, 105.84362, 2),
    ("Bắc · Trung tâm Tuyên Quang", 21.82348, 105.21460, 1),
    ("Bắc · Ga Phủ Lý", 20.54252, 105.91108, 2),
    ("Bắc · Ga Ninh Bình", 20.24188, 105.97443, 2),
    ("Bắc · Ga Nam Định", 20.41789, 106.16120, 2),
    ("Bắc · Ga Lào Cai", 22.48948, 103.97651, 2),
    ("Bắc · Trung tâm Lạng Sơn", 21.85306, 106.76129, 2),
    ("Bắc · Sân bay Điện Biên", 21.39758, 103.00539, 1),
    ("Bắc · Trung tâm Sơn La", 21.32743, 103.91354, 1),
    ("Bắc · Trung tâm Cao Bằng", 22.66754, 106.25719, 1),
    ("Bắc · Trung tâm Móng Cái", 21.52472, 107.96659, 1),
    ("Trung · Ga Thanh Hóa", 19.80694, 105.77156, 2),
    ("Trung · Ga Vinh", 18.68758, 105.66655, 3),
    ("Trung · Trung tâm Cửa Lò", 18.80271, 105.72763, 1),
    ("Trung · Trung tâm Hà Tĩnh", 18.34200, 105.90662, 2),
    ("Trung · Ga Đồng Hới", 17.46566, 106.59635, 1),
    ("Trung · Ga Đông Hà", 16.81422, 107.09303, 1),
    ("Trung · Ga Huế", 16.45421, 107.57862, 4),
    ("Trung · Sân bay Đà Nẵng", 16.05686, 108.20209, 7),
    ("Trung · Ga Đà Nẵng", 16.07160, 108.20860, 7),
    ("Trung · Bến xe Hội An", 15.88713, 108.32056, 3),
    ("Trung · Ga Tam Kỳ", 15.57222, 108.47157, 1),
    ("Trung · Ga Quảng Ngãi", 15.12468, 108.79180, 2),
    ("Trung · Trung tâm Quy Nhơn", 13.77609, 109.22369, 2),
    ("Trung · Trung tâm Tuy Hòa", 13.09540, 109.31015, 2),
    ("Trung · Ga Nha Trang", 12.24835, 109.18499, 3),
    ("Trung · Trung tâm Cam Ranh", 11.90128, 109.14600, 2),
    ("Trung · Trung tâm Phan Rang", 11.57871, 108.98831, 1),
    ("Trung · Trung tâm Phan Thiết", 10.93070, 108.10418, 2),
    ("Trung · Trung tâm Đà Lạt", 11.94363, 108.43868, 3),
    ("Trung · Trung tâm Buôn Ma Thuột", 12.67969, 108.04387, 2),
    ("Trung · Sân bay Pleiku", 14.00557, 108.01070, 2),
    ("Trung · Trung tâm Kon Tum", 14.35614, 108.00092, 1),
    ("Trung · Trung tâm Gia Nghĩa", 11.99573, 107.69047, 1),
    ("Nam · Ga Sài Gòn", 10.78250, 106.67750, 14),
    ("Nam · Sân bay Tân Sơn Nhất", 10.81233, 106.66505, 9),
    ("Nam · Bến xe Miền Tây", 10.74087, 106.62303, 7),
    ("Nam · Bến xe Miền Đông mới", 10.87901, 106.81060, 4),
    ("Nam · Ga Biên Hòa", 10.95026, 106.82784, 5),
    ("Nam · Trung tâm Thủ Dầu Một", 10.98040, 106.65169, 4),
    ("Nam · Bến xe Vũng Tàu", 10.35162, 107.08646, 3),
    ("Nam · Trung tâm Cần Thơ", 10.03358, 105.78289, 4),
    ("Nam · Trung tâm Tân An", 10.53569, 106.40927, 2),
    ("Nam · Trung tâm Mỹ Tho", 10.35776, 106.35976, 2),
    ("Nam · Trung tâm Bến Tre", 10.24129, 106.37615, 2),
    ("Nam · Trung tâm Vĩnh Long", 10.25236, 105.97297, 2),
    ("Nam · Trung tâm Trà Vinh", 9.93623, 106.34399, 1),
    ("Nam · Trung tâm Sóc Trăng", 9.60167, 105.97408, 2),
    ("Nam · Trung tâm Bạc Liêu", 9.29242, 105.72145, 2),
    ("Nam · Trung tâm Long Xuyên", 10.38438, 105.43379, 2),
    ("Nam · Trung tâm Châu Đốc", 10.70541, 105.11812, 1),
    ("Nam · Trung tâm Tây Ninh", 11.31138, 106.10005, 2),
    ("Nam · Trung tâm Đồng Xoài", 11.53470, 106.88342, 1),
    ("Nam · Bến xe Rạch Giá", 10.00411, 105.09858, 2),
    ("Nam · Trung tâm Cà Mau", 9.17848, 105.14836, 2),
    ("Đảo · Sân bay Phú Quốc", 10.17082, 103.99251, 3),
    ("Đảo · Sân bay Côn Đảo", 8.73190, 106.62800, 2),
    ("Đảo · Trung tâm Cát Bà", 20.72563, 107.05077, 2),
    ("Đảo · Trung tâm Lý Sơn", 15.37950, 109.11700, 1),
)


def build():
    rng = random.Random(SEED)
    models = {row["model_code"]: row for row in sample._load("vehicle_models.json")["models"]}
    classes = {code: service["code"] for service in sample._load("service_types.json")["service_types"]
               for code in service["model_codes"]}
    weights = sum(hub[3] for hub in HUBS)
    quotas = [TOTAL * hub[3] // weights for hub in HUBS]
    largest_remainders = sorted(range(len(HUBS)), key=lambda i: -(TOTAL * HUBS[i][3] % weights))
    for index in largest_remainders[:TOTAL - sum(quotas)]:
        quotas[index] += 1
    mix = [code for code, n in sample.FLEET_MIX.items() for _ in range(n)]
    statuses, status_weights = zip(*sample.STATUS_WEIGHTS.items())
    rows = []
    for (area, lat, lng, _), count in zip(HUBS, quotas):
        if classify_vietnam({"lat": lat, "lng": lng}) != "inside":
            raise ValueError(f"Unverified staged fleet location: {area}")
        # Include every model in each cluster before distributing the remaining seats by mix.
        codes = [*models, *rng.choices(mix, k=count - len(models))]
        for index, code in enumerate(codes):
            model = models[code]
            category = model["vehicle_category"]
            status = "AVAILABLE" if index < len(models) else rng.choices(statuses, status_weights)[0]
            battery = rng.randint(*sample.BATTERY_PCT[status])
            if index >= len(models) and status == "AVAILABLE" and rng.random() < 0.06:
                battery = rng.randint(6, 12)
            packs = 2 if model.get("battery_packs_max", 1) > 1 and rng.random() < 0.6 else 1
            rated = model["rated_range_km_two_packs"] if packs == 2 else model["rated_range_km"]
            ordinal = len(rows) + 1
            plate = f"VN-SIM-{ordinal:04d}"
            vehicle_ref = f"SIMV-VN-{ordinal:04d}"
            # Key the public display name to the vehicle, independently of the availability and battery draws.
            name_rng = random.Random(vehicle_ref)
            rows.append({
                "vehicle_ref": vehicle_ref, "vehicle_category": category, "region_code": NATIONAL_REGION,
                "approach_m": 0, "remaining_range_m": int(rated * 1000 * battery / 100 * sample.REAL_WORLD_RANGE_FACTOR),
                "reserve_m": sample.RESERVE_M[category], "eta_s": sample.DISPATCH_OVERHEAD_S,
                "available": str(status == "AVAILABLE").lower(), "service_code": classes[code], "model_code": code,
                "vehicle_label": f"{model['display_name']} · {plate}", "plate_display": plate,
                "driver_display_name": f"{name_rng.choice(FAMILY_NAMES)} {name_rng.choice(GIVEN_NAMES)}",
                "status": status, "battery_pct": battery, "battery_packs": packs,
                "rated_range_km": rated, "lat": lat, "lng": lng, "area": area,
            })
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = build()
    output = io.StringIO()
    writer = csv.DictWriter(output, sample.CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    content = output.getvalue().encode("utf-8")
    if args.check:
        if PATH.read_bytes() != content:
            raise SystemExit("Fleet CSV does not match the generator")
    else:
        PATH.write_bytes(content)
    print(f"{len(rows)} simulated vehicles, {len(HUBS)} staging points, {dict(Counter(row['status'] for row in rows))}")


if __name__ == "__main__":
    main()
