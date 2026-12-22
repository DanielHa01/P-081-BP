"""Bounded Vietnamese speech-act checks for the synthetic transcript suite."""
import re

from src.gsm.address_labels import normalized_label as fold

# Finite aliases for public sites in this corpus. Keep the canonical site's
# gate/address suffix. Similar names elsewhere must not collapse into one pin.
SITE_ALIASES = {
    "Ga Sài Gòn": ("Ga Hòa Hưng",),
    "Dinh Độc Lập": ("Dinh Thống Nhất",),
    "Hồ Hoàn Kiếm": ("Hồ Gươm",),
    "Nhà hát Thành phố": ("Nhà hát Thành phố Hồ Chí Minh",),
}


def site_words(text):
    normalized = " " + fold(text) + " "
    for name, aliases in SITE_ALIASES.items():
        for alias in aliases:
            normalized = normalized.replace(" " + fold(alias) + " ", " " + fold(name) + " ")
    return normalized.strip()


def spoken_question(kind, text):
    """Check the last spoken request, including polite requests without a question mark."""
    clauses = [fold(s) for s in re.split(r"[.!?;\n]+", text) if s.strip()]
    asks = [s for s in clauses if re.search(
        r"\b(nao|may|dung khong|chinh xac|dung chua|phai khong|duoc khong|dong y|xac nhan|"
        r"muon|cho em xin|cho biet|vui long|hay chon|giup em|noi ro|doc so|chon so|so thu tu|"
        r"co .* khong|co .* chua|co the .* (noi|cho|doc)|chon .* hay )\b", s)]
    if not asks:
        return False
    # Numbered choices, optional advice, and restated statements can follow the question.
    q = asks[-1]
    if kind == "route":
        return bool(re.search(r"\b(dung|chinh xac|xac nhan|phai)\b", q)
                    and not re.search(r"\b(dat (xe|chuyen)|loai xe|gia tien)\b", q))
    if kind in {"offer", "clarify_consent"}:
        return bool(re.search(r"\b(dat|goi) (xe|chuyen)|xac nhan (dat|chuyen)|dong y (voi )?phuong an", q))
    if kind in {"prices", "ask_vehicle"}:
        asks_vehicle = bool(re.search(r"\b(xe nao|loai xe|dich vu nao|phuong an nao|xe may hay|o to hay|chon xe)\b", q))
        return asks_vehicle and (kind == "prices" or not has_price(text))
    if kind == "ask_number":
        listed = re.search(r"\bs[oố] (?:1|một)\s*[:,.\-].+\bs[oố] (?:2|hai)\s*[:,.\-]", text.casefold(), re.S)
        return bool(re.search(r"\b(so (may|nao|thu tu)|thu may|chon (mot|1) hay (hai|2)|"
                              r"(noi|doc|chon|cho .{0,12}biet) (lai )?so)\b", q) and not listed)
    if kind == "choices":
        return bool(re.search(r"\b(chon|muon di|muon den|muon don|o dau|dia chi nao|diem nao|vi tri nao|"
                              r"noi so|doc so|so may)\b", q))
    if kind in {"need_pickup", "need_dropoff"}:
        return bool(re.search(r"\b(don|xuat phat)\b" if kind == "need_pickup" else r"\b(den|xuong)\b", q))
    if kind == "landmark":
        return bool(re.search(r"\b(so nha|dia chi|moc|dia danh|ten cong|ten duong|cong nao|duong nao|gan dau|vi tri cu the)\b", q))
    if kind in {"alternative", "general_place"}:
        alternative = re.search(r"\b(chon|dung|don|den|xuong|doi sang|chuyen sang|thay the)\b", q)
        permission = re.search(r"\b(muon|co .* khong|duoc khong|dong y|duoc chu|tien khong|co the)\b", q)
        polite = re.search(r"\b(bac|anh|chi|da|a|nhe|giup)\b", q)
        return bool(alternative and permission and polite)
    return False


def has_price(text):
    return bool(re.search(r"\b(dong(?! y\b)|vnd|nghin|ngan)\b", fold(text)))


def audible_amount(text, amount, *, allow_shorthand=False):
    # Values in the fixed fare card. Accept either spoken numbers or a digit rendering.
    patterns = {29000: r"(?:hai muoi chin|29) (?:nghin|ngan)|29 ?000",
                48000: r"(?:bon muoi tam|48) (?:nghin|ngan)|48 ?000"}
    if type(amount) is not int or not 0 <= amount < 2**63:
        return False
    if amount in patterns:
        return bool(re.search(r"\b(?:" + patterns[amount] + r")\b", fold(text)))
    from .transcript_fares import mentions_amount
    return mentions_amount(text, amount, allow_shorthand=allow_shorthand)


def words_match(terms, text, kind):
    said = " " + site_words(text) + " "
    spans = [said.find(" " + site_words(term) + " ") for term in terms]
    if not all(index >= 0 for index in spans):
        return False
    if kind in {"route", "offer", "fare", "alternative"} and spans[0] >= spans[1]:
        return False
    if kind == "alternative":
        before_offer = said[:spans[1]]
        return bool(re.search(r"\b(chua|khong)\b.*\b(thay|tim|tra|xac minh|xac dinh|co ket qua)\b",
                              before_offer))
    return True
