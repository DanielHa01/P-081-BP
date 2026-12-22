"""Check spoken evidence for route consent and booking refusals."""

import re
from unicodedata import normalize

_AMBIGUOUS_MARKS = frozenset("?？\"'“”‘’«»‹›„‟`…[]")
_ELLIPSIS = re.compile(r"\.(?:\s*\.)+")
_QUESTION = re.compile(r"(?:^|[,.;!])\s*(?:(?:dạ|vâng)\s+)?có\s+(?:đặt|chốt|xác nhận)\b")
_POLITE_END = r"(?: (?:ạ|nhé|nha|nhá|vậy|bác|anh|chị|ơi))*$"
_QUESTION_TAIL = re.compile(
    rf"\b(?:hả|hử|ư|à|chưa|hay sao|phải không|bao nhiêu(?: tiền)?|ở đâu|thế nào|bao giờ|khi nào){_POLITE_END}",
)
_FILLERS = frozenset({"a", "lô", "alô", "à", "ờ", "ừm", "ờm", "hmm", "um", "dạ", "ạ", "nhé", "nha"})
_ASR_CONFUSIONS = {"co", "cô", "đá có"}
_BARE_NUMBER = re.compile(r"(?:(?:có|số|chọn) )?(?:\d+|một|hai|ba|bốn|năm|sáu|bảy|tám|chín|mười)")
_THANKS_ONLY = re.compile(r"(?:(?:tôi|mình|em|cháu|con|xin) )*cảm ơn(?: (?:bạn|anh|chị|em|bác|nhiều|lắm))*")
_NO_ROUTE_EDIT = re.compile(r"[,;.]\s*không (?:cần|phải) (?:thay đổi|đổi|sửa)(?: gì)?(?: cả)?(?: ạ| nhé| nha)?[.!]?$")
_SELF_BENEFICIARY = re.compile(r"\b(?:đặt|chốt) (?:\w+ ){0,6}cho (?:tôi|mình)\b|\bcho (?:tôi|mình) đi\b")
_STOP_SUBJECT = r"(?:(?:tôi|mình|em|bác) )?"
_STOP_LEAD = rf"(?:không, )?(?:(?:dạ|thôi) )?{_STOP_SUBJECT}"
_STOP_TAIL = r"(?: (?:nữa|ạ|nhé|nha|đi))*"
_STOP_REQUEST = re.compile(
    rf"{_STOP_LEAD}(?:(?:không|đừng|khỏi|không cần|không muốn) (?:đặt|chốt) (?:xe|nữa)"
    rf"|(?:dừng|bỏ|hủy|huỷ) (?:việc đặt xe|yêu cầu đặt xe)|khỏi đặt|không đồng ý đặt chuyến"
    rf"|thôi bỏ đi|hủy đi|huỷ đi|thôi khỏi|không cần nữa){_STOP_TAIL}"
)
_STOP_OFFER = re.compile(
    # STT may repeat the leading refusal or omit its pauses. This still needs the offer receipt.
    rf"(?:không,? )*(?:(?:dạ|thôi),? )?{_STOP_SUBJECT}"
    r"(?:(?:không|đừng|khỏi|không cần|không muốn|không đồng ý) (?:đặt|chốt) chuyến(?: xe)? (?:này|đó)"
    rf"|(?:dừng|bỏ|hủy|huỷ) yêu cầu đặt chuyến này){_STOP_TAIL}"
)
_SHORT_REFUSAL = re.compile(
    r"(?:dạ )?(?:(?:tôi |mình )?không đồng ý|không|thôi|thôi bỏ đi|dừng lại)(?: (?:ạ|nhé|nha|đâu))*"
)

