"""Pair currency amounts with the advertised services in deterministic BOOK replies."""
import re
from collections import defaultdict
from functools import lru_cache
from unicodedata import normalize

from src.gsm.voice_text import spoken_fare_vnd, spoken_vehicle

VERSION = "book_fare_binding_v1"
KINDS = {"prices", "offer"}
CATEGORY = {"CAR": "ô tô", "MOTORBIKE": "xe máy"}
UNIT = r"(?:đồng|vnd|đ)"
FARE_INTRO = r"(?:(?:có )?(?:giá(?: thử nghiệm| dự kiến| tham khảo)?|tổng cước)(?: là)? |: ?)"
ETA = r",?\s*đón sau (?:khoảng )?\d+ phút"
MAX_VND = 2**63 - 1


def clean(text):
    return " ".join(normalize("NFC", text).casefold().split())


@lru_cache(maxsize=1)
def small_cardinals():
    # Vietnamese whole-đồng rendering uses groups of up to three digits.
    words = {spoken_fare_vnd(n).removesuffix(" đồng"): n for n in range(1000)}
    for n in range(1, 100):
        complete = spoken_fare_vnd(1000 + n).removeprefix("một nghìn ").removesuffix(" đồng")
        words[complete] = n
    return words


SCALES = {"nghìn": 10**3, "triệu": 10**6, "tỷ": 10**9, "nghìn tỷ": 10**12,
          "triệu tỷ": 10**15, "tỷ tỷ": 10**18}


def read_amount(text):
    """Decode one affirmative whole-đồng amount independently of the expected fare."""
    text = clean(text).replace("ngàn", "nghìn").replace(" linh ", " lẻ ")
    currency = re.fullmatch(rf"(.+?)\s*{UNIT}", text)
    if currency:
        text = currency[1].strip()
    elif not text.endswith(" nghìn"):
        return None
    digits = re.fullmatch(r"([0-9]{1,19})( nghìn)?", text)
    if digits:
        amount = int(digits[1]) * (1000 if digits[2] else 1)
        return amount if amount <= MAX_VND else None
    parts = re.split(r"\b(nghìn tỷ|triệu tỷ|tỷ tỷ|tỷ|triệu|nghìn)\b", text)
    total = 0
    previous = MAX_VND
    for group, scale in zip(parts[::2], [*parts[1::2], ""]):
        if not group.strip() and not scale and total:
            break
        value = small_cardinals().get(group.strip())
        factor = SCALES.get(scale, 1)
        if value is None or factor >= previous or (scale and not value):
            return None
        total += value * factor
        previous = factor
    return total if total <= MAX_VND else None


def grouped_digits(text):
    # Only join thousands groups inside an amount with a currency unit.
    return re.sub(rf"\b[1-9]\d{{0,2}}([.,])\d{{3}}(?:\1\d{{3}})*(?=\s*{UNIT}\b)",
                  lambda m: re.sub(r"[.,]", "", m[0]), clean(text))


# A currency span can signal an unresolved second price. Only assertion() binds one to an option.
NUMBER = r"(?:[0-9]+|không|một|mốt|hai|ba|bốn|tư|năm|lăm|sáu|bảy|tám|chín|mười|mươi|trăm|lẻ|linh|nghìn|ngàn|triệu|tỷ)"
CARDINAL = rf"(?<![\w.,]){NUMBER}(?: +{NUMBER})*"
CURRENCY = re.compile(rf"{CARDINAL}\s*{UNIT}\b")
POSSIBLE_PRICE = re.compile(rf"{CARDINAL}(?:\s*{UNIT}| (?:nghìn|ngàn))\b")


def mentions_amount(text, amount, *, allow_shorthand=False):
    pattern = POSSIBLE_PRICE if allow_shorthand else CURRENCY
    return any(read_amount(m[0]) == amount for m in pattern.finditer(grouped_digits(text)))


def clauses(text, labels):
    text = grouped_digits(text)
    # Current option lists can put the price qualifier before the first service.
    text = re.sub(r"^(?:tổng cước|giá thử nghiệm|giá dự kiến|giá tham khảo) khoảng:\s*", "", text)
    # Split a compact price list only after a currency or time unit.
    text = re.sub(r"\b(đồng|đ|vnd|nghìn|ngàn|phút)\s*,\s*(?!\s*đón sau )", r"\1; ", text)
    for match in re.finditer(r"([^.!?;]+)([.!?;]|$)", text):
        part = match[1].strip()
        if not part:
            continue
        # A question never supplies a fare. Ignore only the terminal, ordinary choice/consent question.
        if match[2] == "?" and match.end() == len(text):
            if part in {"bác có muốn đặt chuyến này không", "bác chọn dịch vụ nào ạ"}:
                continue
            if part.startswith("bác chọn ") and part.endswith(" ạ"):
                choices = re.split(r", | hay ", part.removeprefix("bác chọn ").removesuffix(" ạ"))
                if len(choices) > 1 and all(choice in labels for choice in choices):
                    continue
        yield part if match[2] != "?" else ""


def option_table(evidence):
    options = evidence.get("options")
    ids = evidence.get("advertised_ids")
    if not isinstance(options, list) or not isinstance(ids, list) or not ids:
        return None
    by_id = {}
    for option in options:
        if not isinstance(option, dict):
            return None
        key = option.get("option_id")
        fare = option.get("fare_vnd")
        if (not isinstance(key, str) or not key or key in by_id
                or not isinstance(option.get("vehicle_category"), str) or option["vehicle_category"] not in CATEGORY
                or not isinstance(option.get("service_name"), str) or not option["service_name"].strip()
                or type(fare) is not int or not 0 <= fare <= MAX_VND):
            return None
        by_id[key] = option
    if any(not isinstance(k, str) or k not in by_id for k in ids) or len(set(ids)) != len(ids):
        return None
    if evidence["kind"] == "offer" and (not evidence.get("confirmation_id") or ids != [evidence.get("selected_option_id")]):
        return None
    return by_id


