from datetime import UTC, datetime, timedelta
from unittest.mock import Mock

import pytest

from src.gsm import bookings, quotes
from src.gsm.voice_text import (
    booking_summary_for_speech,
    short_place_labels,
    short_route_labels,
    spoken_fare_approx,
    spoken_fare_kind,
    spoken_fare_vnd,
    spoken_route_labels,
    spoken_vehicle,
)


@pytest.mark.parametrize(('amount', 'words'), [
    (0, 'không đồng'),
    (25, 'hai mươi lăm đồng'),
    (10_200, 'mười nghìn hai trăm đồng'),
    (56_500, 'năm mươi sáu nghìn năm trăm đồng'),
    (101_005, 'một trăm lẻ một nghìn không trăm lẻ năm đồng'),
    (1_021_500, 'một triệu không trăm hai mươi mốt nghìn năm trăm đồng'),
    (1_000_000_000_000, 'một nghìn tỷ đồng'),
])
def test_spoken_fare_preserves_the_exact_integer(amount, words):
    assert spoken_fare_vnd(amount) == words


def test_confirmation_speech_keeps_distinct_places_rider_category_and_final_fare():
    quote = {
        'pickup': {'display_address': 'Cổng A, 16 phố Tràng Tiền, Hà Nội'},
        'dropoff': {'display_address': 'Cổng A, 1 phố Lê Thánh Tông, Hà Nội'},
        'booking_for': 'OTHER',
    }
    option = {'vehicle_category': 'MOTORBIKE', 'fare_basis': 'PROJECT_DEMO', 'fare_vnd': 10_000,
              'display_name': 'Catalog label changed after the legacy quote'}
    # Same place name at both ends: speech adds the next address part, drops the shared city,
    # and keeps the exact fare for consent.
    expected = ('Bác đặt hộ chuyến xe máy từ Cổng A, 16 phố Tràng Tiền đến Cổng A, '
                '1 phố Lê Thánh Tông, tổng cước là mười nghìn hai trăm đồng.')
    assert booking_summary_for_speech(quote, option, 10_200) == expected
    assert spoken_fare_kind('PUBLIC_REFERENCE_ESTIMATE') == 'giá tham khảo'
    assert spoken_vehicle('MOTORBIKE', 'Xe may') == 'xe máy'
    assert spoken_vehicle('CAR', 'Ô tô Tiết kiệm (CAR)') == 'Ô tô Tiết kiệm'
    assert spoken_vehicle('CAR', 'Tiết kiệm') != spoken_vehicle('CAR', 'Cao cấp')


@pytest.mark.parametrize(("booking_for", "source", "spoken"), [
    ("SELF", "DEVICE_LOCATION", "Vị trí hiện tại"),
    ("SELF", "TEXT_SEARCH", "22 Phố Huế"),
    ("SELF", "REBOOK", "22 Phố Huế"),
    ("OTHER", "DEVICE_LOCATION", "22 Phố Huế"),
])
def test_confirmation_uses_device_name_only_for_this_riders_pickup(booking_for, source, spoken):
    quote = {
        "pickup": {"display_address": "22 Phố Huế", "source": source},
        "dropoff": {"display_address": "Ga Hà Nội", "source": "TEXT_SEARCH"},
        "booking_for": booking_for,
    }
    option = {"vehicle_category": "MOTORBIKE", "fare_basis": "PROJECT_DEMO"}
    assert f"từ {spoken} đến Ga Hà Nội," in booking_summary_for_speech(quote, option, 10_200)
    assert quote["pickup"]["display_address"] == "22 Phố Huế"


