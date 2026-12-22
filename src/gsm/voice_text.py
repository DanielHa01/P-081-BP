"""Vietnamese speech from authoritative ride facts, independent of written consent."""

import re
from collections import defaultdict

from src.gsm.address_labels import PIN_SEPARATOR, display_address_label, normalized_label, route_display_labels

_DIGITS = ("không", "một", "hai", "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín")
_VEHICLES = {"CAR": "ô tô", "MOTORBIKE": "xe máy"}
_GENERIC_NAMES = {"ô tô", "o to", "car", "xe máy", "xe may", "motorbike"}
_TECHNICAL_SUFFIX = re.compile(r"\s*\((?:CAR|MOTORBIKE)\)$", re.IGNORECASE)
_UNACCENTED_CAR = re.compile(r"^o to\b", re.IGNORECASE)
_UNACCENTED_SEATS = re.compile(r"\b([0-9]+)\s+cho\b", re.IGNORECASE)
_LEGACY_ECO = re.compile(r"Eco\s+([0-9]+ chỗ)", re.IGNORECASE)
_POSTCODE = re.compile(r"[0-9]{5,6}")
_COUNTRIES = {"việt nam", "viet nam", "vietnam"}
_NAMED_PLACE = re.compile(
    r"(?:hồ|nhà hát|ga|sân bay|bến xe|bệnh viện|đại học|công viên|bảo tàng|chợ)\s+\S.+", re.IGNORECASE,
)
_LOCAL_ADMIN = ("quận ", "phường ", "huyện ", "xã ", "thị trấn ", "thị xã ")
_HOUSE_NUMBER = re.compile(r"(?:số\s*)?\d+[\w/-]*", re.IGNORECASE)
_SHORT_LABEL_LIMIT = 45
_JUNK_TOKEN = re.compile(r"\d+[a-zđ]{2,}")
_ADMIN_PREFIXES = ("thành phố ", "tỉnh ", "quận ", "phường ", "huyện ", "xã ", "thị trấn ", "thị xã ")


def _under_thousand(number: int, *, complete: bool) -> str:
    hundreds, rest = divmod(number, 100)
    tens, ones = divmod(rest, 10)
    parts = []
    if hundreds or complete:
        parts.append(f"{_DIGITS[hundreds]} trăm")
    if tens >= 2:
        parts.append(f"{_DIGITS[tens]} mươi")
    elif tens == 1:
        parts.append("mười")
    elif ones and parts:
        parts.append("lẻ")
    if ones:
        suffix = "mốt" if ones == 1 and tens >= 2 else "lăm" if ones == 5 and tens else _DIGITS[ones]
        parts.append(suffix)
    return " ".join(parts)


def spoken_fare_vnd(amount: int) -> str:
    """Read an exact whole-dong fare without relying on TTS number punctuation."""
    if amount == 0:
        return "không đồng"
    if not 0 < amount <= 9_223_372_036_854_775_807:
        raise ValueError("Fare outside the supported range")
    parts = []
    units = ("", "nghìn", "triệu", "tỷ", "nghìn tỷ", "triệu tỷ", "tỷ tỷ")
    for group_index, unit in reversed(tuple(enumerate(units))):
        scale = 1000 ** group_index
        group, amount = divmod(amount, scale)
        if group:
            words = _under_thousand(group, complete=bool(parts and group < 100))
            parts.append(f"{words} {unit}" if unit else words)
    return " ".join(parts) + " đồng"


def spoken_fare_kind(basis: str) -> str:
    return "giá tham khảo" if basis == "PUBLIC_REFERENCE_ESTIMATE" else "tổng cước"


def vehicle_service_label(category: str, service_name: str) -> str:
    """Correct legacy Vietnamese service labels when displaying or speaking them."""
    if category == "MOTORBIKE" and service_name.strip().casefold() == "xe may":
        return "Xe máy"
    if category != "CAR":
        return service_name
    label = _UNACCENTED_CAR.sub("Ô tô", _UNACCENTED_SEATS.sub(r"\1 chỗ", service_name.strip()))
    if eco := _LEGACY_ECO.fullmatch(label):
        return f"Ô tô {eco.group(1)} Eco"
    return label