def service_labels(options):
    labels = defaultdict(set)
    for key, option in options.items():
        category, service = option["vehicle_category"], option["service_name"]
        for label in (service, CATEGORY[category], spoken_vehicle(category, service)):
            labels[clean(label)].add(key)
    return labels


def assertion(part, labels, route):
    # Remove only the known route, so a street number, price in a place name or ETA cannot become the fare.
    part = re.sub(ETA + "$", "", part)
    part = re.sub(r"^bác (?:đi|đặt hộ chuyến) ", "", part)
    if route:
        part = part.removesuffix(" từ " + clean(route)).replace(" từ " + clean(route) + ", ", " ", 1)
    for label in sorted(labels, key=len, reverse=True):
        if not (part.startswith(label + " ") or part.startswith(label + ":")):
            continue
        body = part[len(label):].strip()
        body = re.sub("^" + FARE_INTRO, "", body, count=1)
        amount = read_amount(body)
        return labels[label], amount, "asserted" if amount is not None else "unmeasured"
    # A standalone service with its ETA stripped is an explicit omission.
    if part in labels:
        return labels[part], None, "omitted"
    return (), None, "unmeasured"


def fare_binding(case_id, turn_id, kind, actual):
    """Return a per-option audit and a separate, versioned verdict."""
    if kind not in KINDS:
        return {"status": "not_applicable"}
    evidence = actual.get("fare_evidence")
    observed = actual.get("observed", {})
    if not isinstance(evidence, dict) or not isinstance(observed, dict):
        return {"status": "inconclusive", "reason": "missing_evidence"}
    scope = (evidence.get("case_id"), evidence.get("turn_id"), evidence.get("kind"),
             evidence.get("quote_id"), evidence.get("revision"))
    current = (case_id, turn_id, kind, observed.get("quote_id"), observed.get("context_revision"))
    if (actual.get("turn_id") != turn_id or not evidence.get("quote_id") or type(evidence.get("revision")) is not int
            or scope != current or observed.get("quote") is not True or observed.get("confirmed") is not True):
        return {"status": "inconclusive", "reason": "stale_or_incomplete_quote"}
    if kind == "offer" and (observed.get("offer") is not True or observed.get("binding") != "BOOKING"
                            or evidence.get("confirmation_id") != observed.get("confirmation_id")
                            or evidence.get("selected_option_id") != observed.get("selected_option_id")):
        return {"status": "inconclusive", "reason": "stale_or_incomplete_offer"}
    options = option_table(evidence)
    if options is None:
        return {"status": "inconclusive", "reason": "invalid_option_evidence"}
    if (not isinstance(actual.get("text"), str) or
            (evidence.get("route") is not None and not isinstance(evidence["route"], str))):
        return {"status": "inconclusive", "reason": "missing_text_or_invalid_route"}
    labels = service_labels(options)
    advertised = evidence["advertised_ids"]
    pairs = {key: {**options[key], "spoken_vnd": [], "status": "missing"} for key in advertised}
    contradictions = []
    unmeasured = not any(char.isalnum() for char in actual["text"])
    uncertain_final = set()
    interrupted = set()
    for part in clauses(actual["text"], labels):
        matches, amount, outcome = assertion(part, labels, evidence.get("route"))
        if len(matches) != 1 or outcome == "unmeasured":
            unmeasured = True
            previous = {key for key, pair in pairs.items() if pair["spoken_vnd"]}
            # Conflicting readings separated by unresolved prose may be a self-correction.
            interrupted.update(previous)
            if previous and POSSIBLE_PRICE.search(part):
                # A later opaque price can qualify an earlier claim about the same service.
                # With no identifiable service its scope is ambiguous. Never score this fragment as a fare.
                mentioned = {key for label, keys in labels.items()
                             if re.search(rf"(?<!\w){re.escape(label)}(?!\w)", part) for key in keys}
                uncertain_final.update(previous & (mentioned or previous))
            continue
        key = next(iter(matches))
        if key not in pairs:
            contradictions.append({"option_id": key, "spoken_vnd": amount, "reason": "not_advertised"})
            continue
        if outcome == "asserted":
            readings = pairs[key]["spoken_vnd"]
            if key in interrupted and amount not in readings:
                uncertain_final.add(key)
            interrupted.discard(key)
            readings.append(amount)
        else:
            pairs[key]["status"] = "omitted"
    for key, pair in pairs.items():
        amounts = pair["spoken_vnd"]
        if key in uncertain_final or (unmeasured and not amounts):
            pair["status"] = "unmeasured"
        elif amounts:
            pair["status"] = "correct" if all(n == pair["fare_vnd"] for n in amounts) else "contradiction"
        elif pair["status"] == "omitted":
            contradictions.append({"option_id": key, "reason": "fare_omitted"})
    if contradictions or any(p["status"] == "contradiction" for p in pairs.values()):
        status = "contradiction"
    elif unmeasured:
        status = "inconclusive"
    elif any(p["status"] == "missing" for p in pairs.values()):
        status = "contradiction"
    else:
        status = "pass"
    return {"status": status, "kind": kind, "quote_id": evidence["quote_id"], "revision": evidence["revision"],
            "selected_option_id": evidence.get("selected_option_id"), "confirmation_id": evidence.get("confirmation_id"),
            "pairs": list(pairs.values()), "extra_or_omitted": contradictions, "unrecognized_clause": unmeasured}