def test_existing_seeded_car_label_is_readable_in_quote_and_confirmation(monkeypatch):
    quote = {
        'id': 'quote', 'call_session_id': 'call', 'context_revision': 1, 'status': 'READY',
        'pickup': {'display_address': 'Hồ Hoàn Kiếm'}, 'dropoff': {'display_address': 'Ga Hà Nội'},
        'distance_m': 1000, 'duration_s': 120, 'booking_for': 'SELF', 'availability': None,
        'created_at': datetime.now(UTC), 'expires_at': datetime.now(UTC) + timedelta(minutes=5),
    }
    snapshot = {'service_name': 'Eco 4 cho'}
    option = {'vehicle_category': 'CAR', 'fare_basis': 'PROJECT_DEMO', 'fare_vnd': 20_000,
              'display_name': 'Eco 4 cho', 'fare_breakdown': snapshot}
    db = Mock()
    db.execute.return_value.fetchall.return_value = [
        {'option_id': 'option', 'vehicle_category': 'CAR', 'service_name': 'Tên dịch vụ sau khi đổi',
         'fare_breakdown': snapshot},
    ]

    assert quotes._quote_data(db, quote)['options'][0]['service_name'] == 'Ô tô 4 chỗ Eco'
    assert 'Ô tô 4 chỗ Eco' in bookings._summary(quote, option)
    assert 'Ô tô 4 chỗ Eco' in booking_summary_for_speech(quote, option, 20_000)
    assert snapshot['service_name'] == 'Eco 4 cho'
    assert spoken_vehicle('CAR', 'O to 4 cho') == 'Ô tô 4 chỗ'
    assert spoken_vehicle('CAR', 'Tiết kiệm 7 chỗ') == 'ô tô, dịch vụ Tiết kiệm 7 chỗ'

    monkeypatch.setattr(bookings, '_option', lambda *_: {
        **option, 'pricing_policy_version': 'v1', 'route_metrics': {},
    })
    confirmation = {
        'id': 'confirmation', 'call_session_id': 'call', 'quote_id': 'quote', 'selected_option_id': 'option',
        'context_revision': 1, 'status': 'PENDING', 'amount_vnd': 20_000,
        'expires_at': quote['expires_at'], 'summary_hash': 'original-hash', 'summary_text': 'Eco 4 cho',
    }
    existing = bookings._confirmation_data(db, confirmation, quote)
    assert existing['summary_text'] == 'Eco 4 cho'
    assert existing['summary_hash'] == 'original-hash'


def test_distinct_landmarks_are_read_by_name_with_the_exact_reference_fare():
    quote = {
        'pickup': {'display_address': 'Hồ Hoàn Kiếm, Phường Hàng Trống, Hà Nội, 11000, Việt Nam'},
        'dropoff': {'display_address': 'Nhà hát Lớn, 1 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội, 11000, Việt Nam'},
        'booking_for': 'SELF',
    }
    option = {'vehicle_category': 'MOTORBIKE', 'fare_basis': 'PUBLIC_REFERENCE_ESTIMATE'}
    assert booking_summary_for_speech(quote, option, 10_200) == (
        'Bác đi xe máy từ Hồ Hoàn Kiếm đến Nhà hát Lớn, giá tham khảo là mười nghìn hai trăm đồng.'
    )


def test_distinct_landmarks_keep_both_localities_in_the_same_city():
    assert spoken_route_labels(
        'Hồ Hoàn Kiếm, Phường Hàng Trống, Hà Nội, 11000, Việt Nam',
        'Nhà hát Lớn, 1 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội, 11000, Việt Nam',
    ) == ('Hồ Hoàn Kiếm, Phường Hàng Trống, Hà Nội', 'Nhà hát Lớn, 1 Tràng Tiền, Quận Hoàn Kiếm, Hà Nội')


def test_shared_landmark_name_keeps_gates_and_locality():
    assert spoken_route_labels(
        'Nhà hát Lớn, Cổng A, Hà Nội, 11000, Việt Nam',
        'Nhà hát Lớn, Cổng B, Hà Nội, 11000, Việt Nam',
    ) == ('Nhà hát Lớn, Cổng A, Hà Nội', 'Nhà hát Lớn, Cổng B, Hà Nội')
    assert spoken_route_labels(
        '85 Tràng Tiền, Hà Nội, 11000, Việt Nam',
        '12345 phố Lê Thái Tổ, Hà Nội, 11000, Việt Nam',
    ) == ('85 Tràng Tiền, Hà Nội', '12345 phố Lê Thái Tổ, Hà Nội')
    assert spoken_route_labels('Tòa nhà A, 12345, Việt Nam', 'Tòa nhà A, 12346, Việt Nam') == (
        'Tòa nhà A, 12345', 'Tòa nhà A, 12346',
    )


@pytest.mark.parametrize(('amount', 'words'), [
    (999, 'chín trăm chín mươi chín đồng'),
    (220_499, 'hai trăm hai mươi nghìn đồng'),
    (220_500, 'hai trăm hai mươi mốt nghìn đồng'),
    (333_252, 'ba trăm ba mươi ba nghìn đồng'),
])
def test_compared_fares_are_rounded_to_the_thousand(amount, words):
    assert spoken_fare_approx(amount) == words


