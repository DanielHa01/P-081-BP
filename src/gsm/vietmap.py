"""VietMap v4 address lookup and vehicle routing over the private provider transport."""

import math
import re
import unicodedata
from hashlib import sha256

import httpx
from pydantic import ValidationError

from src.config import get_settings
from src.gsm import vietmap_cache
from src.gsm.address_labels import PIN_LABEL, display_address_label
from src.gsm.auth import GsmError
from src.gsm.provider_http import private_request, provider_error
from src.gsm.routing import RouteMetrics, RouteResult, TravelMode, decode_polyline, line_string
from src.observability import semantic
from src.observability.runtime import provider_request
from src.services.voice_booking.timing import instant, span

API = "https://maps.vietmap.vn/api"
_API_VERSION = "v4"
MAX_SUGGESTIONS = 5
MAX_RESOLUTIONS = 3
VEHICLE_BY_MODE = {"DRIVE": "car", "TWO_WHEELER": "motorcycle"}


def _semantic_ref(value):
    return sha256(value.encode(errors="surrogatepass")).hexdigest()[:32] if _valid_ref(value) else None


def _semantic_result(endpoint, data, cache_hit):
    if not semantic.granted():
        return
    semantic.emit("vietmap.result", operation=endpoint, cache_hit=cache_hit,
                  count=len(data) if isinstance(data, list) else None,
                  shape=type(data).__name__)
    if endpoint == "autocomplete" and isinstance(data, list):
        for index, item in enumerate(data[:32]):
            if isinstance(item, dict):
                semantic.emit("vietmap.candidate", index=index, name=item.get("name"), label=item.get("display"),
                              place_ref=_semantic_ref(item.get("ref_id")), outcome="returned",
                              reason="outside_processing_limit" if index >= 10 else None)
            else:
                semantic.emit("vietmap.candidate", index=index, outcome="rejected", reason="invalid_shape")
    if endpoint == "place" and isinstance(data, dict):
        semantic.emit("vietmap.selection", operation="place", label=data.get("display"), outcome="returned")


def _semantic_candidate(item, outcome, reason=None, rank=None):
    if semantic.granted():
        semantic.emit("vietmap.candidate", label=item.get("display"), place_ref=_semantic_ref(item.get("ref_id")),
                      outcome=outcome, reason=reason, rank=rank)


def _get(endpoint, params):
    settings = get_settings()
    key = settings.vietmap_api_key.get_secret_value()
    if not key:
        raise provider_error("PROVIDER_NOT_CONFIGURED", retryable=False)
    # A v4 ref resolves to the administrative format selected by Autocomplete.
    # Keep the district verifiable on Place when the customer explicitly used it.
    if endpoint == "autocomplete" and any(_district(q) for q in _query_parts(params["text"])[1]):
        params = {**params, "display_type": 6}
    if semantic.granted():
        semantic.emit("vietmap.request", operation=endpoint, query=params.get("text"),
                      focused="focus" in params, display_type=params.get("display_type"),
                      place_ref=_semantic_ref(params.get("refid")))
    ttl = {"autocomplete": settings.vietmap_autocomplete_cache_ttl_s, "place": settings.vietmap_place_cache_ttl_s}.get(endpoint, 0)
    redis_url = settings.redis_url.get_secret_value() if ttl else ""
    connection = None
    if redis_url:
        scope = (API, _API_VERSION, settings.gsm_service_region, settings.gsm_service_bounds, settings.gsm_geocoder_country_codes)
        cache_key = vietmap_cache.request_key(endpoint, scope, params, key)
        cached, connection = vietmap_cache.lookup(redis_url, endpoint, cache_key, _valid_cache_payload)
        if cached is not None:
            _semantic_result(endpoint, cached, True)
            return cached
    with provider_request("vietmap", endpoint) as observation, span(f"vietmap.{endpoint}"):
        try:
            data, headers = _request(endpoint, params, key, observation)
        except GsmError as error:
            semantic.emit("vietmap.result", operation=endpoint, error_code=error.data["code"])
            raise
    _semantic_result(endpoint, data, False)
    if connection is not None and headers is not None and _valid_cache_payload(endpoint, data):
        vietmap_cache.store(connection, endpoint, cache_key, data, ttl, headers)
    return data


