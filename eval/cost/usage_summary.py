"""Summarize an isolated Google voice receipt ledger with optional model-specific QA prices."""

import argparse
import hashlib
import json
import math
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

# GoogleVoiceUsage writes requested TTS characters on reserve, provider-billed STT seconds on success.
UNITS = {"stt": ("billed_audio_seconds", "stt_per_second"), "tts": ("requested_characters", "tts_per_character")}


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * fraction
    low = int(position)
    high = min(low + 1, len(ordered) - 1)
    return round(ordered[low] + (ordered[high] - ordered[low]) * (position - low), 1)


def nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def pair_attempts(rows):
    attempts = {}
    for row in rows:
        attempt, service, model, status = (row[key] for key in ("attempt_id", "service", "model", "status"))
        if (not isinstance(attempt, str) or not attempt or not isinstance(model, str) or not model
                or row.get("provider", "google") != "google" or service not in UNITS
                or status not in ("reserved", "success", "error")):
            raise ValueError("Invalid Google usage receipt")
        group, receipts = attempts.setdefault(attempt, ((service, model), {}))
        phase = "reservation" if status == "reserved" else "terminal"
        if group != (service, model) or (phase in receipts and receipts[phase] != row):
            raise ValueError("Conflicting receipts for one attempt")
        receipts[phase] = row
    groups = defaultdict(list)
    for group, receipts in attempts.values():
        groups[group].append(receipts)
    return groups


def summarize_group(service, model, attempts, card):
    completed = errors = missing_reservation = missing_units = 0
    units, latency = [], []
    for attempt in attempts:
        terminal = attempt.get("terminal")
        if terminal is None:
            continue
        completed += 1
        reservation = attempt.get("reservation")
        missing_reservation += reservation is None
        if terminal["status"] == "error":
            errors += 1
            continue
        if nonnegative(terminal.get("latency_ms")):
            latency.append(terminal["latency_ms"])
        if reservation is None:
            continue
        if service == "stt":
            quantity = terminal.get("billed_audio_seconds")
        else:
            quantity = reservation.get("requested_units")
            if type(quantity) is not int or quantity <= 0:
                quantity = None
        if nonnegative(quantity):
            units.append(quantity)
        else:
            missing_units += 1

    unit, price_key = UNITS[service]
    rate = card["unit_prices"].get(price_key) if card else None
    known_units = sum(units) if units else None
    subtotal = float(Decimal(str(known_units)) * Decimal(str(rate))) if units and rate is not None else None
    return {
        "service": service, "model": model, "attempts": len(attempts), "completed": completed,
        "pending": len(attempts) - completed, "errors": errors, "missing_reservation": missing_reservation,
        "missing_units_on_matched_success": missing_units, "with_known_units": len(units),
        "unit": unit, "known_units": known_units,
        "usd_per_unit": rate, "price_revision": card["price_revision"] if card else None,
        "known_subtotal_usd": subtotal, "complete_estimate_usd": subtotal if len(units) == len(attempts) else None,
        "successful_adapter_attempt_ms": {
            "n": len(latency), "p50": percentile(latency, 0.50), "p95": percentile(latency, 0.95),
        },
    }


def summarize(rows, cards=None):
    cards = cards or {}
    for model, card in cards.items():
        if (not model or not isinstance(card, dict) or set(card) != {"currency", "price_revision", "unit_prices"}
                or card["currency"] != "USD" or not isinstance(card["price_revision"], str)
                or not card["price_revision"].strip() or not isinstance(card["unit_prices"], dict)
                or not all(nonnegative(value) for value in card["unit_prices"].values())):
            raise ValueError("Invalid USD model price card")
    groups = pair_attempts(rows)
    items = [summarize_group(service, model, attempts, cards.get(model))
             for (service, model), attempts in sorted(groups.items())]
    subtotals = [item["known_subtotal_usd"] for item in items if item["known_subtotal_usd"] is not None]
    known = float(sum(Decimal(str(value)) for value in subtotals)) if subtotals else None
    complete = bool(items) and all(item["complete_estimate_usd"] is not None for item in items)
    return {"groups": items, "latency_quantile_method": "linear_interpolation", "currency": "USD", "known_subtotal_usd": known,
            "complete_estimate_usd": known if complete else None}


def read_cards(bindings):
    cards = {}
    for model, filename in bindings:
        if model in cards:
            raise ValueError("Duplicate price card for the same model")
        cards[model] = json.loads(Path(filename).read_text(encoding="utf-8-sig"))
    return cards


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", required=True, action="append", type=Path, metavar="FILE",
                        help="one GoogleVoiceUsage JSONL from the QA cohort")
    parser.add_argument("--price-card", action="append", nargs=2, metavar=("MODEL", "FILE"), default=[],
                        help="release USD price card for this exact model (repeat for other models)")
    args = parser.parse_args(argv)
    if len(args.ledger) != 1:
        parser.error("--ledger must be supplied exactly once")
    raw = args.ledger[0].read_bytes()
    rows = [json.loads(line) for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
    report = summarize(rows, read_cards(args.price_card))
    report["ledger_sha256"] = hashlib.sha256(raw).hexdigest()
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
