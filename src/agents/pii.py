"""Mask recognized identifiers in customer text prepared for the voice LLM.

Ported from VictorUIT's guardrails-safety implementation at 4e37f2d.

Patterns cover Vietnamese phone numbers, email, citizen IDs and payment card numbers.
Placeholders are stable within a request. Restoring them in NLU output lets the graph
compare quoted evidence with the original transcript. Addresses and names are outside
the scope of these patterns.
"""

from __future__ import annotations

import json
import re
from collections import Counter

_SEPARATED_DIGIT = r"[\s.\-]?\d"
# Not inside identifiers, paths, decimals or dates: no word character, "+", "-", "/" or "." glued on either side
# (a full stop that ends the sentence is fine).
_BEFORE = r"(?<![\w+./-])"
_AFTER = r"(?![\w-]|[./]\d)"
_PATTERNS = (
    ("EMAIL", re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}(?![\w-])")),
    # Vietnamese phone: 0 or +84/84, then 9–10 digits, optionally grouped by spaces, dots or dashes.
    ("PHONE", re.compile(rf"{_BEFORE}(?:\+?84|0)(?:{_SEPARATED_DIGIT}){{8,10}}{_AFTER}")),
    # Citizen ID (CCCD, 12 digits) or payment card (13–19 digits, Luhn-valid), optionally grouped.
    ("NUMBER", re.compile(rf"{_BEFORE}\d(?:{_SEPARATED_DIGIT}){{8,18}}{_AFTER}")),
)
_OLD_ID_CONTEXT = re.compile(r"(?:cmnd|chứng minh|căn cước|cccd)\D{0,20}$", re.IGNORECASE)
PLACEHOLDER = re.compile(r"<(?:PHONE|EMAIL|ID|CARD)_[0-9]+>")


def _luhn(digits: str) -> bool:
    total = 0
    for index, char in enumerate(reversed(digits)):
        value = int(char) * (2 if index % 2 else 1)
        total += value - 9 if value > 9 else value
    return total % 10 == 0


def _kind(label: str, match: re.Match, text: str) -> str | None:
    if label == "EMAIL":
        return "EMAIL"
    digits = re.sub(r"\D", "", match.group())
    groups = [re.sub(r"\D", "", group) for group in re.split(r"[\s.\-]+", match.group().strip())]
    # People group numbers in 2–5 digits ("0912 345 678"); SVG paths, decimals and UUID parts do not.
    if len(groups) > 1 and not all(2 <= len(group) <= 5 for group in groups):
        return None
    if label == "PHONE":
        national = "0" + digits[2:] if digits.startswith("84") else digits
        if national.startswith("0") and (
            (len(national) == 10 and national[1] in "35789") or (len(national) == 11 and national[1] == "2")
        ):
            return "PHONE"
        return None
    if len(digits) == 12 and digits.startswith("0"):  # CCCD starts with a 0xx province code
        return "ID"
    if 13 <= len(digits) <= 19 and (len(groups) == 1 or all(len(group) == 4 for group in groups[:-1])) and _luhn(digits):
        return "CARD"
    if len(digits) == 9 and _OLD_ID_CONTEXT.search(text[:match.start()]):
        return "ID"
    return None


def _transform_strings(value, transform):
    if isinstance(value, str):
        return transform(value)
    if isinstance(value, dict):
        return {key: _transform_strings(item, transform) for key, item in value.items()}
    if isinstance(value, list):
        return [_transform_strings(item, transform) for item in value]
    return value


class PiiMask:
    """Mask one complete request and restore its response using the same instance."""

    def __init__(self):
        self._placeholders: dict[str, str] = {}
        self._originals: dict[str, str] = {}
        self._literals: set[str] = set()
        self._last_index: Counter[str] = Counter()
        self.counts: Counter[str] = Counter()

    def _placeholder(self, kind: str, value: str) -> str:
        if value not in self._placeholders:
            index = self._last_index[kind] + 1
            while f"<{kind}_{index}>" in self._literals:
                index += 1
            self._last_index[kind] = index
            token = f"<{kind}_{index}>"
            self._placeholders[value] = token
            self._originals[token] = value
            self.counts[kind] += 1
        return self._placeholders[value]

    def text(self, text: str) -> str:
        """Mask a single text request."""
        return self.apply(text)

    def _mask_text(self, text: str) -> str:
        for label, pattern in _PATTERNS:
            def replace(match: re.Match, label=label, source=text) -> str:
                kind = _kind(label, match, source)
                return self._placeholder(kind, match.group()) if kind else match.group()

            text = pattern.sub(replace, text)
        return text

    def apply(self, value):
        """Reserve literals across all JSON keys and values before masking values."""
        source = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        self._literals.update(PLACEHOLDER.findall(source))
        return _transform_strings(value, self._mask_text)

    def restore(self, value):
        """Put the original values back into a model response; unknown placeholders stay as they are."""
        def restore_text(text: str) -> str:
            return PLACEHOLDER.sub(lambda match: self._originals.get(match.group(), match.group()), text)

        return _transform_strings(value, restore_text)