def _request(endpoint, params, key, observation):
    transport_options = {"measure": observation.rpc} if observation.recording else {}
    try:
        response = private_request("GET", f"{API}/{endpoint}/{_API_VERSION}",
                                   params={**params, "apikey": key}, **transport_options)
    except httpx.TimeoutException:
        observation.error("timeout")
        instant("vietmap.timeout")
        raise provider_error("PROVIDER_TIMEOUT") from None
    except httpx.HTTPError:
        observation.error("transport")
        instant("vietmap.transport_error")
        raise provider_error() from None
    observation.status(response.status_code)
    instant("vietmap.http_status", status_code=response.status_code)
    if response.status_code in {401, 403}:
        raise provider_error("PROVIDER_REQUEST_DENIED", retryable=False)
    if endpoint == "place" and response.status_code in {400, 404}:
        raise GsmError(409, "CANDIDATE_INVALID", "Search for the address again.", "CLARIFY")
    try:
        data = response.json()
    except ValueError:
        observation.error("invalid_response")
        data = None
    code = data.get("code") if endpoint == "route" and isinstance(data, dict) else None
    if code == "OVER_DAILY_LIMIT":
        observation.error("provider")
        raise provider_error("PROVIDER_QUOTA_EXCEEDED", retryable=False)
    if response.status_code == 429:
        raise provider_error("PROVIDER_QUOTA_EXCEEDED")
    if response.status_code == 423:
        # Without a body quota code, 423 can be either a disabled API or depleted quota.
        raise provider_error("PROVIDER_ACCESS_LIMITED", retryable=False)
    if response.status_code < 500 and code in ("ZERO_RESULTS", "NoRoute", "PointNotFound"):
        raise _no_route()
    if not response.is_success:
        raise provider_error()
    return data, response.headers if response.status_code == 200 else None


def _no_route():
    return GsmError(422, "NO_ROUTE", "No route for this vehicle category.", "CLARIFY")


def _tokens(text: str) -> list[str]:
    folded = unicodedata.normalize("NFKD", text.casefold().replace("đ", "d"))
    flat = "".join(c for c in folded if not unicodedata.combining(c))
    return re.findall(r"[^\W_]+", flat)


def _words(text: str) -> str:
    words = _tokens(text)
    if len(words) > 1 and words[0] == "so" and words[1][0].isdigit():
        words = words[1:]
    normalized = re.sub(r"^((?:\d+\w* )*)(?:duong|pho) ", r"\1", " ".join(words))
    return re.sub(r"(\b(?:ngo|ngach|hem) \d+\w* )(?:duong|pho) ", r"\1", normalized)


def _variants(item):
    return [item, *(item[key] for key in ("data_old", "data_new") if isinstance(item.get(key), dict))]


def _domestic_record(item):
    # Some address formats give an explicit country in addition to the pin.
    return all(
        _words(country) in {"vn", "vnm", "viet nam", "vietnam"}
        for variant in _variants(item)
        for key in ("country_code", "country", "country_name")
        if isinstance(country := variant.get(key), str) and country.strip()
    )


def _locality_text(text):
    text = re.sub(r"\b(?:tp hcm|tphcm|hcm|hcmc|sai gon)\b", "ho chi minh", " ".join(_tokens(text)))
    text = re.sub(r"^q\s*(?=\d)|^q ", "quan ", text)
    return re.sub(r"\b(?:thanh pho|tp|tinh) ", "", text)


_MUNICIPALITIES = ("ho chi minh", "ha noi", "da nang", "can tho", "hai phong", "hue")


def _district(part):
    return part.startswith(("quan ", "huyen ", "thi xa "))