def spoken_vehicle(category: str, service_name: str | None = None) -> str:
    """Keep separate service tiers identifiable without saying a vehicle enum."""
    vehicle = _VEHICLES.get(category)
    service = vehicle_service_label(category, _TECHNICAL_SUFFIX.sub("", (service_name or "").strip()))
    if not vehicle:
        return service if service and service.casefold() not in {"car", "motorbike"} else "phương tiện đã chọn"
    if not service or service.casefold() in _GENERIC_NAMES:
        return vehicle
    if service.casefold().startswith(vehicle):
        return service
    return f"{vehicle}, dịch vụ {service}"


def _address_parts(label: str) -> list[str]:
    parts = [text for part in label.split(",") if (text := " ".join(part.split()).rstrip(" ."))]
    while len(parts) > 1 and parts[-1].casefold() in _COUNTRIES:
        parts.pop()
    return parts


def _city(part: str) -> str | None:
    name = part.casefold()
    if name.startswith(("thành phố ", "tỉnh ")):
        return name.removeprefix("thành phố ").removeprefix("tỉnh ")
    # Hanoi is the configured MVP city. Keep unlabelled suffixes elsewhere.
    return name if name == "hà nội" else None


def spoken_pickup_label(label: str, address: dict | None, booking_for: str) -> str:
    """Name the device pickup relative to the rider only for their current ride."""
    if booking_for == "SELF" and address and address.get("source") == "DEVICE_LOCATION":
        return "Vị trí hiện tại"
    return label


def spoken_route_labels(pickup: str, dropoff: str, locations=(None, None)) -> tuple[str, str]:
    """Remove postal noise and redundant local context without merging endpoints."""
    cleaned_pickup, cleaned_dropoff = route_display_labels(pickup, dropoff, locations)
    originals = _address_parts(cleaned_pickup), _address_parts(cleaned_dropoff)
    origin, destination = (parts.copy() for parts in originals)
    for parts in (origin, destination):
        if len(parts) > 2 and _POSTCODE.fullmatch(parts[-1]) and _city(parts[-2]):
            parts.pop()
    if [part.casefold() for part in origin] == [part.casefold() for part in destination]:
        origin, destination = originals
    return ", ".join(origin), ", ".join(destination)


def _place_parts(label: str) -> tuple[list[str], str]:
    """Split a display label into spoken parts and an optional pin qualifier such as "ghim A"."""
    label = display_address_label(label)
    address, separator, qualifier = label.rpartition(PIN_SEPARATOR)
    if not (separator and qualifier.startswith(("ghim ", "kết quả "))):
        address, qualifier = label, ""
    parts = _address_parts(address)
    while len(parts) > 1 and _POSTCODE.fullmatch(parts[-1]):
        parts.pop()
    return parts, qualifier


def _admin_name(part: str) -> str:
    name = part.strip()
    for prefix in _ADMIN_PREFIXES:
        if name.casefold().startswith(prefix):
            return name[len(prefix):]
    return name


def _clean_name(name: str, context: list[str]) -> str:
    """Drop provider noise from a spoken place name; the written label keeps it.

    VietMap names can carry tokens such as "402ntp" and append the district and city to the name,
    e.g. "Ga Hà Nội 120 Lê Duẩn Hoàn Kiếm Hà Nội". A repeated phrase marks such a name; only then is
    a trailing ward or district from the address trimmed too. At least two words remain.
    """
    name = " ".join(word for word in name.split() if not _JUNK_TOKEN.fullmatch(word))
    suffixes = [words for part in context if (words := normalized_label(_admin_name(part)).split())]
    noisy = False
    while True:
        tokens = list(re.finditer(r"\w+", name))
        words = [normalized_label(token.group()) for token in tokens]
        cut = None
        # A phrase said twice ("Ga Hà Nội … Hà Nội") shows the provider appended locality words.
        for size in (3, 2):
            tail = words[-size:]
            if len(words) - size >= 2 and any(words[start:start + size] == tail for start in range(len(words) - size)):
                cut = len(words) - size
                break
        # Only then trim a trailing ward or district the address repeats; "Bệnh viện Hà Nội" stays whole.
        if cut is None and noisy:
            cut = next((len(words) - len(suffix) for suffix in suffixes
                        if len(words) - len(suffix) >= 2 and words[-len(suffix):] == suffix), None)
        if cut is None:
            return name
        noisy = True
        name = name[:tokens[cut].start()].rstrip(" -–,")


