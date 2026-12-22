"""Recompute the reported quantities from the sanitized local export with the Python stdlib."""

import hashlib
import json
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

directory = Path(__file__).parent
plan = json.loads((directory / "freeze.json").read_bytes())
data = json.loads((directory / "measurement.json").read_bytes())


def check(ok, what):
    if not ok:
        raise ValueError(what)


def format_usd(x):
    return str(x.quantize(Decimal("0.0000000001")))


check(data["freeze_sha256"] == hashlib.sha256((directory / "freeze.json").read_bytes()).hexdigest(), "prospective plan")
check(sum(y["bookings"] for y in data["historical"].values()) == 0, "historical failures")


def score(journey):
    events = journey["events"]

    def events_at(stage):
        return [event for event in events if event["stage"] == stage]

    def time_ns(event):
        return event["ns_after_first_input"]

    turns = []
    for (turn_number, send), start in zip(enumerate(events_at("send"), 1), events_at("first_input"), strict=True):
        check(start["turn"] == turn_number, "client turn scope")

        def single(stage):
            matches = [x for x in events_at(stage) if x.get("turn") == turn_number]
            check(len(matches) <= 1, stage)
            return matches[0] if matches else None

        last_input, commit, first_pcm, active_pcm, response, asr = [
            single(key) for key in ("last_active_input", "commit", "first_pcm", "active_pcm", "observed", "asr")
        ]
        if response is not None and first_pcm and active_pcm:
            check(response["response"] == active_pcm["response"] == first_pcm["response"], "response scope")
        if first_pcm and active_pcm:
            check(
                time_ns(first_pcm) <= time_ns(active_pcm) and first_pcm["response"] == active_pcm["response"],
                "PCM pair",
            )
        if last_input and commit:
            check(time_ns(start) <= time_ns(last_input) <= time_ns(commit), "input scope")

        def elapsed(x, y):
            return round((time_ns(y) - time_ns(x)) / 1e6, 3) if x and y else None

        turns.append(
            dict(
                input=send["key"],
                turn=turn_number,
                recognized_as_intended=asr.get("meaning_match") if asr else None,
                first_pcm_ms=elapsed(last_input, first_pcm),
                active_pcm_ms=elapsed(last_input, active_pcm),
                commit_to_active_ms=elapsed(commit, active_pcm),
                active_chunk_index=active_pcm["index"] if active_pcm else None,
                response_frames=response["frames"] if response else None,
            )
        )
    snapshot = events_at("sql")[-1]
    outcome = events_at("outcome")[-1]
    success = events_at("success_pcm")
    proof = events_at("booking_proof")
    check(snapshot["calls"] == 1 and snapshot["bookings"] == outcome["bookings"], "SQL")
    played = False
    if success:
        ack = journey["terminal_host_ack"]
        event = success[0]
        check(
            len(success) == len(ack) == len(proof) == 1
            and event["acked"]
            and event["response"] == ack[0]["response"]
            and ack[0]["index"] + 1 == event["frames"]
            and ack[0]["status"] == "ENDED"
            and ack[0]["turn"] == turns[-1]["turn"]
            and events_at("active_pcm")[-1]["response"] == event["response"],
            "terminal acknowledgement",
        )
        booking = proof[0]
        check(
            snapshot["bookings"] == 1
            and booking["presentation_seq"] < booking["final_seq"] < booking["booked_seq"]
            and booking["status"] == "CONFIRMED"
            and booking["category"] == "MOTORBIKE"
            and turns[-1]["input"] == "book_explicit",
            "consent chain",
        )
        played = True
        menu = journey["menu_receipts"]
        check(
            len(menu) == len(events_at("bound_menu"))
            and all(
                all(
                    x[k]
                    for k in (
                        "same_current_menu_and_response",
                        "same_revision",
                        "ordered_ids_equal",
                        "chosen_equals_heard_ordinal",
                    )
                )
                for x in menu
            ),
            "scoped menu",
        )
        selection = journey["vehicle_and_consent"]
        check(selection and selection["same_quote"] and selection["same_option"], "scoped quote and option")
    for endpoint in events_at("bound_endpoint") + events_at("bound_menu"):
        permitted = plan["endpoints"][endpoint["slot"]]
        check(endpoint["ref"] in permitted["refs"] and endpoint["label"] in permitted["labels"], "approved pin")
    return {
        "turns": turns,
        "sql": {k: snapshot[k] for k in ("calls", "quotes", "offers", "bookings")},
        "stop": outcome["reason"],
        "fare_vnd": proof[0]["fare"] if proof else None,
        "consent_seq": [proof[0][k] for k in ("presentation_seq", "final_seq", "booked_seq")] if proof else None,
        "digital_success_played": played,
        "success_pcm_frames": success[0]["frames"] if played else None,
        "first_input_to_success_receipt_ms": round(time_ns(success[0]) / 1e6, 3) if played else None,
        "first_input_to_booking_updated_ms": round(time_ns(events_at("booking_event")[-1]) / 1e6, 3)
        if events_at("booking_event")
        else None,
        "first_input_to_client_sql_ms": round(time_ns(snapshot) / 1e6, 3),
        "pins": [{k: event[k] for k in ("slot", "label", "ref")} for event in events_at("bound_endpoint")],
        "menu": [{k: event[k] for k in ("slot", "ordinal", "choices", "purpose")} for event in events_at("bound_menu")],
    }


