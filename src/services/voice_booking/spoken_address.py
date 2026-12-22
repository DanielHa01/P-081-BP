
"""Render descriptions of verified places without altering dialogue state."""

import json
import logging
import os
import re
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar
from dataclasses import replace
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from threading import BoundedSemaphore, Lock
from time import monotonic

import requests

from src.gsm.address_labels import clean_address_mentions, normalized_label
from src.services.voice_booking.deepseek import DeepSeekBookingClient
from src.services.voice_booking.groq import structured_payload

_LOG = logging.getLogger(__name__)
_TURN = ContextVar("spoken_address_turn", default=None)
_LOCK = Lock()
_SOURCES = OrderedDict()
_LABELS = OrderedDict()
_POOL = ThreadPoolExecutor(max_workers=4, thread_name_prefix="spoken-address")
_SLOTS = BoundedSemaphore(4)
_DEADLINE = 0.7
_TTL = 900
_DROP = {"duong", "pho", "phuong", "xa", "quan", "huyen", "thanh", "pho", "tinh", "tai", "o", "so", "dia", "chi"}
_NUMBER_WORDS = {"mot": "1", "hai": "2", "ba": "3", "bon": "4", "nam": "5", "sau": "6", "bay": "7", "tam": "8", "chin": "9"}
_LOCATION = re.compile(
    r"\b(?:[a-z]{0,2}\d+[a-z]?(?:[/.-]\d+[a-z]?)*|"
    r"(?:cong|cua|co so|toa|block|tang|hem|nga chay|nha ga|ga|loi)\s+(?:dong|tay|bac|nam|[a-z]{0,2}\d+[a-z]?|quoc noi|quoc te))\b"
)
_ACCESS = ("loi", "duong dan", "ga di", "ga den", "cua", "cong", "quoc noi", "quoc te",
           "co so", "chi nhanh", "hem", "block", "tang", "toa", "ben moi", "ben cu")


@lru_cache(maxsize=1)
def _prompt():
    return Path(__file__).with_name("spoken_address_prompt.md").read_text(encoding="utf-8")


def _enabled():
    return os.environ.get("GSM_SPOKEN_ADDRESS_NORMALIZER") == "1"


def begin(customer_id, *, transcript=""):
    """Open a one-turn rendering context for an explicitly enabled account."""
    canaries = {item.strip() for item in os.environ.get("GSM_SPOKEN_ADDRESS_CANARY_IDS", "").split(",") if item.strip()}
    if not _enabled() or (str(customer_id) not in canaries and "*" not in canaries):
        return None
    diag = os.environ.get("GSM_SPOKEN_ADDRESS_DIAGNOSTICS") == "1" and str(customer_id) in canaries
    return _TURN.set(({}, diag, transcript))


def active():
    return _TURN.get() is not None


def end(token):
    if token is not None:
        _TURN.reset(token)


def _store(cache, key, value):
    with _LOCK:
        cache[key] = (monotonic(), value)
        cache.move_to_end(key)
        while len(cache) > 512:
            cache.popitem(last=False)


def _get(cache, key):
    with _LOCK:
        created, value = cache.get(key, (0, None))
        if monotonic() - created > _TTL:
            cache.pop(key, None)
            return None
        if value is not None:
            cache.move_to_end(key)
        return value


def remember_verified(address, autocomplete, place):
    """Store a short-lived source pair, strictly after existing Place validation."""
    if not _enabled() or not isinstance(autocomplete, dict):
        return
    ref = address.get("place_ref")
    if ref and isinstance(autocomplete.get("display"), str) and isinstance(place.get("display"), str):
        pair = {
            "autocomplete": {key: autocomplete.get(key) for key in ("name", "display")},
            "place": {key: place.get(key) for key in ("name", "display", "address", "street", "hs_num", "ward", "district", "city", "lat", "lng")},
        }
        _store(_SOURCES, (ref, address["display_address"]), pair)


def note(address, spoken, *, menu_aliases=None):
    """Associate an existing rendered phrase with its verified source, outside state."""
    context = _TURN.get()
    if context is None or not isinstance(address, dict) or not spoken:
        return
    ref, raw = address.get("place_ref"), address.get("display_address")
    pair = _get(_SOURCES, (ref, raw))
    if not pair:
        return
    phrases, _, _ = context
    previous = phrases.get(spoken)
    if spoken not in phrases:
        phrases[spoken] = (ref, raw, pair, menu_aliases)
    elif previous is None or previous[0] != ref:
        phrases[spoken] = None  # Same words for two pins must never be substituted.


def _words(text):
    normalized = normalized_label(text).replace("duong dan", "loi")
    return re.sub(r"\b(co so|cong|cua|tang|so) (mot|hai|ba|bon|nam|sau|bay|tam|chin)\b",
                  lambda match: f"{match[1]} {_NUMBER_WORDS[match[2]]}", normalized)