def _weak_name(part: str) -> bool:
    """A first part that names nothing on its own: a bare house number or a single word."""
    return len(part.split()) < 2 or _HOUSE_NUMBER.fullmatch(part) is not None


def _fit(text: str) -> str:
    if len(text) <= _SHORT_LABEL_LIMIT:
        return text
    head = text[:_SHORT_LABEL_LIMIT]
    return head.rpartition(",")[0] or head.rpartition(" ")[0] or head


def short_place_labels(labels: list[str]) -> list[str]:
    """Speak each place by its name, adding only the address parts needed to tell the places apart.

    The written labels stay on screen; speech drops the ward, city, postcode and country unless two
    places in the same reply would otherwise sound the same. A pin qualifier ("ghim A") already in the
    label is always kept. The city is kept only when the places are in different cities.
    """
    entries = [_place_parts(label) for label in labels]
    cities = {_city(parts[-1]) for parts, _ in entries if len(parts) > 1 and _city(parts[-1])}
    trimmed = []
    for parts, qualifier in entries:
        parts = [_clean_name(parts[0], parts[1:]), *parts[1:]]
        city = _city(parts[-1]) if len(parts) > 1 else None
        body = parts[:-1] if city else parts
        town = parts[-1].removeprefix("Thành phố ").removeprefix("Tỉnh ") if city and len(cities) > 1 else None
        trimmed.append((body, qualifier, town))
    depths = [2 if len(body) > 1 and _weak_name(body[0]) else 1 for body, _, _ in trimmed]

    def spoken(index):
        body, _, town = trimmed[index]
        return ", ".join([*(_fit(part) for part in body[:depths[index]]), *([town] if town else [])])

    while True:
        groups = defaultdict(list)
        for index in range(len(trimmed)):
            groups[normalized_label(spoken(index))].append(index)
        grown = False
        for indexes in groups.values():
            if len(indexes) < 2:
                continue
            bodies = {index: normalized_label(", ".join(trimmed[index][0])) for index in indexes}
            for index in indexes:
                # Identical full addresses cannot be told apart by more words; the pin qualifier does that.
                differs = any(bodies[other] != bodies[index] for other in indexes if other != index)
                if differs and depths[index] < len(trimmed[index][0]):
                    depths[index] += 1
                    grown = True
        if not grown:
            break
    # A pin qualifier is only ever added when places share a name, so it is always spoken.
    return [spoken(index) + (f", {trimmed[index][1]}" if trimmed[index][1] else "") for index in range(len(trimmed))]


def short_route_labels(pickup: str, dropoff: str, locations=(None, None)) -> tuple[str, str]:
    """Short spoken names for a route; fall back to the fuller labels if the short ones sound alike."""
    full = spoken_route_labels(pickup, dropoff, locations)
    short = short_place_labels(list(route_display_labels(pickup, dropoff, locations)))
    if normalized_label(short[0]) == normalized_label(short[1]):
        return full
    return short[0], short[1]


def spoken_fare_approx(amount: int) -> str:
    """A fare rounded to the nearest thousand dong, for comparing options; consent reads the exact fare."""
    if amount < 1_000:
        return spoken_fare_vnd(amount)
    return spoken_fare_vnd((amount + 500) // 1_000 * 1_000)


def booking_summary_for_speech(quote: dict, option: dict, amount_vnd: int) -> str:
    """Read the route, rider, selected vehicle/service, and exact confirmation amount."""
    origin, destination = quote["pickup"], quote["dropoff"]
    pickup, dropoff = short_route_labels(
        spoken_pickup_label(origin["display_address"], origin, quote["booking_for"]),
        destination["display_address"], (origin.get("location"), destination.get("location")),
    )
    from src.services.voice_booking import spoken_address

    spoken_address.note(origin, pickup)
    spoken_address.note(destination, dropoff)
    # The quote snapshot preserves a service name. For a legacy option without it,
    # use its stored category rather than a service label that may have changed.
    service = (option.get("fare_breakdown") or {}).get("service_name")
    vehicle = spoken_vehicle(option["vehicle_category"], service)
    fare = spoken_fare_kind(option["fare_basis"])
    ride = f"Bác đặt hộ chuyến {vehicle}" if quote["booking_for"] == "OTHER" else f"Bác đi {vehicle}"
    return f"{ride} từ {pickup} đến {dropoff}, {fare} là {spoken_fare_vnd(amount_vnd)}."
