"""VietMap v4 (Autocomplete, Place, Reverse and Route) adapter tests. All HTTP is synthetic."""

import logging

import httpx
import pytest
from pydantic import SecretStr

from src.config import get_settings
from src.gsm import providers, vietmap
from src.gsm.address_labels import clean_address_mentions, display_address_label, distinguish_candidate_labels
from src.gsm.auth import GsmError
from src.gsm.contract import validator

PICKUP = {"display_address": "Ga Hà Nội", "location": {"lat": 21.0245, "lng": 105.8412}}
DROPOFF = {"display_address": "Công viên Thống Nhất", "location": {"lat": 21.0129, "lng": 105.8436}}
TOKEN = "synthetic-key-never-log"
CAR_LINE = [[105.8412, 21.0245], [105.8441, 21.0201], [105.8436, 21.0129]]
BIKE_LINE = [[105.8412, 21.0245], [105.845, 21.019], [105.8436, 21.0129]]
BIKE_POLYLINE5 = "cji_Cob_eSja@wVbe@vG"


@pytest.mark.parametrize(("label", "display"), [
    ("7PG7XWWR+23 Xã Gia Lâm,Thành phố Hà Nội", "Xã Gia Lâm, Thành phố Hà Nội"),
    ("Nhà văn hóa — XWRW+CF7, Xã Gia Lâm", "Nhà văn hóa, Xã Gia Lâm"),
    ("Cổng chính (21.0356,105.8321), Phường Cửa Nam", "Cổng chính, Phường Cửa Nam"),
    ("(105.8321, 21.0356)", "Vị trí đã ghim"),
    ("7PG7XWWR+", "Vị trí đã ghim"),
    ("7PG7XWWR+23MJ — ghim phía đông", "Vị trí đã ghim — ghim phía đông"),
    ("Cổng 2, số 12/3 Đường 3/2, Phường Cửa Nam", "Cổng 2, số 12/3 Đường 3/2, Phường Cửa Nam"),
    ("C++ và 23+45, Phường X", "C++ và 23+45, Phường X"),
])
def test_address_labels_strip_provider_tokens_only(label, display):
    assert display_address_label(label) == display


def test_candidates_with_different_codes_keep_distinct_pin_labels_and_original_identity():
    candidates = [
        {"candidate_id": "east", "label": "XWRW+CF7, Xã Gia Lâm", "address": {
            "display_address": "XWRW+CF7, Xã Gia Lâm", "location": {"lat": 21.04, "lng": 105.86}}},
        {"candidate_id": "west", "label": "XWRW+CH7, Xã Gia Lâm", "address": {
            "display_address": "XWRW+CH7, Xã Gia Lâm", "location": {"lat": 21.04, "lng": 105.85}}},
    ]
    result = distinguish_candidate_labels(candidates)
    assert [item["label"] for item in result] == ["Xã Gia Lâm — ghim phía đông", "Xã Gia Lâm — ghim phía tây"]
    assert [(item["candidate_id"], item["address"]) for item in result] == [
        (item["candidate_id"], item["address"]) for item in candidates
    ]
    assert clean_address_mentions("Bác đi từ 7PG7XWWR+23 đến Cổng trường.") == "Bác đi từ Vị trí đã ghim đến Cổng trường."


@pytest.mark.parametrize("display", ["7PG7XWWR+23MJ", "7PG7XWWR+23 Phường Cửa Nam"])
def test_vietmap_uses_named_fields_when_display_has_no_street_or_poi(monkeypatch, display):
    location = {"lat": 21.04, "lng": 105.85}
    record = {"ref_id": "fixture-pin", "display": display, "name": "Cổng 2",
              "address": "số 12/3 Đường 3/2, Phường Cửa Nam", **location}
    monkeypatch.setattr(vietmap, "_get", lambda kind, params: record if kind == "place" else [record])
    expected = "Cổng 2, số 12/3 Đường 3/2, Phường Cửa Nam"
    assert vietmap.suggest("Cổng 2")[0]["label"] == expected
    assert vietmap.resolve("fixture-pin")["display_address"] == expected
    assert vietmap.reverse(location)[0]["display_address"] == expected
    assert vietmap.reverse(location)[0]["location"] == location