def test_list_names_drop_ward_and_city_unless_needed_to_tell_places_apart():
    assert short_place_labels([
        'Ga Hà Nội Đống Đa Hà Nội, Phường Văn Miếu-Quốc Tử Giám, Thành phố Hà Nội',
        'Ga Hà Nội 120 Lê Duẩn Hoàn Kiếm Hà Nội, Phường Văn Miếu-Quốc Tử Giám, Thành phố Hà Nội',
    ]) == ['Ga Hà Nội Đống Đa', 'Ga Hà Nội 120 Lê Duẩn Hoàn Kiếm']
    # Same name: add the next address part, not the whole address.
    assert short_place_labels([
        'Vincom, 191 Bà Triệu, Phường Lê Đại Hành, Hà Nội',
        'Vincom, 2 Phạm Ngọc Thạch, Phường Kim Liên, Hà Nội',
    ]) == ['Vincom, 191 Bà Triệu', 'Vincom, 2 Phạm Ngọc Thạch']


def test_identical_pins_are_told_apart_by_their_qualifier_only():
    assert short_place_labels([
        'Sân Bay Quốc Tế Nội Bài, Xã Nội Bài, Thành phố Hà Nội — ghim A',
        'Sân Bay Quốc Tế Nội Bài, Xã Nội Bài, Thành phố Hà Nội — ghim B',
        'Sân Bay Nội Bài Nhà Ga T2, Xã Nội Bài, Thành phố Hà Nội',
    ]) == ['Sân Bay Quốc Tế Nội Bài, ghim A', 'Sân Bay Quốc Tế Nội Bài, ghim B', 'Sân Bay Nội Bài Nhà Ga T2']
    # A chosen pin keeps its qualifier even when it is read alone.
    assert short_place_labels(['Sân Bay Nội Bài, Thành phố Hà Nội — ghim phía nam']) == [
        'Sân Bay Nội Bài, ghim phía nam',
    ]


def test_long_provider_names_are_cut_at_a_word():
    name = 'Trung tâm Thương mại và Dịch vụ Tổng hợp Phố Cổ Hoàn Kiếm Nam'
    [spoken] = short_place_labels([f'{name}, Phường Hàng Trống, Thành phố Hà Nội'])
    assert len(spoken) <= 45 and name.startswith(spoken) and not spoken.endswith(' ')


def test_provider_noise_is_dropped_from_spoken_names_only_when_the_name_repeats_itself():
    ward = ', Phường Văn Miếu-Quốc Tử Giám, Thành phố Hà Nội'
    assert short_place_labels([
        'Ga Hà Nội Ga Hàng Cỏ 402ntp 120 Lê Duẩn Văn Miếu - Quốc Tử Giám Hà Nội' + ward,
    ]) == ['Ga Hà Nội Ga Hàng Cỏ 120 Lê Duẩn']
    # Names that merely contain a city or district keep it.
    assert short_place_labels([
        'Bệnh viện Hà Nội, Phường Cửa Nam, Hà Nội',
        'AEON Mall Long Biên, 27 Cổ Linh, Quận Long Biên, Hà Nội',
        'Đại học Bách Khoa Hà Nội, 1 Đại Cồ Việt, Hà Nội',
    ]) == ['Bệnh viện Hà Nội', 'AEON Mall Long Biên', 'Đại học Bách Khoa Hà Nội']


def test_route_names_keep_the_city_only_across_cities_and_fall_back_when_alike():
    assert short_route_labels(
        'Ga Hà Nội Đống Đa Hà Nội, Phường Văn Miếu-Quốc Tử Giám, Thành phố Hà Nội',
        'Sân Bay Quốc Tế Nội Bài Han, Xã Nội Bài, Thành phố Hà Nội',
    ) == ('Ga Hà Nội Đống Đa', 'Sân Bay Quốc Tế Nội Bài Han')
    assert short_route_labels(
        'Bến xe Mỹ Đình, Phường Mỹ Đình, Thành phố Hà Nội', 'Bãi Cháy, Phường Bãi Cháy, Tỉnh Quảng Ninh',
    ) == ('Bến xe Mỹ Đình, Hà Nội', 'Bãi Cháy, Quảng Ninh')
    # Nothing but a postcode differs: keep the fuller labels rather than read two identical names.
    assert short_route_labels('Tòa nhà A, 12345, Việt Nam', 'Tòa nhà A, 12346, Việt Nam') == (
        'Tòa nhà A, 12345', 'Tòa nhà A, 12346',
    )
