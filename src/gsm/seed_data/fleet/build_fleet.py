"""Sinh dataset đội xe điện mô phỏng cho Hà Nội từ vehicle_models.json và service_types.json.

Chạy: python src/gsm/seed_data/fleet/build_fleet.py  (ghi fleet_vehicles.csv và fleet_vehicles.json cạnh file này)
Kiểm: python src/gsm/seed_data/fleet/build_fleet.py --check  (sinh lại trong bộ nhớ, so với file đã ghi)

Dữ liệu là mô phỏng: biển số, tài xế, vị trí và mức pin đều tự sinh, không phải xe hay người thật.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261125
REGION = "HANOI"
# Khung mô phỏng của đội xe Hà Nội: west, south, east, north.
SERVICE_BOUNDS = (105.65, 20.85, 106.05, 21.23)

# Giả định mô phỏng. Đổi ở đây rồi chạy lại script.
REAL_WORLD_RANGE_FACTOR = 0.80  # quãng đường thực tế so với số công bố (NEDC/tiêu chuẩn hãng)
RESERVE_M = {"CAR": 10_000, "MOTORBIKE": 5_000}  # giữ như FLEET_INPUTS hiện tại
CITY_SPEED_KMH = {"CAR": 22, "MOTORBIKE": 20}  # tốc độ trung bình nội đô khi tới điểm đón
DETOUR_FACTOR = 1.35  # đường thực / đường chim bay
DISPATCH_OVERHEAD_S = 60
# Schema hiện tại lưu approach_m tĩnh. Dataset tính từ vị trí xe tới điểm đón tham chiếu này.
REFERENCE_PICKUP = {"name": "Hồ Hoàn Kiếm", "lat": 21.0287, "lng": 105.8524}

FLEET_MIX = {  # model_code: số xe
    "VF_MINIO_GREEN": 8,
    "VF_HERIO_GREEN": 6,
    "VF_NERIO_GREEN": 6,
    "VF_LIMO_GREEN": 4,
    "VF_FELIZ_S": 14,
    "VF_EVO_GRAND": 10,
}
STATUS_WEIGHTS = {"AVAILABLE": 0.70, "ON_TRIP": 0.15, "CHARGING": 0.10, "OFFLINE": 0.05}
BATTERY_PCT = {"AVAILABLE": (25, 100), "ON_TRIP": (30, 90), "CHARGING": (5, 40), "OFFLINE": (10, 100)}
LOW_BATTERY_AVAILABLE = 3  # số xe AVAILABLE pin rất thấp mỗi nhóm, để thử bộ lọc quãng đường

AREAS = [
    ("Hoàn Kiếm", 21.0285, 105.8542), ("Ba Đình", 21.0340, 105.8140), ("Cầu Giấy", 21.0362, 105.7906),
    ("Đống Đa", 21.0180, 105.8295), ("Hai Bà Trưng", 21.0060, 105.8570), ("Thanh Xuân", 20.9935, 105.8040),
    ("Hoàng Mai", 20.9746, 105.8630), ("Long Biên", 21.0470, 105.8890), ("Tây Hồ", 21.0700, 105.8190),
    ("Nam Từ Liêm", 21.0130, 105.7660), ("Bắc Từ Liêm", 21.0700, 105.7600), ("Hà Đông", 20.9710, 105.7780),
    ("Gia Lâm", 21.0200, 105.9400),
]
DRIVER_NAMES = [
    "An", "Bình", "Châu", "Dũng", "Giang", "Hà", "Hải", "Hiếu", "Hòa", "Hùng", "Khoa", "Lâm", "Linh", "Long",
    "Mai", "Minh", "Nam", "Ngọc", "Phong", "Phúc", "Quang", "Sơn", "Tâm", "Thảo", "Thắng", "Trang", "Trung",
    "Tú", "Tuấn", "Việt",
]
CSV_COLUMNS = [
    # 8 cột đầu khớp đúng bảng fleet_vehicles hiện tại (migration 005).
    "vehicle_ref", "vehicle_category", "region_code", "approach_m", "remaining_range_m", "reserve_m", "eta_s",
    "available",
    # Cột mở rộng cho API tìm kiếm/khả dụng.
    "service_code", "model_code", "vehicle_label", "plate_display", "driver_display_name", "status",
    "battery_pct", "battery_packs", "rated_range_km", "lat", "lng", "area",
]


def _haversine_m(lat1, lng1, lat2, lng2):
    r = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lng2 - lng1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def build():
    rng = random.Random(SEED)
    models = {m["model_code"]: m for m in _load("vehicle_models.json")["models"]}
    service_of = {code: s["code"] for s in _load("service_types.json")["service_types"] for code in s["model_codes"]}
    statuses, weights = zip(*STATUS_WEIGHTS.items())
    counters = {"CAR": 0, "MOTORBIKE": 0}
    low_battery_left = {"CAR": LOW_BATTERY_AVAILABLE, "MOTORBIKE": LOW_BATTERY_AVAILABLE}
    rows = []
    for model_code, count in FLEET_MIX.items():
        model = models[model_code]
        category = model["vehicle_category"]
        for _ in range(count):
            counters[category] += 1
            number = counters[category]
            area, base_lat, base_lng = AREAS[rng.randrange(len(AREAS))]
            lat = round(base_lat + rng.uniform(-0.008, 0.008), 6)
            lng = round(base_lng + rng.uniform(-0.008, 0.008), 6)
            status = rng.choices(statuses, weights)[0]
            if status == "AVAILABLE" and low_battery_left[category] and rng.random() < 0.3:
                low_battery_left[category] -= 1
                battery_pct = rng.randint(6, 12)
            else:
                battery_pct = rng.randint(*BATTERY_PCT[status])
            packs = 1
            rated_km = model["rated_range_km"]
            if model.get("battery_packs_max", 1) > 1 and rng.random() < 0.6:
                packs, rated_km = 2, model["rated_range_km_two_packs"]
            remaining_m = int(rated_km * 1000 * battery_pct / 100 * REAL_WORLD_RANGE_FACTOR)
            approach_m = int(_haversine_m(lat, lng, REFERENCE_PICKUP["lat"], REFERENCE_PICKUP["lng"]) * DETOUR_FACTOR)
            eta_s = int(approach_m / (CITY_SPEED_KMH[category] / 3.6)) + DISPATCH_OVERHEAD_S
            prefix = "C" if category == "CAR" else "B"
            plate = f"{'30' if category == 'CAR' else '29'}SIM-{prefix}{number:03}"
            rows.append({
                "vehicle_ref": f"SIMV-HN-{category}-{number:03}",
                "vehicle_category": category,
                "region_code": REGION,
                "approach_m": approach_m,
                "remaining_range_m": remaining_m,
                "reserve_m": RESERVE_M[category],
                "eta_s": eta_s,
                "available": status == "AVAILABLE",
                "service_code": service_of[model_code],
                "model_code": model_code,
                "vehicle_label": f"{model['display_name']} · {plate}",
                "plate_display": plate,
                "driver_display_name": f"Tài xế {DRIVER_NAMES[rng.randrange(len(DRIVER_NAMES))]}",
                "status": status,
                "battery_pct": battery_pct,
                "battery_packs": packs,
                "rated_range_km": rated_km,
                "lat": lat,
                "lng": lng,
                "area": area,
            })
    validate(rows, models)
    return rows


def validate(rows, models):
    west, south, east, north = SERVICE_BOUNDS
    refs = set()
    for r in rows:
        assert r["vehicle_ref"] not in refs, r["vehicle_ref"]
        refs.add(r["vehicle_ref"])
        model = models[r["model_code"]]
        assert r["vehicle_category"] == model["vehicle_category"] in ("CAR", "MOTORBIKE"), r
        assert west <= r["lng"] <= east and south <= r["lat"] <= north, r
        assert 0 <= r["remaining_range_m"] <= r["rated_range_km"] * 1000, r
        assert min(r["approach_m"], r["reserve_m"], r["eta_s"]) >= 0, r
        assert r["available"] == (r["status"] == "AVAILABLE"), r
    for category in ("CAR", "MOTORBIKE"):
        assert any(r["available"] and r["vehicle_category"] == category for r in rows), category


def render(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, CSV_COLUMNS, lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow({**r, "available": "true" if r["available"] else "false"})
    meta = {
        "schema_version": "1.0",
        "generated_by": "src/gsm/seed_data/fleet/build_fleet.py",
        "seed": SEED,
        "simulated": True,
        "region_code": REGION,
        "reference_pickup": REFERENCE_PICKUP,
        "assumptions": {
            "real_world_range_factor": REAL_WORLD_RANGE_FACTOR,
            "reserve_m": RESERVE_M,
            "city_speed_kmh": CITY_SPEED_KMH,
            "detour_factor": DETOUR_FACTOR,
            "dispatch_overhead_s": DISPATCH_OVERHEAD_S,
        },
        "vehicles": rows,
    }
    return buffer.getvalue(), json.dumps(meta, ensure_ascii=False, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="so file đã ghi với dữ liệu sinh lại")
    args = parser.parse_args()
    csv_text, json_text = render(build())
    targets = {HERE / "fleet_vehicles.csv": csv_text, HERE / "fleet_vehicles.json": json_text}
    if args.check:
        stale = [p.name for p, text in targets.items() if not p.exists() or p.read_text(encoding="utf-8") != text]
        if stale:
            sys.exit(f"Lệch với dữ liệu sinh lại: {', '.join(stale)}. Chạy lại build_fleet.py.")
        print("fleet dataset khớp")
        return
    for path, text in targets.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"Đã ghi {len(csv_text.splitlines()) - 1} xe vào {', '.join(p.name for p in targets)}")


if __name__ == "__main__":
    main()