def _valid(label, raw, baseline, pair, transcript, aliases):
    """Fail closed if the output adds facts or loses a known location cue."""
    if not isinstance(label, str) or not label.strip() or len(label) > 240 or re.search(r"[\r\n<>!?]", label):
        return False
    returned = _words(label)
    original = _words(raw)
    existing = _words(baseline)
    source = _words(" ".join(str(value) for section in pair.values() for value in section.values() if isinstance(value, str)))
    if not returned or set(returned.split()) - set(source.split()) - _DROP:
        return False
    if aliases is not None and normalized_label(label) not in aliases:
        return False
    required = set(_LOCATION.findall(original + " " + existing))
    customer = f" {_words(transcript)} "
    number = pair["place"].get("hs_num")
    if number and str(number).isdigit() and f" {number} " in customer:
        required.add(str(number))
    # A street in the existing spoken phrase, or explicitly requested by the customer, stays intact.
    street = _words(str(pair["place"].get("street") or "")).removeprefix("duong ").removeprefix("pho ")
    if street and (f" {street} " in f" {existing} " or f" {street} " in customer):
        required.add(street)
    for marker in _ACCESS:
        if f" {marker} " in f" {original} {existing} ":
            required.add(marker)
    # Keep non-administrative tokens that distinguish the already-rendered phrase.
    keep_tokens = set(existing.split()) - _DROP
    if not keep_tokens <= set(returned.split()):
        return False
    return all(f" {detail} " in f" {returned} " for detail in required)


class _FastSession(requests.Session):
    def post(self, url, **kwargs):
        kwargs["timeout"] = (0.65, 0.65)
        return super().post(url, **kwargs)


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate output key")
    return result


def _request(data):
    ids = [item["id"] for item in data]
    schema = {"type": "object", "properties": {key: {"type": "string"} for key in ids},
              "required": ids, "additionalProperties": False}
    with _FastSession() as session:
        client = DeepSeekBookingClient(session=session)
        result = client.complete(structured_payload(
            client.model, prompt=_prompt(), data={"candidates": data},
            name="spoken_address_normalization", schema=schema, max_tokens=300,
        ))
    if result.status_code != 200:
        raise OSError("provider_http")
    values = json.loads(result.json()["choices"][0]["message"]["content"], object_pairs_hook=_unique)
    if not isinstance(values, dict) or set(values) != set(ids):
        raise ValueError("invalid output keys")
    return values


def _render(reply):
    """Use approved text replacements only, leaving the original presentation binding intact."""
    context = _TURN.get()
    if context is None or not reply or not reply.text:
        return reply
    phrases, diag, transcript = context
    # One exact, unique occurrence only. A label may not match a substring of a longer name.
    entries = []
    for spoken, record in phrases.items():
        if record is None:
            continue
        matches = list(re.finditer(r"(?<!\w)" + re.escape(spoken) + r"(?!\w)", reply.text))
        if len(matches) == 1:
            entries.append((matches[0].span(), spoken, record))
    entries.sort()
    entries = [entry for entry in entries if not any(
        other is not entry and entry[0][0] < other[0][1] and other[0][0] < entry[0][1] for other in entries)]
    if not entries:
        return reply
    start = monotonic()
    rendered, misses, reports = [], [], []
    serialized = json.dumps([e[2][:3] for e in entries], sort_keys=True, ensure_ascii=False)
    cohort = sha256(serialized.encode()).hexdigest()
    for n, (span, spoken, (ref, raw, pair, aliases)) in enumerate(entries):
        cache_identity = json.dumps(
            [cohort, spoken, _words(transcript), sorted(aliases) if aliases is not None else None,
             DeepSeekBookingClient.model, _prompt()], ensure_ascii=False,
        )
        key = sha256(cache_identity.encode()).hexdigest()
        value = _get(_LABELS, key)
        report = {"raw": raw, "label": value, "cache": "hit" if value else "miss", "fallback": None}
        reports.append(report)
        if value:
            if value != spoken:
                rendered.append((span, value))
        else:
            miss = str(n)
            misses.append((miss, key, span, spoken, raw, pair, aliases, report))

    failure = None
    values = {}
    if misses:
        if _SLOTS.acquire(blocking=False):
            data = [{"id": miss, **pair, "preserve_location_details": [spoken]}
                    for miss, _, _, spoken, _, pair, _, _ in misses]
            try:
                future = _POOL.submit(_request, data)
            except RuntimeError:
                _SLOTS.release()
                future = None
                failure = "capacity"
            if future is not None:
                future.add_done_callback(lambda _: _SLOTS.release())
            try:
                if future is not None:
                    values = future.result(timeout=max(0, _DEADLINE - (monotonic() - start)))
            except (TimeoutError, requests.Timeout):
                failure = "timeout"
            except (ValueError, KeyError, TypeError):
                failure = "invalid_json"
            except Exception:
                failure = "api_error"
        else:
            failure = "capacity"
    for miss, key, span, spoken, raw, pair, aliases, report in misses:
        value = values.get(miss)
        report["label"] = value if isinstance(value, str) else None
        if not failure and _valid(value, raw, spoken, pair, transcript, aliases):
            value = value.strip().rstrip(".")
            if value != spoken:
                rendered.append((span, value))
            _store(_LABELS, key, value)
        else:
            report["fallback"] = failure or "location_validation"

    text = reply.text
    for (left, right), value in sorted(rendered, reverse=True):
        text = text[:left] + value + text[right:]
    if diag:
        _LOG.info("spoken_address %s", json.dumps({
            "candidates": reports, "tts_text": clean_address_mentions(text),
            "latency_ms": round((monotonic() - start) * 1000, 1),
        }, ensure_ascii=False))
    return replace(reply, text=text) if text != reply.text else reply


def render(reply):
    """Normalization failures must never affect the business reply."""
    try:
        return _render(reply)
    except Exception:
        if active():
            _LOG.warning("spoken_address_fallback reason=internal_error")
        return reply
