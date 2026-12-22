"""Short-lived voice prompts for a verified alternative or an address landmark."""

from dataclasses import dataclass
from math import isfinite
from re import IGNORECASE, compile, escape, findall, finditer, fullmatch
from time import monotonic
from unicodedata import normalize
from uuid import uuid4

from src.gsm.address_labels import PIN_SEPARATOR, normalized_label
from src.services.voice_booking.gsm_turns import CandidateList, Presentation, SpokenChoice, VoiceReply, VoiceScope

_CHOOSE = {"chọn điểm này", "dùng điểm này", "đúng điểm này", "chọn vị trí này",
           "chon diem nay", "chon vi tri nay", "có"}
_VAGUE = {"ok", "dung roi", "dong y", "da", "vang", "duoc", "duoc roi"}
_DECLINE = {"khong", "khong duoc", "khong chon", "khong chon diem nay", "khong dung diem nay"}
_ADDRESS_ACKNOWLEDGMENTS = {"ok", "dạ", "vâng", "da", "vang"}
_ADDRESS_SOFTENERS = {"đi", "di", "nhé", "nhe", "nha", "ạ", "a"}
_EXPIRED = "Vị trí em vừa đề xuất đã hết hiệu lực. Bác cho em xin lại địa chỉ nhé."
_NUMBERED_GATE = compile(r"\bc[ổo]ng\s+(?:s[ốo]\s+)?([0-9]+[a-z]?)\b", IGNORECASE)
_GATE_DIGITS = dict(zip("một hai ba bốn năm sáu bảy tám chín".split(), range(1, 10)))
_GATE_DIGITS.update({"mốt": 1, "tư": 4, "lăm": 5})
_UNIT = "|".join(_GATE_DIGITS)
_SPOKEN_GATE = compile(
    rf"\bcổng\s+(?P<marked>số\s+)?(?P<number>(?:(?:{_UNIT})\s+mươi|mười)(?:\s+(?:{_UNIT}))?|{_UNIT})\b",
    IGNORECASE,
)
_VENUE_AFTER_GATE = compile(r"^(?:$|[,.;]|(?:của|bệnh viện|trường|đại học|học viện|sân|nhà|bến|ga|khu|chợ|công viên|bảo tàng)\b)",
                            IGNORECASE)
_DIRECTIONAL_GATE = compile(r"\bcổng\s+(?:(phía|hướng)\s+)?(đông bắc|đông nam|tây bắc|tây nam|đông|tây|nam|bắc)\b",
                            IGNORECASE)


def _name(item):
    return item.get("address", {}).get("display_address") or item["label"].partition(PIN_SEPARATOR)[0]


def map_point(item):
    address = item.get("address") or {}
    point = address.get("location")
    if not isinstance(point, dict):
        return None
    lat, lng = point.get("lat"), point.get("lng")
    if (address.get("source", "TEXT_SEARCH") == "TEXT_SEARCH"
            and all(type(n) in (int, float) and isfinite(n) for n in (lat, lng))
            and -90 <= lat <= 90 and -180 <= lng <= 180):
        return lat, lng
    return None


def distinct_places(items):
    """Compare only source-provided, exactly equal positions and names."""
    seen = set()
    result = []
    for item in items:
        point = map_point(item)
        key = (normalize("NFC", _name(item)).casefold().strip(), point)
        if point and key in seen:
            continue
        result.append(item)
        seen.add(key)
    return result


def venue_help(mode, slot, booking_for):
    if (mode, slot, booking_for) == ("BOOK", "pickup", "SELF"):
        return ("Nếu bác đang ở chỗ muốn xe đón, bác có thể bấm “Dùng vị trí hiện tại” nhé. "
                "Bác cũng có thể nói “gặp tổng đài viên”.")
    return "Bác có thể nói “gặp tổng đài viên” để được hỗ trợ nhé."


def venue_detail_response(text):
    words = normalized_label(text)
    if fullmatch(
        r"(?:(?:da|vang) )?(?:(?:toi|minh) (?:muon|can) (?:dat xe|hoi gia|tra gia) nhung )?"
        r"(?:(?:toi|minh|bac) )?(?:khong (?:biet|ro|nho|chac)"
        r"(?: (?:(?:nen )?chon |la )?(?:cong|duong|cho|diem|vi tri|phia) nao)?|khong phan biet duoc|(?:cho|diem|vi tri) nao cung duoc)"
        r"(?: dau| nua| lam| a)?", words,
    ):
        return "unknown"
    if fullmatch(r"(?:(?:da|toi|minh) )?khong(?: chon(?: (?:diem|vi tri|cho) (?:nay|do|nao)| phia (?:bac|nam|dong|tay))?)?"
                 r"(?: dau| ca| a)?", words):
        return "declined"
    return None


def numbered_access_point(label):
    match = _NUMBERED_GATE.search(label)
    if match is not None:
        number = match[1].casefold()
    else:
        match = _SPOKEN_GATE.search(label)
        if match is None:
            return None
        tail = label[match.end():].lstrip()
        # A number inside a proper name (e.g. “cổng Hai Bà Trưng”) is not a gate ID.
        if not match["marked"] and not _VENUE_AFTER_GATE.match(tail):
            return None
        if tail.partition(" ")[0].casefold() in {"trăm", "nghìn", "mươi", "mười"}:
            return None
        words = match["number"].casefold().split()
        if "mươi" in words:
            value = 10 * _GATE_DIGITS[words[0]] + (_GATE_DIGITS[words[2]] if len(words) == 3 else 0)
        elif words[0] == "mười":
            value = 10 + (_GATE_DIGITS[words[1]] if len(words) == 2 else 0)
        else:
            value = _GATE_DIGITS[words[0]]
        number = str(value)
    after = label[match.end():].strip(" ,")
    if after.casefold().startswith("của "):
        after = after[4:].lstrip()
    venue = f"{label[:match.start()].strip(' ,')} {after}".strip()
    return number, venue


