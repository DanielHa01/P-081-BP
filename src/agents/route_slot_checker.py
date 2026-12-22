"""Check Vietnamese pickup and dropoff roles before booking tools receive them."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from src.agents.voice_booking_graph import VoiceDecision


@dataclass(frozen=True)
class RouteSlotCheck:
    """A local decision and optional verbatim route proposal for confirmation."""

    outcome: Literal["accept", "repair", "clarify"]
    reason: str
    evidence: str | None = None
    pickup: str | None = None
    dropoff: str | None = None
    question: str | None = None


_ORIGIN = re.compile(
    r"(?P<pickup_label>\bđiểm\s+đón(?:\s+(?:là|ở|tại|sang|thành)\b|\s*:))|"
    r"(?P<pickup>\bđón(?:\s+(?:tôi|em|mình|khách))?\s+(?:ở|tại)\b)|"
    r"(?P<bare_pickup>\bđón\b)|(?P<from>\btừ\b)", re.IGNORECASE,
)
_DESTINATION = re.compile(
    r"(?P<dropoff_label>\bđiểm\s+(?:đến|trả)(?:\s+(?:là|ở|tại|sang|thành)\b|\s*:))|"
    r"(?P<dropoff>\b(?:trả|thả)(?:\s+(?:tôi|em|mình|khách))?\s+(?:ở|tại)\b)|"
    r"(?P<direction>\b(?:(?:đi|chạy|đưa(?:\s+(?:tôi|em|mình|khách))?)\s+)?(?:đến|tới|sang|về)\b)",
    re.IGNORECASE,
)
_QUOTED = re.compile(r'"[^"]+"|“[^”]+”|«[^»]+»')
_PLACE_PREFIX = re.compile(
    r"\b(?:điểm|nhà\s+hàng|cà\s+phê|quán|khách\s+sạn|cửa\s+hàng|công\s+ty|tòa\s+nhà|phố|đường|đổi)\s+$",
    re.IGNORECASE,
)
_INTRO = re.compile(
    r"(?:\b(?:dạ|vâng|ừ|cho|tôi|em|mình|anh|chị|muốn|cần|xin|hỏi|giá|cước|đi|xe|máy|ô|tô|đặt|giúp|để|sẽ|phải)\b"
    r"[\s,:]+)*", re.IGNORECASE,
)
_WAYPOINT = re.compile(
    r"\b(?:ghé|dừng(?:\s+lại)?\s+(?:ở|tại)|đi\s+qua|trước\s+khi\s+đến|"
    r"(?:rồi|sau\s+đó)\s+qua|điểm\s+(?:dừng|trung\s+gian)\s+(?:là|ở|tại))\b", re.IGNORECASE,
)
_VIA = re.compile(r"\bqua\b", re.IGNORECASE)
_TWO_PLACE_START = re.compile(r"đi\s+tới", re.IGNORECASE)
_SEQUENCE_OR_CHOICE = re.compile(r"\b(?:rồi|sau\s+đó|tiếp\s+theo|hoặc|hay|và)\b", re.IGNORECASE)
_CORRECTION = re.compile(
    r"\b(?:chứ\s+không|không\s+(?:phải|đón|trả|đến|tới|đi|từ|ghé)|"
    r"đừng\s+(?:đón|trả|đến|tới|đi|ghé)|(?:à\s+)?nhầm|ý\s+(?:tôi|mình)\s+là|"
    r"đổi\s+(?:qua|sang|thành|(?:điểm\s+(?:đón|đến|trả)\s+)?từ)|thay\s+(?:bằng|sang))\b|^không\s*,", re.IGNORECASE,
)
_TENTATIVE = re.compile(r"\b(?:hình\s+như|có\s+lẽ|chắc\s+là|tôi\s+nghĩ\s+là|không\s+chắc)\b", re.IGNORECASE)
_EXPLICIT_SLOT_RESTATEMENT = re.compile(
    r"^\s*(?:(?:dạ|vâng)[,\s]+)?(?:điểm\s+(?:đón|đến|trả)\s+(?:là|ở|tại)"
    r"|(?:đón|trả|thả)(?:\s+(?:tôi|em|mình|khách))?\s+(?:ở|tại))\s+", re.IGNORECASE,
)
_VEHICLE = r"(?:xe\s+máy|(?:xe\s+)?ô\s+tô|xe\s+hơi)"
_SLOT_END = re.compile(
    r"(?:[,\s]+(?:rồi|và|sau\s+đó|giúp\s+(?:tôi|em|mình)|được\s+không|nha|nhé|ạ|"
    rf"bằng\s+{_VEHICLE}|"
    rf"(?:(?:thì|giá|hết|mất)\s+)*bao\s+nhiêu(?:\s+tiền)?(?:\s+{_VEHICLE})?))+$", re.IGNORECASE,
)
_PUNCTUATION = " \t\r\n,.;:!?–—"
_ADDRESS_BOUNDARY = re.compile(r"[.!?;]|\b(?:nhưng|còn)\b", re.IGNORECASE)
_ADDRESS_CORRECTION = re.compile(r"\b(?:nhầm|ý\s+(?:tôi|mình)\s+là)\b", re.IGNORECASE)
_ADDRESS_NEGATION = re.compile(
    r"\b(?:không\s+(?:(?:cần|muốn|phải)\s+)?(?:đổi|sửa|thay|đón|đến|đi|trả|từ)|chứ\s+không|đừng)\b",
    re.IGNORECASE,
)
_ADDRESS_CUE_PREFIX = re.compile(
    r"\b(?:không(?:\s+(?:cần|muốn|phải|đổi|sửa|thay))*|đừng|hình\s+như|có\s+lẽ|chắc\s+là)\s*$",
    re.IGNORECASE,
)
_ADDRESS_ALTERNATIVE = re.compile(r"\b(?:hoặc|hay\s+là|hay)\b", re.IGNORECASE)
_ADDRESS_FARE = re.compile(r"\b(?:giá|cước)\s+(?:khoảng|bao\s+nhiêu)\b|\bbao\s+nhiêu\s+tiền\b", re.IGNORECASE)
_ROUTE_RESTATEMENT = "Bác nói lại giúp em điểm đón và điểm đến theo thứ tự nhé."
_WAYPOINT_QUESTION = (
    "Em nghe bác muốn ghé một điểm trung gian. Nếu đi thẳng, bác cho em xin điểm đón và điểm đến nhé. "
    "Nếu cần ghé, em có thể nối bác với tổng đài viên."
)


def _markers(pattern: re.Pattern[str], text: str) -> Iterator[re.Match[str]]:
    quoted = list(_QUOTED.finditer(text))
    for match in pattern.finditer(text):
        if any(span.start() < match.start() < span.end() for span in quoted):
            continue
        if match.lastgroup in {None, "from", "bare_pickup", "direction"} and _PLACE_PREFIX.search(text[:match.start()]):
            continue
        # A house number can directly precede the street name, as in “31 Từ Hoa”.
        if match.lastgroup == "from":
            suffix = text[match.end():]
            if re.search(r"\b\d+[a-z]?\s+$", text[:match.start()], re.IGNORECASE) and re.match(r"\s+hoa\b", suffix, re.I):
                continue
            if (re.match(r"\s+(?:liêm|sơn)\b", suffix, re.IGNORECASE)
                    and re.search(r"\b(?:nam|bắc|từ|ở|tại|đến|tới|quận|thị xã|thành phố)\s+$", text[:match.start()], re.I)):
                continue
        yield match


def supports_route_query(transcript: str, slot: str, query: str, evidence: str) -> bool:
    """Veto conflicting role cues, corrections and polarity without rewriting an address."""
    if _place(query) != query or _ADDRESS_FARE.search(query) or next(_markers(_WAYPOINT, transcript), None):
        return False
    origins = list(_markers(_ORIGIN, transcript))
    destinations = [
        marker for marker in _markers(_DESTINATION, transcript)
        if not any(origin.start() <= marker.start() < origin.end() for origin in origins)
    ]
    if destinations and _mentions_via(transcript, origins[0] if origins else None, destinations[-1]):
        return False
    markers = sorted([*(("pickup", match) for match in origins), *(("dropoff", match) for match in destinations)],
                     key=lambda item: (item[1].start(), -item[1].end()))
    boundaries = list(_ADDRESS_BOUNDARY.finditer(transcript))
    for excerpt in re.finditer(re.escape(evidence), transcript):
        for located in re.finditer(re.escape(query), evidence):
            start, end = excerpt.start() + located.start(), excerpt.start() + located.end()
            if ((start and transcript[start - 1].isalnum() and query[0].isalnum())
                    or (end < len(transcript) and transcript[end].isalnum() and query[-1].isalnum())):
                continue
            left = max((match.end() for match in boundaries if match.end() <= start), default=0)
            right = min((match.start() for match in boundaries if match.start() >= end), default=len(transcript))
            preceding = [(role, match) for role, match in markers if left <= match.start() and match.end() <= start]
            if preceding and preceding[-1][0] != slot:
                continue
            if any(start <= match.start() < end for _, match in markers):
                continue
            following = next((item for item in markers if end <= item[1].start() < right), None)
            if not preceding and slot == "dropoff" and following and following[1].lastgroup == "direction":
                continue
            if len(preceding) > 1:
                prior_role, prior = preceding[-2]
                role_start = preceding[-1][1].start()
                left = prior.end()
                if prior_role != slot:
                    separator = transcript.rfind(",", left, role_start)
                    if separator >= 0:
                        left = separator + 1
                    else:
                        cue = _ADDRESS_CUE_PREFIX.search(transcript[left:role_start])
                        left = left + cue.start() if cue else role_start
            if following:
                right = following[1].start()
            before, after = transcript[left:start], transcript[end:right]
            before = _ADDRESS_CORRECTION.split(before)[-1]
            if (_ADDRESS_NEGATION.search(before) or _ADDRESS_CORRECTION.search(after)
                    or _TENTATIVE.search(before + " " + after) or _ADDRESS_ALTERNATIVE.search(before + " " + after)):
                continue
            return True
    return False


def _place(text: str) -> str | None:
    text = _SLOT_END.sub("", text.strip(_PUNCTUATION)).strip(_PUNCTUATION)
    if _QUOTED.fullmatch(text):
        text = text[1:-1].strip()
    return text if 0 < len(text) <= 500 and any(char.isalnum() for char in text) else None


def _same(place: str | None, proposed: str | None) -> bool:
    return " ".join((place or "").casefold().split()) == " ".join((proposed or "").casefold().split())


def _clarify(text: str, reason: str, *, question: str = _ROUTE_RESTATEMENT) -> RouteSlotCheck:
    return RouteSlotCheck("clarify", reason, evidence=text, question=question)


def _mentions_via(text: str, origin: re.Match[str] | None, destination: re.Match[str]) -> bool:
    for marker in _markers(_VIA, text):
        if marker.start() >= destination.end():
            start, end = destination.end(), len(text)
        elif origin and origin.end() <= marker.start() < destination.start():
            start, end = origin.end(), destination.start()
        else:
            continue
        if _place(text[start:marker.start()]) and _place(text[marker.end():end]):
            return True
    return False


def _two_place_proposal(
    text: str, decision: VoiceDecision, first: re.Match[str], second: re.Match[str],
) -> RouteSlotCheck | None:
    """Ask about a grounded 'đi tới A đến B' pair before assigning either role."""
    if (_TWO_PLACE_START.fullmatch(first.group()) is None or second.group().casefold() != "đến"
            or not _INTRO.fullmatch(text[:first.start()]) or decision.get("action") == "REJECT"):
        return None
    if _mentions_via(text, first, second):
        return _clarify(text, "waypoint", question=_WAYPOINT_QUESTION)
    if next(_markers(_SEQUENCE_OR_CHOICE, text[first.end():]), None):
        return None
    pickup = _place(text[first.end():second.start()])
    dropoff = _place(text[second.end():])
    if not pickup or not dropoff or min(len(pickup), len(dropoff)) < 2 or _same(pickup, dropoff):
        return None

    grouped = _place(text[first.end():])
    raw_pickup = _place(decision.get("pickup") or "")
    raw_dropoff = _place(decision.get("dropoff") or "")
    grouped_match = bool(grouped) and (
        (raw_pickup is None and _same(raw_dropoff, grouped))
        or (raw_dropoff is None and _same(raw_pickup, grouped))
    )
    if not grouped_match and not (_same(raw_pickup, pickup) and _same(raw_dropoff, dropoff)):
        return None
    return RouteSlotCheck(
        "clarify", "ambiguous_route_proposal", evidence=text, pickup=pickup, dropoff=dropoff,
        question=f"Ý bác là đón ở {pickup} và đến {dropoff}, đúng không ạ?",
    )


def _compare_proposal(
    decision: VoiceDecision, text: str, *, pickup: str | None = None, dropoff: str | None = None,
) -> RouteSlotCheck:
    if decision.get("candidate_number") is not None:
        return RouteSlotCheck("repair", "explicit_address_over_choice", evidence=text, pickup=pickup, dropoff=dropoff)
    if _same(pickup, decision.get("pickup")) and _same(dropoff, decision.get("dropoff")):
        return RouteSlotCheck("accept", "roles_match", evidence=text, pickup=pickup, dropoff=dropoff)
    return RouteSlotCheck("repair", "role_mismatch", evidence=text, pickup=pickup, dropoff=dropoff)


def check_route_slots(transcript: str, decision: VoiceDecision) -> RouteSlotCheck:
    """Verify or propose grounded route roles, with no provider or booking side effects."""
    if decision.get("intent") in {"LOOKUP", "REBOOK", "HANDOFF", "OTHER"}:
        return RouteSlotCheck("accept", "outside_route")
    text = transcript.strip()
    origins = list(_markers(_ORIGIN, text))
    destinations = [
        marker for marker in _markers(_DESTINATION, text)
        if not any(origin.start() <= marker.start() < origin.end() for origin in origins)
    ]
    pickup, dropoff = decision.get("pickup"), decision.get("dropoff")
    if (pickup or dropoff or origins or destinations) and next(_markers(_CORRECTION, text), None):
        return _clarify(text, "route_correction", question="Bác muốn đổi điểm đón hay điểm đến ạ?")
    if next(_markers(_WAYPOINT, text), None):
        return _clarify(text, "waypoint", question=_WAYPOINT_QUESTION)
    if len(destinations) > 1:
        if len(destinations) == 2 and not origins:
            if proposal := _two_place_proposal(text, decision, *destinations):
                return proposal
        return _clarify(text, "multiple_destinations")

    origin = origins[0] if origins else None
    if destinations:
        destination = destinations[0]
        if _mentions_via(text, origin, destination):
            return _clarify(text, "waypoint", question=_WAYPOINT_QUESTION)
        end = _place(text[destination.end():])
        before = text[:destination.start()]
        if not end:
            return _clarify(text, "incomplete_route")
        if origin and origin.start() < destination.start():
            if any(
                marker.start() < destination.start()
                and (marker.lastgroup != "from" or text[origin.end():marker.start()].rstrip().endswith(","))
                for marker in origins[1:]
            ):
                return _clarify(text, "multiple_pickups")
            start = _place(text[origin.end():destination.start()])
            if not start or _same(start, end):
                return _clarify(text, "incomplete_route")
            if _TENTATIVE.search(text[:origin.start()]):
                return RouteSlotCheck(
                    "clarify", "tentative_route", evidence=text, pickup=start, dropoff=end,
                    question=f"Ý bác là đón ở {start} và đến {end}, đúng không ạ?",
                )
            return _compare_proposal(decision, text[origin.start():], pickup=start, dropoff=end)

        if destination.lastgroup != "direction" or _INTRO.fullmatch(before):
            return _compare_proposal(decision, text[destination.start():], dropoff=end)
        introduction = _INTRO.match(before)
        without_intro = before[introduction.end():] if introduction else before
        if (_same(_place(before), pickup) or _same(_place(without_intro), pickup)) and _same(end, dropoff):
            return RouteSlotCheck("accept", "grounded_implicit_pair", evidence=text, pickup=pickup, dropoff=dropoff)
        if pickup and dropoff:
            return _clarify(text, "unverified_direction")

    fare_from = (origin and origin.lastgroup == "from" and not destinations and decision.get("intent") == "FARE"
                 and _INTRO.fullmatch(text[:origin.start()]))
    if fare_from and len(origins) > 1:
        return _clarify(text, "multiple_pickups")
    if origin and (origin.lastgroup in {"pickup", "pickup_label"} or fare_from):
        start = _place(text[origin.end():])
        if not start:
            return _clarify(text, "incomplete_route")
        if fare_from and _TENTATIVE.search(text):
            return _clarify(text, "tentative_route")
        return _compare_proposal(decision, text[origin.start():], pickup=start)

    if pickup and dropoff:
        return _clarify(text, "unverified_direction")
    return RouteSlotCheck("accept", "no_explicit_route")


def explicit_address_restatement(transcript: str) -> dict[str, str]:
    """Extract one clearly labeled address after a lookup or clarification failed."""
    if (not _EXPLICIT_SLOT_RESTATEMENT.match(transcript) or _TENTATIVE.search(transcript)
            or _ADDRESS_ALTERNATIVE.search(transcript)
            or re.search(r"\bkhông\s+biết\b", transcript, re.IGNORECASE)):
        return {}
    if len(list(_markers(_ORIGIN, transcript))) + len(list(_markers(_DESTINATION, transcript))) != 1:
        return {}
    checked = check_route_slots(transcript, {"intent": "CONTINUE"})
    if checked.outcome != "repair":
        return {}
    if checked.pickup and not checked.dropoff:
        return {"pickup": checked.pickup}
    if checked.dropoff and not checked.pickup:
        return {"dropoff": checked.dropoff}
    return {}