def _query_parts(query):
    """Separate stated locality details from the POI without assuming a city."""
    parts = [s.strip() for s in re.split(r",|\s+(?:ở|tại|tai|in)\s+", query.casefold()) if s.strip()]
    if not parts:
        return "", []
    address = [parts[0]]
    localities = []
    for detail in parts[1:]:
        tokens = _tokens(detail)
        if not tokens:
            continue
        # Commas and prepositions also join house numbers, alleys and streets.
        # "Số 2, ngõ 3, Phố Huế" is one street address in either admin format.
        starts_street = tokens[0][0].isdigit() or tokens[0] in {"so", "ngo", "ngach", "hem", "duong", "pho"}
        # "Số 2, Lê Duẩn": the street can follow the number without a prefix.
        follows_number = bool(re.search(r"\d+[a-z]?$", address[-1], re.I))
        admin_prefix = _district(_locality_text(detail)) or tokens[0] in {"quan", "huyen", "phuong", "xa", "thi", "tinh", "thanh", "tp"}
        if not localities and (starts_street or (follows_number and not admin_prefix)):
            address.append(detail)
        else:
            localities.append(_locality_text(detail))
    query = " ".join(address)
    normalized = _numbered_words(query)
    marked = re.fullmatch(r"(.+?) ((?:quan|huyen|thi xa|thanh pho|tinh|tp) .+)", normalized)
    if marked:
        return marked[1], [_locality_text(marked[2]), *localities]
    if localities:
        return normalized, localities
    # Names such as "42 phố Huế" refer to a street, not the city of Huế.
    street = re.search(r"\b(?:đường|phố|duong|pho) ([^,]+)$", query.casefold())
    for suffix in (*_MUNICIPALITIES, "tphcm", "hcmc", "hcm", "sai gon"):
        if normalized.endswith(" " + suffix) and not (street and _locality_text(street[1]) == suffix):
            return normalized.removesuffix(" " + suffix), [_locality_text(suffix)]
    return normalized, []


def _matches_locality(localities, item):
    if not localities:
        return True
    labels, cities, districts = set(), set(), set()
    for variant in _variants(item):
        fields = [variant.get(key) for key in ("city", "district", "ward", "address", "street")]
        fields.extend(str(variant.get("display", "")).split(",")[1:])
        fields.extend(boundary.get(key) for boundary in variant.get("boundaries") or []
                      if isinstance(boundary, dict) for key in ("name", "full_name"))
        for label in fields:
            if isinstance(label, str):
                for part in label.split(","):
                    name = _locality_text(part)
                    labels.add(name)
                    labels.add(re.sub(r"^(?:quan|huyen|phuong|xa|thi xa|thi tran|dac khu) ", "", name))
        district = variant.get("district")
        if isinstance(district, str) and district.strip():
            districts.add(re.sub(r"^(?:quan|huyen|thi xa) ", "", _locality_text(district)))
        city = variant.get("city")
        if isinstance(city, str) and city.strip():
            cities.add(_locality_text(city))
        for boundary in variant.get("boundaries") or []:
            if not isinstance(boundary, dict) or not isinstance(boundary.get("name"), str):
                continue
            if boundary.get("type") == 0:
                cities.add(_locality_text(boundary["name"]))
            elif boundary.get("type") == 1:
                districts.add(_locality_text(boundary["name"]))

    for locality in localities:
        if locality in {"viet nam", "vietnam"}:
            continue
        if cities and locality in _MUNICIPALITIES:
            if locality not in cities:
                return False
        elif _district(locality) and districts:
            if re.sub(r"^(?:quan|huyen|thi xa) ", "", locality) not in districts:
                return False
        elif locality not in labels:
            return False
    return True


def _query_tail_present(query, item):
    # VietMap can return domestic lookalikes after silently dropping a trailing
    # city (e.g. "Tháp Eiffel Paris"). Preserve prefix typing on the last word.
    words = query.split()
    if len(words) < 2:
        return True
    tail = words[-1]
    return any(
        word.startswith(tail)
        for variant in _variants(item)
        for key in ("name", "display", "address")
        if isinstance(label := variant.get(key), str)
        for word in _words(label).split()
    )


def _qualified_queries(query, item):
    """Remove a spoken administrative suffix only if the result names that locality."""
    boundaries = [
        _words(boundary[name])
        for variant in _variants(item)
        for boundary in variant.get("boundaries") or []
        if isinstance(boundary, dict)
        for name in ("name", "full_name")
        if isinstance(boundary.get(name), str) and boundary[name].strip()
    ]
    for variant in _variants(item):
        for key in ("city", "province", "district", "ward"):
            value = variant.get(key)
            if isinstance(value, str) and value.strip():
                administrative = _words(value)
                bare = re.sub(r"^(?:thanh pho|tp|tinh|quan|huyen|phuong|xa|thi tran|thi xa) ", "", administrative)
                boundaries.extend((administrative, bare))
                if key == "city":
                    boundaries.extend((f"thanh pho {bare}", f"tp {bare}"))
    suffixes = sorted(set(boundaries), key=len, reverse=True)
    while suffix := next((s for s in suffixes if query.endswith(" " + s)), None):
        query = query[:-(len(suffix) + 1)]
        yield query


