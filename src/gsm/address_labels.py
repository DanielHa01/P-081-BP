"""Describe ambiguous map pins without changing their authoritative addresses."""

import re
from collections import defaultdict
from math import cos, radians
from unicodedata import combining, normalize

PIN_SEPARATOR = " — "
PIN_LABEL = "Vị trí đã ghim"
_OLC_CHARACTERS = "23456789CFGHJMPQRVWX"
_PLUS_CODE = re.compile(
    rf"(?<![\w+])(?:[{_OLC_CHARACTERS}]{{2}}){{1,4}}\+[{_OLC_CHARACTERS}]{{2,7}}(?![\w+])"
    rf"|(?<![\w+])(?:[{_OLC_CHARACTERS}]{{2}}0{{6}}|[{_OLC_CHARACTERS}]{{4}}0{{4}}|"
    rf"[{_OLC_CHARACTERS}]{{6}}0{{2}}|[{_OLC_CHARACTERS}]{{8}})\+(?![\w+])",
    re.IGNORECASE,
)
_COORDINATES = re.compile(
    r"(?<![\w./])(?P<first>[+-]?\d{1,3}\.\d+)\s*[,;]\s*"
    r"(?P<second>[+-]?\d{1,3}\.\d+)(?![\w/]|\.\d)",
)
_ADDRESS_INTRO = re.compile(r"(?:\b(?:tại|từ|đến|tới|ở|đón|ghim|số \d+,)|→)\s*[(\[]?$", re.IGNORECASE)
_END_OF_ADDRESS = re.compile(
    r"^\s*[)\]]?\s*(?:[.!?](?!\d)|(?:[,;]\s*)?(?:đến|tới|đón tại|trả tại|tổng cước|giá)\b|→|$)",
    re.IGNORECASE,
)
_PIN_QUALIFIER = re.compile(r"(?:ghim (?:phía (?:nam|bắc|tây|đông)|ở giữa|[a-z]|\d+)|kết quả [a-z])", re.IGNORECASE)


def _without_map_tokens(value: str, *, embedded: bool = False) -> str:
    def replacement(match: re.Match) -> str:
        if "first" in match.re.groupindex:
            low, high = sorted(abs(float(match[key])) for key in ("first", "second"))
            if low > 90 or high > 180:
                return match[0]
        elif match[0].replace("+", "").isdigit() and match[0].index("+") < 8:
            return match[0]
        if embedded and _ADDRESS_INTRO.search(match.string[:match.start()]) and _END_OF_ADDRESS.match(match.string[match.end():]):
            return PIN_LABEL
        return ""

    value = _COORDINATES.sub(replacement, value)
    value = _PLUS_CODE.sub(replacement, value)
    value = re.sub(r"\(\s*\)|\[\s*\]", "", value)
    value = re.sub(r"\s+—(?=\s*[,;.!?]|\s*$)", "", value)
    value = re.sub(r"\s+([,;.!?])", r"\1", value)
    if embedded:
        value = re.sub(r"(\b(?:tại|từ|đến|tới|ở|đón|ghim)),\s*(?=[^\W\d_])", r"\1 ", value, flags=re.IGNORECASE)
    value = re.sub(r",\s*,", ",", value)
    value = re.sub(r",(?=[^\W\d_])", ", ", value)
    return re.sub(r"[ \t]{2,}", " ", value).strip(" ,;")


def display_address_label(value: str) -> str:
    """Present a provider or stored name while preserving its underlying pin."""
    address, separator, qualifier = value.rpartition(PIN_SEPARATOR)
    if separator and _PIN_QUALIFIER.fullmatch(qualifier):
        return (_without_map_tokens(address) or PIN_LABEL) + separator + qualifier
    return _without_map_tokens(value) or PIN_LABEL


def clean_address_mentions(value: str) -> str:
    """Remove stray map tokens from assistant speech and legacy captions."""
    return _without_map_tokens(value, embedded=True) or PIN_LABEL


def normalized_label(text: str) -> str:
    folded = normalize("NFKD", text.casefold().replace("đ", "d"))
    return " ".join("".join(c if c.isalnum() else " " for c in folded if not combining(c)).split())


def distinct_verified_places(addresses: list[dict]) -> list[dict]:
    """Keep the first verified reference for an identical name and exact point."""
    places, seen = [], set()
    for address in addresses:
        point = address.get("location") or {}
        label = address.get("display_address")
        if label and point.get("lat") is not None and point.get("lng") is not None:
            identity = (normalize("NFC", label).casefold().strip(), point["lat"], point["lng"])
            if identity in seen:
                continue
            seen.add(identity)
        places.append(address)
    return places


def _pin_qualifiers(locations):
    if all(location is not None for location in locations) and len(locations) <= 3:
        latitudes = [loc["lat"] for loc in locations]
        longitudes = [loc["lng"] for loc in locations]
        lat_scale = cos(radians(sum(latitudes) / len(locations)))
        axes = [
            (max(latitudes) - min(latitudes), latitudes, "nam", "bắc"),
            ((max(longitudes) - min(longitudes)) * lat_scale, longitudes, "tây", "đông"),
        ]
        for _, positions, low, high in sorted(axes, key=lambda axis: axis[0], reverse=True):
            if len(set(positions)) == len(locations):
                descriptions = [f"ghim phía {low}", *(["ghim ở giữa"] if len(locations) == 3 else []),
                                f"ghim phía {high}"]
                return dict(zip(sorted(range(len(locations)), key=positions.__getitem__), descriptions, strict=True))
    kind = "ghim" if all(location is not None for location in locations) else "kết quả"
    return {index: f"{kind} {chr(65 + index)}" for index in range(len(locations))}


def route_display_labels(pickup: str, dropoff: str, locations=(None, None)) -> tuple[str, str]:
    """Keep two distinct pins distinguishable even when their names look the same."""
    pickup, dropoff = display_address_label(pickup), display_address_label(dropoff)
    if all(locations) and locations[0] != locations[1] and normalized_label(pickup) == normalized_label(dropoff):
        qualifiers = _pin_qualifiers(locations)
        pickup, dropoff = f"{pickup}{PIN_SEPARATOR}{qualifiers[0]}", f"{dropoff}{PIN_SEPARATOR}{qualifiers[1]}"
    return pickup, dropoff


def distinguish_candidate_labels(candidates: list[dict]) -> list[dict]:
    """Decorate repeated labels in place order, leaving every candidate identity intact."""
    groups = defaultdict(list)
    result = [{**item, "label": display_address_label(item["label"])} for item in candidates]
    bases = [display_address_label(item.get("address", {}).get("display_address", item["label"])) for item in candidates]
    for index, label in enumerate(bases):
        groups[normalized_label(label)].append(index)
    for indexes in groups.values():
        if len(indexes) < 2:
            continue
        locations = [candidates[index].get("address", {}).get("location") for index in indexes]
        qualifiers = _pin_qualifiers(locations)
        for offset, index in enumerate(indexes):
            suffix = PIN_SEPARATOR + qualifiers[offset]
            label = bases[index][:500 - len(suffix)].rstrip()
            result[index] = {**candidates[index], "label": label + suffix}
    return result