rehearsal = score(data["rehearsal"])
live = score(data["live"])
check(rehearsal["digital_success_played"], "rehearsal")
receipts = data["receipts"]
wire = receipts["wire"]
google = receipts["google"]
reserved = Counter(x["service"] for x in wire if x["kind"] == "reserve")
check(not any(receipts["opening_balance"].values()) and receipts["paid_prep"] == 0, "zero prep")
maps = [x for x in wire if x["kind"] == "map_result"]
models = [x for x in wire if x["kind"] == "model_result"]
complete = Counter(
    {
        service: sum(r["service"] == service and r.get("status") == "success" for r in google)
        for service in ("tts", "stt")
    }
)
complete.update({"maps": sum(x["status"] == 200 for x in maps), "model": sum(x["status"] == 200 for x in models)})
check(
    all(complete[service] <= reserved[service] for service in complete)
    and len(models) == receipts["model_usage_ledger_count"],
    "one terminal receipt per reservation",
)
for service, results in [("maps", maps), ("model", models)]:
    check(
        len({x["seq"] for x in results}) == len(results) and all(1 <= x["seq"] <= reserved[service] for x in results),
        "unique numbered service receipt",
    )
stt = [x for x in google if x["service"] == "stt"]
tts = [x for x in google if x["service"] == "tts"]
missing_billed_durations = sum(x.get("billed_audio_seconds") is None for x in stt)
fees = {
    "stt": sum(Decimal(str(x["billed_audio_seconds"])) for x in stt if x.get("billed_audio_seconds") is not None)
    * Decimal(".016")
    / 60,
    "tts": sum(x["requested_units"] for x in tts if x.get("status") == "success") * Decimal(".00003"),
    "model": Decimal(0),
}
for row in models:
    hour = datetime.fromisoformat(row["utc"]).hour
    check(10 <= hour < 24, "observations outside any peak UTC window")
    fees["model"] += (
        Decimal(".003") * row["h"] + Decimal(".15") * (row["i"] - row["h"]) + Decimal(".60") * row["o"]
    ) / 1_000_000
missing = {service: reserved[service] - complete[service] for service in ("stt", "tts", "model", "maps")}
complete_estimate = not any(missing.values()) and missing_billed_durations == 0
usd = sum(fees.values())
vnd = sum(x["trans"] for x in maps if x["status"] == 200) * 50
check(usd <= Decimal(".118158") and vnd <= 800 and reserved["maps"] <= 16, "frozen caps")
fleet = data["fleet_observations"]
check(fleet and all(x["fleet"] == 48 and x["non_sim_fleet"] == 0 for x in fleet), "seeded simulated fleet")
print(
    json.dumps(
        {
            "offline_stop": rehearsal["stop"],
            "live": live,
            "submitted": dict(reserved),
            "receipted": dict(complete),
            "missing_receipts": missing,
            "stt_missing_duration": missing_billed_durations,
            "map_operations": dict(Counter(x["operation"] for x in maps)),
            "model_stages": dict(Counter(x["stage"] for x in models)),
            "model_input": sum(x["i"] for x in models),
            "model_cached_input": sum(x["h"] for x in models),
            "model_output": sum(x["o"] for x in models),
            "stt_billed_seconds": sum(x.get("billed_audio_seconds") or 0 for x in stt),
            "tts_chars": sum(x["requested_units"] for x in tts),
            "cost_estimate_usd_by_service": {k: format_usd(v) for k, v in fees.items()},
            "complete_estimate_usd": format_usd(usd) if complete_estimate else None,
            "known_subtotal_usd": format_usd(usd),
            "complete_estimate_vnd": vnd if not missing["maps"] else None,
            "cost_scope": "includes greeting and zero-cost preparation; first-tier list price, real tokens at observed off-peak times",
            "fleet_counts": fleet[-1],
        },
        ensure_ascii=True,
        indent=2,
    )
)