def _rank(query, item, base):
    normalize = _numbered_words if query[:1].isdigit() else _words
    names = {
        normalize(value) for variant in _variants(item)
        for value in (_numbered_labels(variant) if query[:1].isdigit() else (variant.get("name"), variant.get("display")))
        if isinstance(value, str) and value.strip()
    }
    variants = (query, base, *_qualified_queries(base, item), *_qualified_queries(query, item))
    if query in names:
        return 0
    if names.intersection(variants[1:]):
        return 1
    prefixes = [
        (form, name[len(form) + 1 :])
        for form in variants if form for name in names if name.startswith(form + " ")
    ]
    # VietMap can append a street to a POI's name, without a comma or separate street field.
    if any(
        " " in form and re.match(r"(?:pho|duong|ngo|hem) \S", suffix) for form, suffix in prefixes
    ):
        return 2
    return 3 if prefixes else 4


def _numbered_words(text):
    # Keep subaddresses distinct from adjacent numbers when folding punctuation.
    text = re.sub(r"(?<=\d)\s*([/-])\s*(?=\d)", lambda match: "slash" if match[1] == "/" else "dash", text)
    return re.sub(r"\b0+(?=\d)", "", _words(text))


def _numbered_labels(variant):
    number, street = variant.get("hs_num"), variant.get("street")
    if isinstance(number, (str, int)) and str(number).strip() and isinstance(street, str) and street.strip():
        # Use address components when provided rather than a possibly stale display label.
        return [f"{number} {street}"]
    values = [value for key in ("name", "display", "address") if isinstance(value := variant.get(key), str)]
    return [form for value in values for form in (value, value.split(",", 1)[0])]


def _numbered_match(query, item):
    """Require the number and street/alley in the same provider address."""
    normalized = _numbered_words(query)
    if not re.match(r"^\d", normalized):
        return True
    forms = {normalized, *_qualified_queries(normalized, item)}
    return any(_numbered_words(value) in forms for variant in _variants(item) for value in _numbered_labels(variant))


def _unverified_number():
    return GsmError(422, "ADDRESS_NUMBER_UNVERIFIED", "The house number and street could not be verified.", "CLARIFY")


def _records(data):
    if not isinstance(data, list) or not all(isinstance(item, dict) for item in data):
        raise provider_error()
    return data


def same_named_venue(query, display_address):
    """Require the named facility itself and every locality explicitly requested."""
    name, localities = _query_parts(query)
    label = display_address.partition(",")[0]
    # Place v4 sometimes appends a street to the facility in its first component.
    facility = re.split(r"\s+(?:đường\s+|phố\s+|đ\.\s*)", label, maxsplit=1, flags=re.IGNORECASE)[0]
    return bool(name and name in {_words(label), _words(facility)}
                and _matches_locality(localities, {"display": display_address}))


def _valid_ref(raw):
    return isinstance(raw, str) and 0 < len(raw) <= 4096 and raw.isprintable() and bool(raw.strip())


def _valid_cache_record(item):
    if not isinstance(item, dict) or not isinstance(display := item.get("display"), str) or not display.strip():
        return False
    if item.get("error") or item.get("errors"):
        return False
    if any(item.get(key) is not None and not isinstance(item[key], dict) for key in ("data_old", "data_new")):
        return False
    return all(
        isinstance(boundaries := variant.get("boundaries", []), list) and all(isinstance(part, dict) for part in boundaries)
        for variant in _variants(item)
    )


def _valid_cache_payload(endpoint, data):
    """Reject malformed provider data for caching without changing the live response contract."""
    if endpoint == "autocomplete":
        return isinstance(data, list) and bool(data) and all(
            _valid_cache_record(item) and _valid_ref(item.get("ref_id")) for item in data
        )
    if not _valid_cache_record(data) or any(type(data.get(coord)) is bool for coord in ("lat", "lng")):
        return False
    from src.gsm.providers import Location

    try:
        Location.model_validate(data)
    except ValidationError:
        return False
    return True