_VETOES = (
    ("negation_or_stop", re.compile(
        r"\b(?:không|khong|chưa|chua|đừng|dừng|khoan|hủy|huỷ|huy|từ chối|tu choi|thôi bỏ|thôi khỏi|khỏi đặt|bỏ đi)\b|"
        rf"\bthôi{_POLITE_END}",
    )),
    ("condition", re.compile(
        r"\b(?:nếu|giả sử|chỉ khi|trừ khi|sau khi|hễ|miễn|với điều kiện|chừng nào|tùy)\b|"
        r"\b(?:giá|phí|xe|tuyến|điểm đón)(?: \w+){0,7} thì "
        r"(?:(?:tôi|mình|em|cứ|sẽ) )*(?:đặt|chốt|đồng ý|tiến hành)\b",
    )),
    ("uncertainty", re.compile(
        r"\b(?:có lẽ|hình như|chắc là|có thể|cân nhắc|để xem|để tôi xem|suy nghĩ|chờ|đợi|từ từ)\b|\bnhưng$",
    )),
    ("reported_speech", re.compile(
        r"\b(?:trích|nhắc lại|đọc lại|nói rằng|nói là|bảo|hỏi)\b|"
        r"\bnói (?:(?:tôi|mình|anh|chị|em) )?(?:đồng ý|xác nhận|đặt|chốt)\b",
    )),
    ("edit", re.compile(
        r"\b(?:đổi|sửa|thay đổi|thay bằng|chuyển sang|đặt lại|đặt hộ|đặt giùm cho|thêm điểm|ghé|đi qua)\b|"
        r"\b(?:đặt|chốt) (?:\w+ ){0,6}cho (?:người khác|người đó|khách|chị|anh|bác|em|con)\b|"
        r"\b(?:đặt|chốt) (?:\w+ ){0,6}giúp (?:chị|anh|bác|em|con|người khác)\b",
    )),
    ("different_scope", re.compile(
        r"\b(?:đặt|chốt) (?:bàn|phòng|vé|lịch)\b|\b(?:chọn số|gặp tổng đài|gặp nhân viên)\b|"
        r"^(?:nhà hát|ga|phố|đường|quận)\b",
    )),
)


def booking_offer_declined(transcript: str, *, heard_offer: bool) -> bool:
    """A refusal about a particular offer needs its playback. A call-wide stop is explicit."""
    text = normalize("NFKC", transcript).casefold().strip()
    if not _AMBIGUOUS_MARKS.isdisjoint(text) or _ELLIPSIS.search(text):
        return False
    # A comma after a filler is harmless. Between clauses it can reverse the meaning.
    wording = " ".join(re.sub(r"^(dạ|thôi),\s*", r"\1 ", text.rstrip(".!")).split())
    return bool(_STOP_REQUEST.fullmatch(wording)
                or (heard_offer and (_STOP_OFFER.fullmatch(wording) or _SHORT_REFUSAL.fullmatch(wording))))


def route_consent_veto(transcript: str, *, booking_for: str | None) -> str | None:
    """Return a reason that prevents a transcript from confirming both route roles."""
    text = normalize("NFKC", transcript).casefold().strip()
    if not _AMBIGUOUS_MARKS.isdisjoint(text) or _ELLIPSIS.search(text):
        return "ambiguous_punctuation"
    words = " ".join(re.findall(r"[^\W_]+", text))
    if _QUESTION.search(text) or _QUESTION_TAIL.search(words):
        return "question"
    # A trailing denial of edits qualifies the preceding answer to the route question.
    words = " ".join(re.findall(r"[^\W_]+", _NO_ROUTE_EDIT.sub("", text)))
    content = " ".join(word for word in words.split() if word not in _FILLERS)
    if not content or content in _ASR_CONFUSIONS or _BARE_NUMBER.fullmatch(content) or _THANKS_ONLY.fullmatch(content):
        return "non_substantive"
    if content == "có" or re.search(r"\b(?:sai|nhầm|ngược|nhưng)\b", words):
        return "unclear_route"
    pickup = "điểm đón" in words
    dropoff = "điểm đến" in words or "điểm trả" in words
    if re.search(r"\b(?:chỗ|điểm|địa chỉ|nơi) (?:này|đó|đấy|ấy)\b", words) and not re.search(
        r"\b(?:cả hai|hai (?:điểm|chỗ|địa điểm|địa chỉ))\b", words
    ):
        return "one_location_only"
    if re.fullmatch(r"(?:dạ |vâng )?(?:đúng (?:địa chỉ|chỗ|điểm)(?: rồi)?|(?:địa chỉ|chỗ đó) "
                    r"(?:thì )?đúng(?: rồi)?)(?: ạ)?", words):
        return "one_location_only"
    if pickup != dropoff and not re.search(r"\b(?:cả hai|hai (?:điểm|chỗ|địa điểm))\b", words):
        return "one_location_only"
    for reason, pattern in _VETOES:
        if pattern.search(words):
            return reason
    if booking_for != "SELF" and _SELF_BENEFICIARY.search(words):
        return "edit"
    return None
