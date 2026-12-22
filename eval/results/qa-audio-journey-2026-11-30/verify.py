"""Reconcile one historical QA measurement using its frozen November 30 price card."""

import json
from collections import Counter
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
MILLION = Decimal(1_000_000)


def google_units(attempt):
    receipts = attempt["google"]
    assert all(row["result"] == "success" for row in receipts)
    stt = [row for row in receipts if row["service"] == "stt"]
    tts = [row for row in receipts if row["service"] == "tts"]
    assert len(stt) + len(tts) == len(receipts)
    return sum(row["billed_audio_seconds"] for row in stt), sum(row["requested"] for row in tts)


def cost_usd(seconds, characters, hits, misses, output):
    # The captured DeepSeek calls used the off-peak rate. The older comparison
    # is also priced at this same rate as an explicit historical scenario.
    return {
        "stt_usd": seconds * Decimal("0.016") / 60,
        "tts_usd": characters * Decimal(30) / MILLION,
        "deepseek_usd": (hits * Decimal("0.003") + misses * Decimal("0.15")
                         + output * Decimal("0.60")) / MILLION,
    }


def timing_pairs(attempt):
    times = []
    for row in attempt["timing"]:
        marks = row["client_event_offsets_ns"]
        assert row["input_oracle"] and row["prompt_scope"]
        for start, finish, field in (
            ("last_active_input_frame_sent", "first_pcm_received", "active_in_to_first_received_ms"),
            ("last_active_input_frame_sent", "first_active_pcm_received", "active_in_to_active_received_ms"),
            ("commit_sent", "first_pcm_received", "commit_to_first_received_ms"),
            ("commit_sent", "first_active_pcm_received", "commit_to_active_received_ms"),
        ):
            delta_ms = Decimal(marks[finish] - marks[start]) / MILLION
            assert delta_ms.quantize(Decimal("0.001")) == row[field]
        times.append(row["active_in_to_active_received_ms"])
    return times


def main():
    plan = (HERE / "frozen-plan.json").read_bytes()
    data = json.loads((HERE / "measurement.json").read_bytes(), parse_float=Decimal)
    run = data["new"]
    assert sha256(plan).hexdigest() == run["preflight"]["plan_sha256"]
    assert json.loads(plan)["graph_git_blob"] == run["graph_git_blob"]
    assert run["opening_balance"]["utc"] < run["first_request_utc"]
    assert not any(run["opening_balance"]["counters"].values())
    counts = Counter(row["service"] for row in run["google"])
    model, maps = run["deepseek"], run["map_receipts"]
    counts.update(model=len(model), maps=len(maps))
    assert counts == run["counts"] and counts.total() == 15
    assert all(row["status"] == 200 for row in model + maps)
    seconds, characters = google_units(run)
    prices = cost_usd(seconds, characters, sum(row["h"] for row in model),
                      sum(row["i"] - row["h"] for row in model), sum(row["o"] for row in model))
    estimates = run["rates_estimate"]
    assert all(prices[name] == estimates[name] for name in prices)
    usd = sum(prices.values())
    vnd = 50 * sum(row["trans"] for row in maps)
    assert usd == estimates["combined_usd"] and vnd == estimates["maps_vnd"]
    assert run["booking_count"] == run["client_confirmed_events"] == 0
    assert run["end_reason"] == "no_matching_frozen_next_turn"
    pairs = timing_pairs(run)
    assert len(pairs) == 2
    print(f"Current partial attempt: {counts.total()} receipts, USD {usd} + VND {vnd}, 0 bookings")
    print("Last active sent frame to first active received frame (ms):", ", ".join(map(str, pairs)))

    old = data["historical"]
    assert old["confirmed"] and old["db_counts_after_turns"] == [0, 0, 0, 1]
    seconds, characters = google_units(old)
    assert seconds == old["stt_billed_s"] and characters == old["tts_characters"]
    tokens = old["tokens"]
    prices = cost_usd(seconds, characters, tokens["hit"], tokens["miss"], tokens["out"])
    estimated = old["rates_estimate_assuming_six_single_unit_maps"]
    assert sum(prices.values()).quantize(Decimal("0.0000000001")) == estimated["combined_usd"]
    assert old["map_requests"] * 50 == estimated["maps_vnd"]
    print(f"Older completed attempt at comparison rates: USD {estimated['combined_usd']}"
          f" + VND {estimated['maps_vnd']} assuming one map transaction per request")


if __name__ == "__main__":
    main()