def place_ref(raw: str) -> str:
    """Keep a bounded, non-resolvable provider identity on durable addresses."""
    return "vietmap:sha256:" + sha256(raw.encode()).hexdigest()


def _recover_display(item, label: str) -> str:
    """Use provider details when display contains only a map token or administrative area."""
    visible = display_address_label(label)
    locality_only = all(re.match(r"^(?:xã|phường|thị trấn|thị xã|quận|huyện|thành phố|tỉnh)\s", part.strip(), re.IGNORECASE)
                        for part in visible.split(","))
    if visible != PIN_LABEL and not locality_only:
        return label
    details = [display_address_label(text) for key in ("name", "address")
               if isinstance(text := item.get(key), str) and text.strip()]
    if not any(text != PIN_LABEL for text in details):
        return label
    if locality_only:
        details.extend(part.strip() for part in visible.split(","))
    parts = []
    for text in details:
        words = f" {_words(text)} "
        if text == PIN_LABEL or words == "  " or any(words in f" {_words(other)} " for other in parts):
            continue
        parts = [part for part in parts if f" {_words(part)} " not in words]
        parts.append(text)
    return ", ".join(parts) or label


# Place v4 returns these POI names with legacy locality fragments in the name field.
_MY_DINH_STATION_NAMES = {
    "Bến Xe Mỹ Đình Mỹ Đình 2 Nam": "Bến xe Mỹ Đình",
    "Bến Xe Mỹ Đình Xã": "Bến xe Mỹ Đình",
    "Bên Xe Mỹ Đình Đường Mỹ Đình": "Bến xe Mỹ Đình, đường Mỹ Đình",
}


def _place_label(data):
    label = _recover_display(data, data["display"].strip())
    name = data.get("name")
    if not isinstance(name, str) or not name.strip() or display_address_label(name) == PIN_LABEL:
        return label
    name = unicodedata.normalize("NFC", name.strip())
    clean = _MY_DINH_STATION_NAMES.get(name)
    locality = "Phường Từ Liêm, Thành phố Hà Nội"
    if (clean and unicodedata.normalize("NFC", label) == f"{name}, {locality}"
            and not data.get("street") and not data.get("hs_num")):
        return f"{clean}, phường Từ Liêm, Hà Nội"
    return f"{name}, {label}" if _words(name) and _words(name) not in _words(label) else label


def suggest(query: str, *, focus=None, require_relevance=False) -> list[dict]:
    """Fetch labels and opaque references only, ranking locally without Place fan-out."""
    params = {"text": query, "display_type": 5}
    base, localities = _query_parts(query)
    if focus and not localities:
        params["focus"] = f"{focus['lat']:.6f},{focus['lng']:.6f}"
    normalized = _numbered_words(query)
    ranked = []
    seen = set()

    def collect(items):
        for item in items[:10]:
            raw, label = item.get("ref_id"), item.get("display")
            if not _valid_ref(raw) or not _domestic_record(item):
                _semantic_candidate(item, "rejected", "invalid_ref_or_outside_country")
                continue
            if not isinstance(label, str) or not label.strip() or raw in seen or not _numbered_match(base, item):
                _semantic_candidate(item, "rejected", "invalid_label_duplicate_or_house_number_mismatch")
                continue
            if not _matches_locality(localities, item) or (not localities and not _query_tail_present(normalized, item)):
                _semantic_candidate(item, "rejected", "locality_or_query_tail_mismatch")
                continue
            score = _rank(normalized, item, base)
            if require_relevance and score > 2:
                _semantic_candidate(item, "rejected", "below_relevance_threshold", score)
                continue
            _semantic_candidate(item, "ranked", rank=score)
            seen.add(raw)
            ranked.append((score, {"ref": raw, "label": _recover_display(item, label.strip())[:500], "place_ref": place_ref(raw)}))

    collect(_records(_get("autocomplete", params)))
    if "focus" in params and len(ranked) < MAX_RESOLUTIONS:
        try:
            collect(_records(_get("autocomplete", {"text": query, "display_type": 5})))
        except GsmError:
            if not ranked:
                raise
    ranked.sort(key=lambda item: item[0])
    if semantic.granted():
        for index, (_, item) in enumerate(ranked):
            semantic.emit("vietmap.selection", operation="autocomplete", label=item["label"],
                          place_ref=_semantic_ref(item["ref"]),
                          outcome="shortlisted" if index < MAX_SUGGESTIONS else "truncated")
    return [item for _, item in ranked[:MAX_SUGGESTIONS]]