def access_point(label):
    numbered = numbered_access_point(label)
    if numbered:
        return numbered
    match = _DIRECTIONAL_GATE.search(label)
    if not match:
        return None
    after = label[match.end():].lstrip()
    if not match[1] and not _VENUE_AFTER_GATE.match(after):
        return None
    after = after.strip(" ,")
    if after.casefold().startswith("của "):
        after = after[4:].lstrip()
    return match[2].casefold(), f"{label[:match.start()].strip(' ,')} {after}".strip()


def spoken_gate_query(query: str, transcript: str) -> str | None:
    """Keep a gate immediately attached to the extracted venue, using only the caller's words."""
    if access_point(query):
        return query
    venues = list(finditer(r"(?<!\w)" + escape(query) + r"(?!\w)", transcript, IGNORECASE))
    if not venues:
        return query
    for pattern in (_NUMBERED_GATE, _SPOKEN_GATE, _DIRECTIONAL_GATE):
        for gate in pattern.finditer(transcript):
            for venue in venues:
                if venue.start() < gate.end() or transcript[gate.end():venue.start()].strip().casefold() not in {"", "của"}:
                    continue
                phrase = transcript[gate.start():venue.end()]
                if access_point(phrase):
                    return phrase if len(venues) == 1 and len(phrase) <= 500 else None
    return query


def _proposal_words(transcript: str) -> str | None:
    """Return the spoken command, or None for a quoted or questioning decision."""
    text = normalize("NFKC", transcript.casefold())
    words = findall(r"[^\W_]+", text)
    while len(words) > 1 and words[-1] in _ADDRESS_SOFTENERS:
        words.pop()
    if len(words) > 1 and words[0] in _ADDRESS_ACKNOWLEDGMENTS:
        words = words[1:]
    phrase = " ".join(words)
    # Keep the tones that distinguish “dùng” from “đừng”, and “ạ” from “à”.
    folded = normalized_label(phrase)
    if (phrase in _CHOOSE or folded in _DECLINE) and (
        ".." in text or not set("?'\"“”‘’«»").isdisjoint(text)
    ):
        return None
    return folded if folded in _VAGUE or folded in _DECLINE else phrase


@dataclass
class Proposal:
    role: str
    query: str
    address: dict | None
    scope: VoiceScope
    revision: int
    expires: float
    companion: tuple[str, str, list[dict]] | None = None
    presentation: Presentation | None = None
    booking_for: str | None = None
    mode: str = "BOOK"
    lookup_match: bool = False
    last_detail: str | None = None
    rejected_menu_places: frozenset[tuple] | None = None

    def reply(self, *, lookup_miss=False):
        point = "đón" if self.role == "pickup" else "đến"
        if self.address is None:
            if self.last_detail:
                return VoiceReply(f"Em đã tra theo {self.last_detail} nhưng chưa xác minh được địa chỉ. "
                                  "Bác có thể cho em một mốc khác hoặc yêu cầu gặp tổng đài viên.",
                                  clarification=self.role, address_not_found=True)
            missing = f"Em chưa tìm thấy {self.query} trên bản đồ. " if lookup_miss else ""
            return VoiceReply(
                missing + f"Bác cho em xin tên đường hoặc một mốc gần điểm {point} được không ạ?",
                clarification=self.role if lookup_miss else None, address_not_found=lookup_miss,
            )
        if self.lookup_match:
            return VoiceReply(
                f"Dạ, em tìm thấy {self.address['display_address']}. Bác có muốn chọn đây làm điểm {point} không ạ?",
                self.presentation,
            )
        return VoiceReply(
            f"Dạ, em chưa tìm thấy {self.query} trên bản đồ. "
            f"Bác có muốn chọn {self.address['display_address']} làm điểm {point} thay thế không ạ?",
            self.presentation,
        )

    def current(self, turn, snapshot=None):
        call_matches = (turn.customer_id == self.scope.customer_id and turn.call_id == self.scope.call_id
                        and turn.audio_epoch == self.scope.audio_epoch and monotonic() < self.expires)
        return call_matches and (snapshot is None or (
            snapshot["status"] == "ACTIVE" and snapshot["audio_epoch"] == turn.audio_epoch
            and snapshot["context_revision"] == self.revision
        ))


def new_proposal(role, query, address, turn, revision, companion=None, *, booking_for=None, lookup_miss=False,
                 mode="BOOK", lookup_match=False, rejected_menu_places=None):
    scope = VoiceScope(turn.customer_id, turn.call_id, turn.audio_epoch)
    proposal = Proposal(role, query, address, scope, revision, monotonic() + 120, companion, booking_for=booking_for, mode=mode, lookup_match=lookup_match, rejected_menu_places=rejected_menu_places)
    if address is not None:
        label = address["display_address"]
        candidate = SpokenChoice(str(uuid4()), label, label)
        offered = CandidateList(uuid4(), "ADDRESS_RECOVERY", role, (), (candidate,))
        proposal.presentation = Presentation(revision, {"purpose": "ADDRESS_RECOVERY"}, candidate_list=offered)
    return proposal, proposal.reply(lookup_miss=lookup_miss)