@pytest.fixture(autouse=True)
def vietmap_config(monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gsm_map_provider", "VIETMAP")
    monkeypatch.setattr(settings, "vietmap_api_key", SecretStr(TOKEN))


@pytest.mark.parametrize(("query", "canonical"), [
    ("Nhà hát Lớn", "Nhà Hát Lớn Hà Nội"), ("Hồ Gươm", "Hồ Hoàn Kiếm"),
    ("VinUni", "VinUniversity"), ("Đại học VinUni", "VinUniversity"),
])
def test_voice_lookup_retries_verified_hanoi_alias_inside_same_search(monkeypatch, query, canonical):
    monkeypatch.setattr(get_settings(), "gsm_service_region", "HANOI")
    monkeypatch.setattr(get_settings(), "gsm_service_bounds", (105.65, 20.85, 106.05, 21.23))
    lookups = []

    def get(endpoint, params):
        if endpoint == "autocomplete":
            text = params["text"]
            lookups.append(text)
            # The short name returns a place with an appended locality and street.
            label = canonical if text == canonical else canonical + " Tràng Tiền"
            return [{"ref_id": "fixture-ref", "name": label, "display": label, "city": "Hà Nội"}]
        return {"name": canonical, "display": canonical, "city": "Hà Nội", "lat": 21.02, "lng": 105.85}

    monkeypatch.setattr(vietmap, "_get", get)
    assert providers.geocode(query, "LIVE", require_relevance=True) == []
    assert lookups == [query]
    lookups.clear()
    results = providers.geocode(query, "LIVE", require_relevance=True, trusted_voice=True)
    assert lookups == [query, canonical]
    assert [item["display_address"] for item in results] == [canonical]

    monkeypatch.setattr(get_settings(), "gsm_service_region", "TEST_OTHER_REGION")
    lookups.clear()
    assert providers.geocode(query, "LIVE", require_relevance=True, trusted_voice=True) == []
    assert lookups == [query]


def wire(monkeypatch, responses):
    """Record only Route v4 GETs and return the fixture for the requested vehicle."""
    seen = []

    def request(_client, method, url, **kwargs):
        assert method == "GET" and url == "https://maps.vietmap.vn/api/route/v4"
        params = kwargs["params"]
        seen.append(params)
        logging.getLogger("httpx").info("wire %s %s", url, params)
        reply = responses[params["vehicle"]]
        if isinstance(reply, Exception):
            raise reply
        status, data = reply
        req = httpx.Request(method, url)
        return (httpx.Response(status, content=data, request=req) if isinstance(data, bytes)
                else httpx.Response(status, json=data, request=req))

    monkeypatch.setattr(httpx.Client, "request", request)
    return seen


def route_reply(points, *, encoded=False, distance=1360.4, milliseconds=305200):
    return 200, {"code": "OK", "paths": [{
        "distance": distance, "time": milliseconds, "points_encoded": encoded, "points": points,
    }]}


@pytest.mark.parametrize("car_points", [
    [[lat, lng] for lng, lat in CAR_LINE],
    {"type": "LineString", "coordinates": CAR_LINE},
])
def test_route_profiles_use_the_same_api_with_distinct_vehicle_params(monkeypatch, caplog, car_points):
    caplog.set_level(logging.DEBUG)
    seen = wire(monkeypatch, {
        "car": route_reply(car_points),
        "motorcycle": route_reply(BIKE_POLYLINE5, encoded=True, distance=1217, milliseconds=242600),
    })
    car = providers.route(PICKUP, DROPOFF, "LIVE", "DRIVE")
    bike = providers.route(PICKUP, DROPOFF, "LIVE", "TWO_WHEELER")
    for result, travel_mode, vehicle, distance, duration, coordinates in (
        (car, "DRIVE", "car", 1361, 306, CAR_LINE),
        (bike, "TWO_WHEELER", "motorcycle", 1217, 243, BIKE_LINE),
    ):
        assert result.metrics.model_dump() == {
            "provider": "VIETMAP", "travel_mode": travel_mode, "distance_m": distance, "duration_s": duration,
        }
        assert result.profile == f"vietmap/{vehicle}"
        assert result.geometry == {"type": "LineString", "coordinates": coordinates}
        validator({"$ref": "#/components/schemas/RouteMetrics"}).validate(result.metrics.model_dump())
    assert seen == [
        {"point": ["21.024500,105.841200", "21.012900,105.843600"],
         "vehicle": vehicle, "points_encoded": "true", "apikey": TOKEN}
        for vehicle in ("car", "motorcycle")
    ]
    assert TOKEN not in caplog.text and "maps.vietmap.vn" not in caplog.text


@pytest.mark.parametrize(("reply", "status", "code", "retryable"), [
    ((401, {"messages": TOKEN}), 503, "PROVIDER_REQUEST_DENIED", False),
    ((423, {"messages": TOKEN}), 503, "PROVIDER_ACCESS_LIMITED", False),
    ((429, {"messages": TOKEN}), 503, "PROVIDER_QUOTA_EXCEEDED", True),
    ((200, {"code": "OVER_DAILY_LIMIT"}), 503, "PROVIDER_QUOTA_EXCEEDED", False),
    ((423, {"code": "OVER_DAILY_LIMIT"}), 503, "PROVIDER_QUOTA_EXCEEDED", False),
    ((429, {"code": "OVER_DAILY_LIMIT"}), 503, "PROVIDER_QUOTA_EXCEEDED", False),
    ((200, {"code": "ZERO_RESULTS", "paths": []}), 422, "NO_ROUTE", False),
    ((404, {"code": "ZERO_RESULTS"}), 422, "NO_ROUTE", False),
    ((200, {"code": "OK", "paths": []}), 422, "NO_ROUTE", False),
    ((200, {"code": "INVALID_REQUEST"}), 503, "PROVIDER_UNAVAILABLE", True),
    ((503, {"code": "ZERO_RESULTS"}), 503, "PROVIDER_UNAVAILABLE", True),
    (route_reply([[21.02, 105.84]]), 503, "PROVIDER_UNAVAILABLE", True),
    (httpx.ReadTimeout("slow"), 503, "PROVIDER_TIMEOUT", True),
])
def test_one_profile_error_is_classified_and_never_uses_the_other_route(monkeypatch, reply, status, code, retryable):
    seen = wire(monkeypatch, {"motorcycle": reply, "car": route_reply([[lat, lng] for lng, lat in CAR_LINE])})
    with pytest.raises(GsmError) as error:
        providers.route(PICKUP, DROPOFF, "LIVE", "TWO_WHEELER")
    assert (error.value.status, error.value.data["code"], error.value.data["retryable"]) == (status, code, retryable)
    assert TOKEN not in str(error.value.data)
    assert [call["vehicle"] for call in seen] == ["motorcycle"]
    assert providers.route(PICKUP, DROPOFF, "LIVE", "DRIVE").profile == "vietmap/car"


def test_missing_configuration_and_outside_bounds_send_nothing(monkeypatch):
    monkeypatch.setattr(get_settings(), "gsm_service_region", "HANOI")
    seen = wire(monkeypatch, {})
    far = {"display_address": "Phnom Penh", "location": {"lat": 11.56, "lng": 104.93}}
    with pytest.raises(GsmError) as error:
        providers.route(PICKUP, far, "LIVE", "DRIVE")
    assert error.value.data["code"] == "OUTSIDE_SERVICE_AREA"

    monkeypatch.setattr(get_settings(), "vietmap_api_key", SecretStr(""))
    for mode in ("DRIVE", "TWO_WHEELER"):
        with pytest.raises(GsmError) as error:
            providers.route(PICKUP, DROPOFF, "LIVE", mode)
        assert error.value.data["code"] == "PROVIDER_NOT_CONFIGURED"
        assert not error.value.data["retryable"]
    assert seen == []


@pytest.mark.parametrize("reply", [
    (200, b'{"code":"OK","paths":[{"distance":NaN,"time":1000,"points_encoded":true,"points":"cji_Cob_eSja@wVbe@vG"}]}'),
    route_reply(BIKE_POLYLINE5, encoded=True, distance=-1),
    route_reply(BIKE_POLYLINE5, encoded=True, distance="far"),
    route_reply(BIKE_POLYLINE5, encoded=True, milliseconds=True),
    route_reply(BIKE_POLYLINE5, encoded=True, milliseconds=-1),
    route_reply(BIKE_POLYLINE5, encoded=True, milliseconds=0),
    route_reply("", encoded=True),
    route_reply({"type": "LineString", "coordinates": [[105.85], [105.86, 21.04]]}),
    (200, b"invalid JSON"),
])
def test_malformed_route_is_unavailable(monkeypatch, reply):
    wire(monkeypatch, {"motorcycle": reply})
    with pytest.raises(GsmError) as error:
        providers.route(PICKUP, DROPOFF, "LIVE", "TWO_WHEELER")
    assert (error.value.status, error.value.data["code"]) == (503, "PROVIDER_UNAVAILABLE")


def test_legacy_provider_settings_use_vietmap(monkeypatch):
    from src.config import Settings

    monkeypatch.setenv("GSM_MAP_PROVIDER", "GOOGLE")
    with pytest.warns(UserWarning, match="using VIETMAP"):
        assert Settings(_env_file=None).gsm_map_provider == "VIETMAP"


@pytest.mark.parametrize("provider", ["MAPBOX_VALHALLA", "VIETMAP_VALHALLA"])
def test_retired_map_runtime_values_are_rejected(monkeypatch, provider):
    from pydantic import ValidationError

    from src.config import Settings

    monkeypatch.setenv("GSM_MAP_PROVIDER", provider)
    with pytest.raises(ValidationError, match="gsm_map_provider"):
        Settings(_env_file=None)


def test_rank_keeps_house_and_alley_numbers_and_spoken_locality(monkeypatch):
    query = "số 12/4 ngõ 7 Nguyễn Tuân, Thanh Xuân, Hà Nội"
    address = "12/4 ngõ 7 Nguyễn Tuân"
    scope = [{"name": "Thanh Xuân"}, {"full_name": "Hà Nội"}]
    rows = [
        {"ref_id": "auto:near", "name": "12/5 ngõ 7 Nguyễn Tuân", "display": "12/5 ngõ 7 Nguyễn Tuân"},
        {"ref_id": "auto:alley", "name": "12/4 ngõ 8 Nguyễn Tuân", "display": "12/4 ngõ 8 Nguyễn Tuân"},
        {"ref_id": "auto:outside", "name": address, "display": address, "boundaries": [{"name": "Hà Nam"}]},
        {"ref_id": "auto:" + "x" * 500, "name": "Địa chỉ mới", "display": f"{address}, Hà Nội",
         "data_old": {"name": address, "boundaries": scope}},
    ]
    calls = []

    def get(endpoint, params):
        calls.append((endpoint, dict(params)))
        if endpoint == "autocomplete":
            return rows
        assert params["refid"] == rows[-1]["ref_id"]
        return {"display": f"{address}, Hà Nội", "boundaries": scope, "lat": 21.02, "lng": 105.84}

    monkeypatch.setattr(vietmap, "_get", get)
    focus = {"lat": 21.0245, "lng": 105.8412}
    preview = vietmap.suggest(query, focus=focus, require_relevance=True)
    assert [p["ref"] for p in preview] == [rows[-1]["ref_id"]]
    assert calls == [("autocomplete", {"text": query, "display_type": 5})]
    result = vietmap.resolve(preview[0]["ref"], query)
    assert result["place_ref"] == preview[0]["place_ref"] and len(result["place_ref"]) < 250
    assert result["location"] == {"lat": 21.02, "lng": 105.84}


@pytest.mark.parametrize("query,place,verified", [
    ("02 Lê Văn Thêm", "2 Lê Văn Thêm, Hà Nội", True),
    ("02 Le Van Them", "2A Lê Văn Thêm, Hà Nội", False),
    ("02 Lê Văn Thêm", "Lê Văn Thêm, Hà Nội", False),
    ("02 Lê Văn Thêm", "02 Nguyễn Tuân, Hà Nội", False),
    ("12/4 ngõ 7 Nguyễn Tuân", "12/4 ngõ 8 Nguyễn Tuân, Hà Nội", False),
    ("12/4 ngõ 7 Nguyễn Tuân", "12 4 ngõ 7 Nguyễn Tuân, Hà Nội", False),
    ("02 Lê Văn Thêm, Hà Nội", "2 Lê Văn Thêm, Đà Nẵng", False),
])
def test_place_rechecks_house_number_street_and_locality(monkeypatch, query, place, verified):
    monkeypatch.setattr(vietmap, "_get", lambda *_: {"display": place, "lat": 21.02, "lng": 105.84})
    if verified:
        assert vietmap.resolve("fixture", query)["display_address"] == place
    else:
        with pytest.raises(GsmError, match="could not be verified"):
            vietmap.resolve("fixture", query)


def test_numbered_manual_and_voice_search_accept_structured_vietmap_locality(monkeypatch):
    place = {"name": "2 Lê Văn Thiêm", "hs_num": "2", "street": "Lê Văn Thiêm", "city": "Thành phố Hà Nội",
             "display": "2 Lê Văn Thiêm, Phường Thanh Xuân, Thành phố Hà Nội", "lat": 21.02, "lng": 105.84}
    monkeypatch.setattr(vietmap, "_get", lambda endpoint, _: [{**place, "ref_id": "fixture"}] if endpoint == "autocomplete" else place)
    query = "02 Lê Văn Thiêm, Hà Nội"
    assert vietmap.suggest(query, require_relevance=True)[0]["ref"] == "fixture"
    assert vietmap.search(query)[0]["display_address"] == place["display"]
    assert vietmap.search(query, require_relevance=True)[0]["display_address"] == place["display"]


def test_voice_matches_poi_with_appended_street_but_excludes_similar_business(monkeypatch):
    poi = "Bảo Tàng Phụ Nữ Việt Nam"
    rows = [
        {"ref_id": "auto:near", "name": f"{poi} Souvenir Shop", "display": f"{poi} Souvenir Shop, Hà Nội"},
        {"ref_id": "auto:exact", "name": f"{poi} Phố Lý Thường Kiệt",
         "display": f"{poi} Phố Lý Thường Kiệt, Thành phố Hà Nội"},
    ]
    for row in rows:
        row["boundaries"] = [{"name": "Hà Nội", "full_name": "Thành phố Hà Nội"}]
    monkeypatch.setattr(vietmap, "_get", lambda endpoint, params: rows)
    assert [item["ref"] for item in vietmap.suggest(poi + ", Hà Nội", require_relevance=True)] == ["auto:exact"]


def test_address_label_is_requalified_if_a_retained_pin_changes_relative_position():
    name = "Nhà Hát Lớn Hà Nội, Thành phố Hà Nội"
    new = {"label": name, "address": {"display_address": name, "location": {"lat": 21.02, "lng": 105.86}}}
    retained = {"label": f"{name} — ghim phía đông",
                "address": {"display_address": name, "location": {"lat": 21.02, "lng": 105.85}}}
    distinct = distinguish_candidate_labels([new, retained])
    assert [item["label"] for item in distinct] == [f"{name} — ghim phía đông", f"{name} — ghim phía tây"]
    assert distinguish_candidate_labels(distinct) == distinct
    assert distinguish_candidate_labels([distinct[1]]) == [distinct[1]]


def test_soft_focus_preserves_named_locality_and_fills_a_sparse_shortlist(monkeypatch):
    focus = {"lat": 21.02, "lng": 105.95}
    nearby = {"ref_id": "auto:nearby", "name": "Bệnh viện Đa khoa", "display": "Bệnh viện Đa khoa, Gia Lâm, Hà Nội"}
    far = {"ref_id": "auto:far", "city": "Thành phố Hồ Chí Minh", "district": "Thủ Đức",
           "name": "Bệnh viện Đa khoa", "display": "Bệnh viện Đa khoa, Thủ Đức, Thành phố Hồ Chí Minh"}
    calls = []

    def get(endpoint, params):
        assert endpoint == "autocomplete"
        calls.append(params.get("focus"))
        return [nearby] if params.get("focus") else [far, nearby]

    monkeypatch.setattr(vietmap, "_get", get)
    generic = vietmap.suggest("bệnh viện đa khoa", focus=focus)
    assert [item["ref"] for item in generic] == [nearby["ref_id"], far["ref_id"]]
    explicit = vietmap.suggest("bệnh viện đa khoa Thủ Đức", focus=focus, require_relevance=True)
    assert [item["ref"] for item in explicit] == [far["ref_id"]]
    unscoped = vietmap.suggest("bệnh viện đa khoa")
    assert [item["ref"] for item in unscoped] == [far["ref_id"], nearby["ref_id"]]
    assert calls == ["21.020000,105.950000", None, "21.020000,105.950000", None, None]


def test_roundtrips_opaque_autocomplete_reference(monkeypatch):
    ref = "vm:synthetic-place"
    label = "Bảo tàng Lịch sử Quốc gia, Hà Nội"
    calls = []

    def get(endpoint, params):
        calls.append((endpoint, params))
        if endpoint == "autocomplete":
            return [{"ref_id": ref, "display": label}]
        return {"display": label, "lat": 21.02, "lng": 105.85}

    monkeypatch.setattr(vietmap, "_get", get)
    [choice] = vietmap.suggest(label)
    address = vietmap.resolve(choice["ref"])
    assert address["display_address"] == label
    assert calls[-1] == ("place", {"refid": ref})
    assert address["place_ref"] == choice["place_ref"] != ref


def test_my_dinh_station_labels_keep_place_identity_and_street(monkeypatch):
    locality = "Phường Từ Liêm, Thành phố Hà Nội"
    names = ["Bến Xe Mỹ Đình Mỹ Đình 2 Nam", "Bên Xe Mỹ Đình Đường Mỹ Đình", "Bến Xe Mỹ Đình Xã",
             "Taxi Bến Xe Khách Mỹ Đình Đường Mỹ Đình"]
    records = {str(i): dict(name=name, display=f"{name}, {locality}", lat=21.028 + i / 1000, lng=105.78)
               for i, name in enumerate(names)}
    monkeypatch.setattr(vietmap, "_get", lambda _, params: records[params["refid"]])
    addresses = [vietmap.resolve(ref) for ref in records]
    assert [a["display_address"] for a in addresses] == [
        "Bến xe Mỹ Đình, phường Từ Liêm, Hà Nội", "Bến xe Mỹ Đình, đường Mỹ Đình, phường Từ Liêm, Hà Nội",
        "Bến xe Mỹ Đình, phường Từ Liêm, Hà Nội", records["3"]["display"],
    ]
    assert [a["place_ref"] for a in addresses] == [vietmap.place_ref(ref) for ref in records]
    pins = distinguish_candidate_labels([{"address": a, "label": a["display_address"]} for a in addresses])
    assert pins[0]["label"].endswith("ghim phía nam") and pins[2]["label"].endswith("ghim phía bắc")


def test_national_defaults_and_existing_pilot_bounds(monkeypatch):
    from src.config import HANOI_PILOT_BOUNDS, Settings

    for key in ("GSM_SERVICE_REGION", "GSM_SERVICE_BOUNDS"):
        monkeypatch.delenv(key, raising=False)
    national = Settings(_env_file=None)
    assert (national.gsm_service_region, national.gsm_service_bounds) == ("VIETNAM", HANOI_PILOT_BOUNDS)
    assert national.catalog_region == "VIETNAM"
    pilot = Settings(_env_file=None, gsm_service_region="HANOI")
    assert pilot.gsm_service_bounds == HANOI_PILOT_BOUNDS
    custom = Settings(_env_file=None, gsm_service_region="CENTRAL", gsm_service_bounds=(107, 15, 109, 17))
    assert custom.catalog_region == "CENTRAL"
    assert custom.gsm_service_bounds == (107, 15, 109, 17)


@pytest.mark.parametrize(("lat", "lng", "inside"), [
    (10.77252, 106.69802, True), (16.047, 108.219, True), (21.0251, 105.8412, True),
    (10.217, 103.96, True),  # Phú Quốc
    (11.56, 104.93, False), (17.97, 102.63, False), (21.028, 108.3, False),
])
def test_country_land_boundary(monkeypatch, lat, lng, inside):
    from src.config import VIETNAM_BOUNDS

    monkeypatch.setattr(get_settings(), "gsm_service_bounds", VIETNAM_BOUNDS)
    assert providers.in_bounds({"lat": lat, "lng": lng}) is inside


def test_qualified_search_checks_autocomplete_and_place_independently(monkeypatch):
    from src.config import VIETNAM_BOUNDS

    monkeypatch.setattr(get_settings(), "gsm_service_bounds", VIETNAM_BOUNDS)
    rows = [
        {"ref_id": ref, "name": "Chợ Bến Thành", "display": "Chợ Bến Thành, " + city}
        for ref, city in [("wrong-city", "Hà Nội"), ("stale-city", "Hồ Chí Minh"), ("right", "Hồ Chí Minh")]
    ]

    def get(endpoint, params):
        if endpoint == "autocomplete":
            assert "focus" not in params
            return rows
        city = "Thành phố Hồ Chí Minh" if params["refid"] == "right" else "Thành phố Hà Nội"
        return {"display": f"Chợ Bến Thành, {city}", "city": city, "lat": 10.77252, "lng": 106.69802}

    monkeypatch.setattr(vietmap, "_get", get)
    query = "Chợ Bến Thành, TP.HCM"
    assert [p["ref"] for p in vietmap.suggest(query, focus=PICKUP["location"])] == ["stale-city", "right"]
    result, = vietmap.search(query, require_relevance=True)
    assert result["display_address"].endswith("Thành phố Hồ Chí Minh")
    with pytest.raises(GsmError) as error:
        vietmap.resolve("stale-city", query)
    assert error.value.data["code"] == "CANDIDATE_INVALID"
    for foreign in ("Chợ Bến Thành ở Paris", "Chợ Bến Thành Paris", "Chợ Bến Thành, Paris, Việt Nam"):
        assert vietmap.search(foreign) == []


def test_hanoi_only_deployment_rejects_hcmc_and_reverse_skips_foreign_pin(monkeypatch):
    from src.config import HANOI_PILOT_BOUNDS, VIETNAM_BOUNDS

    point = {"lat": 10.77252, "lng": 106.69802}
    calls = []

    def get(endpoint, params):
        calls.append(endpoint)
        return {"display": "Chợ Bến Thành, Thành phố Hồ Chí Minh", **point}

    monkeypatch.setattr(vietmap, "_get", get)
    monkeypatch.setattr(get_settings(), "gsm_service_region", "HANOI")
    monkeypatch.setattr(get_settings(), "gsm_service_bounds", HANOI_PILOT_BOUNDS)
    with pytest.raises(GsmError) as error:
        vietmap.resolve("ref", "Chợ Bến Thành, TP.HCM")
    assert error.value.data["code"] == "OUTSIDE_SERVICE_AREA"
    monkeypatch.setattr(get_settings(), "gsm_service_region", "VIETNAM")
    monkeypatch.setattr(get_settings(), "gsm_service_bounds", VIETNAM_BOUNDS)
    with pytest.raises(GsmError) as error:
        providers.reverse({"lat": 11.56, "lng": 104.93})
    assert error.value.data["code"] == "OUTSIDE_VIETNAM"
    assert calls == ["place"]


def test_city_detail_is_not_satisfied_by_a_street_name(monkeypatch):
    rows = [{"ref_id": "wrong", "name": "Bảo tàng", "city": "Đà Nẵng", "street": "Đường Hồ Chí Minh",
             "display": "Bảo tàng, Đường Hồ Chí Minh, Đà Nẵng"}]
    monkeypatch.setattr(vietmap, "_get", lambda *_: rows)
    assert vietmap.suggest("Bảo tàng, TP HCM") == []
    rows[0].update(name="42 Phố Huế", display="42 Phố Huế, Hà Nội", city="Hà Nội")
    assert len(vietmap.suggest("42 Phố Huế")) == 1


def test_legacy_env_override_survives_until_operator_switches_both_values(tmp_path, monkeypatch):
    from src.config import HANOI_PILOT_BOUNDS, VIETNAM_BOUNDS, Settings

    for key in ("GSM_SERVICE_REGION", "GSM_SERVICE_BOUNDS"):
        monkeypatch.delenv(key, raising=False)
    env = tmp_path / ".env"
    env.write_text("GSM_SERVICE_REGION=HANOI\nGSM_SERVICE_BOUNDS=[105.65,20.85,106.05,21.23]\n")
    assert Settings(_env_file=env).gsm_service_region == "HANOI"
    monkeypatch.setenv("GSM_SERVICE_REGION", "VIETNAM")
    assert Settings(_env_file=env).gsm_service_bounds == HANOI_PILOT_BOUNDS
    monkeypatch.setenv("GSM_SERVICE_BOUNDS", "[102,8,118,24]")
    assert Settings(_env_file=env).gsm_service_bounds == VIETNAM_BOUNDS


def test_foreign_record_metadata_overrules_a_domestic_looking_name_or_pin(monkeypatch):
    point = {"lat": 21.03, "lng": 105.85}
    row = {"ref_id": "foreign", "display": "Chợ Bến Thành", "country_code": "KH", **point}
    monkeypatch.setattr(vietmap, "_get", lambda endpoint, _: row if endpoint == "place" else [row])
    assert not vietmap.suggest("Chợ Bến Thành")
    assert not vietmap.reverse(point)
    with pytest.raises(GsmError) as error:
        vietmap.resolve("foreign", "Chợ Bến Thành")
    assert error.value.data["code"] == "OUTSIDE_SERVICE_AREA"


@pytest.mark.parametrize("query", [
    "Số 2, ngõ 3 Phố Huế",
    "Số 2 tại ngõ 3 Phố Huế",
    "2 ngõ 3, Huế, Hà Nội",
    "Số 2 ở ngõ 3 Phố Huế",
    "2 ngõ 3, Phố Huế, Hà Nội",
    "2 Ngõ 3 Phố Huế, quận Hai Bà Trưng",
    "2 Ngõ 3 Phố Huế quận Hai Bà Trưng, Hà Nội",
])
def test_numbered_subaddress_preserves_alley_street_and_old_district(monkeypatch, query):
    good = {"name": "2 Ngõ 3 Phố Huế", "city": "Hà Nội",
            "district": "Hai Bà Trưng", "boundaries": [{"type": 1, "name": "Hai Bà Trưng"}]}
    records = {ref: {**good, "name": name, "display": name + ", Hà Nội", "ref_id": ref}
               for ref, name in [("near", "2 Phố Huế"), ("wrong", "2 Ngõ 4 Phố Huế"),
                                 ("wrong-street", "2 Ngõ 3 Phố Hàng Bài"), ("exact", good["name"])]}

    def get(endpoint, params):
        if endpoint == "autocomplete":
            return list(records.values())
        return {**records[params["refid"]], "lat": 21.017, "lng": 105.852}

    monkeypatch.setattr(vietmap, "_get", get)
    for strict in (False, True):
        assert [s["ref"] for s in vietmap.suggest(query, require_relevance=strict)] == ["exact"]
        result, = vietmap.search(query, require_relevance=strict)
        assert result["place_ref"] == vietmap.place_ref("exact")
    with pytest.raises(GsmError):
        vietmap.resolve("near", query)


@pytest.mark.parametrize(("lng", "lat", "inside"), [
    (106.608, 8.683, True), (106.628, 8.730, True),  # Côn Đảo centre and airport
    (108.94, 10.52, True), (106.986, 20.92, True),  # Phú Quý and Tuần Châu
    (103.965, 22.515, False), (107.970, 21.548, False),  # Hekou and Dongxing, China
    (103.955, 22.510, True),  # Duyên Hải, Lào Cai, Vietnamese side of the river
])
def test_island_and_border_coordinates(monkeypatch, lng, lat, inside):
    from src.config import VIETNAM_BOUNDS

    monkeypatch.setattr(get_settings(), "gsm_service_bounds", VIETNAM_BOUNDS)
    assert providers.in_bounds({"lng": lng, "lat": lat}) is inside


def test_old_district_issues_matching_place_format_and_rejects_different_district(monkeypatch):
    requests = []

    def send(method, url, *, params):
        requests.append((url, params.get("display_type")))
        row = {"display": "Chợ Bến Thành, Quận 1, Thành phố Hồ Chí Minh",
               "name": "Chợ Bến Thành", "ref_id": "old-ref", "district": "Quận 1", "city": "Hồ Chí Minh"}
        payload = [row] if "autocomplete" in url else dict(row, district="Quận 3", display="Chợ Bến Thành, Quận 3",
                                                          lat=10.77, lng=106.7)
        return httpx.Response(200, json=payload)

    monkeypatch.setattr(vietmap, "private_request", send)
    for query in ("Chợ Bến Thành tại quận 1", "Chợ Bến Thành, Q.1"):
        requests.clear()
        assert vietmap.search(query) == []
        assert [mode for _, mode in requests] == [6, None]