def _administrative_name(text):
    return re.sub(r"^(?:quan|huyen|phuong|xa|thi xa|thi tran|dac khu) ", "", _locality_text(text))


def _administrative_level(locality):
    if _district(locality):
        return "district"
    if locality.startswith(("phuong ", "xa ", "thi tran ", "dac khu ")):
        return "ward"
    if locality in _MUNICIPALITIES:
        return "city"
    return None


def _administrative_names(record):
    """Read typed administrative names without treating a street or POI label as evidence."""
    levels = ("city", "district", "ward")
    names = {level: _administrative_name(value) for level in levels
             if isinstance(value := record.get(level), str) and value.strip()}
    boundaries = record.get("boundaries")
    if not isinstance(boundaries, list):
        return names
    for boundary in boundaries:
        if not isinstance(boundary, dict):
            continue
        level = boundary.get("type")
        name = boundary.get("name")
        if type(level) is int and level in range(len(levels)) and isinstance(name, str) and name.strip():
            names.setdefault(levels[level], _administrative_name(name))
    return names


def _confirmed_legacy_localities(ref, localities, autocomplete, place):
    if not autocomplete or autocomplete.get("ref_id") != ref or not _domestic_record(autocomplete):
        return False
    old = autocomplete.get("data_old")
    if not isinstance(old, dict):
        return False
    new = autocomplete.get("data_new")
    current = _administrative_names(new) if isinstance(new, dict) else {}
    current = _administrative_names(autocomplete) | current
    resolved = _administrative_names(place)
    if not current.get("city") or current["city"] != resolved.get("city"):
        return False
    if any(resolved[level] != current[level] for level in current.keys() & resolved.keys()):
        return False
    legacy = _administrative_names(old)
    return all(
        _matches_locality([locality], place) or any(
            name == _administrative_name(locality) and _administrative_level(locality) in {None, level}
            and (level not in resolved or level in current)
            for level, name in legacy.items()
        )
        for locality in localities
    )


def resolve(ref: str, query: str | None = None, *, autocomplete: dict | None = None) -> dict:
    """Resolve one recently issued Autocomplete reference verbatim."""
    if not semantic.granted():
        return _resolve(ref, query, autocomplete=autocomplete)
    reference = _semantic_ref(ref)
    try:
        address = _resolve(ref, query, autocomplete=autocomplete)
    except GsmError as error:
        semantic.emit("vietmap.selection", operation="place", place_ref=reference, outcome="rejected",
                      reason=error.data["code"])
        raise
    semantic.emit("vietmap.selection", operation="place", place_ref=reference,
                  label=address["display_address"], outcome="verified")
    return address


def _resolve(ref, query, *, autocomplete):
    from src.gsm.providers import Address, require_service_location

    if not _valid_ref(ref):
        raise GsmError(409, "CANDIDATE_INVALID", "Search for the address again.", "CLARIFY")
    data = _get("place", {"refid": ref})
    if not isinstance(data, dict):
        raise provider_error()
    # An older administrative name can be proven by the same Autocomplete ref
    # when Place only returns the current administrative format.
    base, localities = _query_parts(query or "")
    # Other unmarked legacy names may only have appeared in Autocomplete.data_old.
    # Explicit districts use an old-format ref, so verify them again alongside the city.
    localities = [part for part in localities if part not in {"viet nam", "vietnam"}]
    verify = [part for part in localities[:-1] if _district(part)] + localities[-1:]
    locality_matches = _matches_locality(verify, data) or _confirmed_legacy_localities(ref, verify, autocomplete, data)
    if query and not _numbered_match(base, data):
        raise _unverified_number()
    if query and not locality_matches:
        if re.match(r"^\d", base):
            raise _unverified_number()
        raise GsmError(409, "CANDIDATE_INVALID", "Search for the address again.", "CLARIFY")
    try:
        label = _place_label(data)
        address = Address(
            display_address=label[:500], provider="VIETMAP", place_ref=place_ref(ref),
            location={"lat": data["lat"], "lng": data["lng"]}, source="TEXT_SEARCH",
        ).model_dump()
    except (KeyError, TypeError, AttributeError, ValidationError):
        raise provider_error() from None
    if not _domestic_record(data):
        raise GsmError(422, "OUTSIDE_SERVICE_AREA", "The address is outside the service area.", "CLARIFY")
    require_service_location(address["location"])
    if isinstance(autocomplete, dict) and autocomplete.get("ref_id") == ref:
        from src.services.voice_booking.spoken_address import remember_verified

        remember_verified(address, autocomplete, data)
    return address


def search(query: str, *, focus=None, require_relevance=False) -> list[dict]:
    """Return up to three verified service-area choices from the bounded shortlist."""
    from src.gsm.providers import location_coverage, require_verified_search_match

    addresses = []
    seen = set()
    coverage = set()
    resolved = 0
    unverified_number = False
    for suggestion in suggest(query, focus=focus, require_relevance=require_relevance):
        if resolved == MAX_RESOLUTIONS:
            break
        try:
            address = resolve(suggestion["ref"], query)
        except GsmError as error:
            code = error.data["code"]
            if code in {"OUTSIDE_VIETNAM", "OUTSIDE_SERVICE_AREA"}:
                coverage.add("outside")
            elif code == "LOCATION_UNVERIFIED":
                coverage.add("unknown")
            elif code in {"ADDRESS_NUMBER_UNVERIFIED", "CANDIDATE_INVALID"}:
                unverified_number |= code == "ADDRESS_NUMBER_UNVERIFIED"
                resolved += 1
            else:
                raise
            continue
        status = location_coverage(address["location"])
        coverage.add(status)
        if status == "inside":
            resolved += 1
            identity = (tuple(address["location"].values()), _words(address["display_address"]))
            if identity not in seen:
                seen.add(identity)
                addresses.append(address)
    if not addresses and re.match(r"^\d", _numbered_words(query)) and (unverified_number or not coverage):
        raise _unverified_number()
    require_verified_search_match(coverage)
    return addresses


def reverse(location: dict) -> list[dict]:
    """Find the nearest Vietnamese label while keeping the device pin itself."""
    from src.gsm.providers import Address, in_bounds

    if not in_bounds(location):
        return []
    data = _records(_get("reverse", {**location, "display_type": 5}))
    try:
        return [
            Address(
                display_address=_recover_display(item, item["display"].strip())[:500],
                provider="VIETMAP", place_ref=place_ref(item["ref_id"]),
                location=location, source="DEVICE_LOCATION",
            ).model_dump()
            for item in data[:MAX_SUGGESTIONS] if _domestic_record(item)
        ]
    except (KeyError, TypeError, AttributeError, ValidationError):
        raise provider_error() from None


def route(pickup: dict, dropoff: dict, travel_mode: TravelMode) -> RouteResult:
    """Return the requested vehicle's route in metres, seconds and GeoJSON order."""
    vehicle = VEHICLE_BY_MODE[travel_mode]
    points = [address["location"] for address in (pickup, dropoff)]
    data = _get("route", {
        "point": [f"{point['lat']:.6f},{point['lng']:.6f}" for point in points],
        "vehicle": vehicle, "points_encoded": "true",
    })
    if not isinstance(data, dict) or data.get("code") != "OK" or not isinstance(data.get("paths"), list):
        raise provider_error()
    if not data["paths"]:
        raise _no_route()
    try:
        path = data["paths"][0]
        geometry = path["points"]
        if path.get("points_encoded", True):
            coordinates = decode_polyline(geometry, precision=5)
        elif isinstance(geometry, dict) and geometry.get("type") == "LineString":
            # Live Route v4 currently wraps plain points in a GeoJSON object.
            coordinates = geometry["coordinates"]
        else:
            coordinates = [[lng, lat] for lat, lng in geometry]
        if any(type(path[key]) not in (float, int) or path[key] <= 0 for key in ("distance", "time")):
            raise ValueError("invalid route metrics")
        return RouteResult(
            metrics=RouteMetrics(
                provider="VIETMAP", travel_mode=travel_mode,
                distance_m=math.ceil(path["distance"]), duration_s=math.ceil(path["time"] / 1000),
            ),
            profile=f"vietmap/{vehicle}",
            geometry=line_string(coordinates),
        )
    except (IndexError, KeyError, TypeError, ValueError, OverflowError, ValidationError):
        raise provider_error() from None
