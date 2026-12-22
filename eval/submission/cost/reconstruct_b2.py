"""Reconstruct B2 costs from archived evidence. Python 3.10+, no network."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from itertools import product
from pathlib import Path


ARCHIVES = {"H": "P3/H/current", "I": "P3/I/final", "J": "P4/final"}
RATES = {"stt_second": .016 / 60, "tts_char": 30 / 1e6,
         "vietmap_request": 50 / 26_000, "vm_hour": .34}
STAGES = {"deepseek.rpc": "deepseek", "jev.rpc": "jev", "vietmap.http_status": "vietmap",
          "google.stt.rpc": "stt", "google.tts.rpc": "tts"}
PROVIDERS = ("stt", "tts", "deepseek", "jev", "vietmap")
EXCLUDED = {"EXECUTION_ERROR", "SIMULATOR_ERROR", "MISSING"}


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def lines(path, prefix=None):
    if not path.exists():
        return
    with path.open(encoding="utf-8", errors="replace") as stream:
        for line in stream:
            if prefix:
                if prefix not in line:
                    continue
                line = line.split(prefix, 1)[1]
            if line.strip().strip("\0"):
                yield json.loads(line)


def unix_ms(date):
    return datetime.fromisoformat(date.replace("Z", "+00:00")).timestamp() * 1000


def attempts(path, google=False):
    keys = defaultdict(dict)
    repeated = 0
    for r in lines(path):
        side = "start" if (r.get("status") == "reserved" if google else "reserved" in r) else "end"
        attempt = keys[r["attempt_id"]]
        if side in attempt:
            if attempt[side] != r:
                raise ValueError(f"Conflicting attempt records in {path}")
            repeated += 1
        attempt[side] = r
    return list(keys.values()), repeated


def distance(event, attempt, provider):
    start, end = attempt.get("start"), attempt.get("end")
    if not start:
        return None
    if provider in {"stt", "tts"}:
        if start["service"] != provider:
            return None
        diffs = [abs(unix_ms(start["at_utc"]) - event["start"])]
        if end and event.get("end") is not None:
            diffs.append(abs(unix_ms(end["at_utc"]) - event["end"]))
        if event.get("ok") is True and (not end or end.get("status") != "success"):
            return None
        return max(diffs)
    if provider == "vietmap":
        if end and end["http_status"] == event["status"]:
            return abs(end["unix_s"] * 1000 - event["end"])
        return None
    if event["ok"] is True and (not end or not 200 <= end["http_status"] < 300):
        return None
    if event["ok"] is False and end and 200 <= end["http_status"] < 300:
        return None
    diffs = [abs(start["unix_s"] * 1000 - event["start"])]
    if end:
        diffs.append(abs(end["unix_s"] * 1000 - event["end"]))
    return max(diffs)


def match(events, receipts, provider, limit_ms):
    edges, owners = [], defaultdict(set)
    for i, event in enumerate(events):
        for j, receipt in enumerate(receipts):
            error = distance(event, receipt, provider)
            if error is not None and error <= limit_ms:
                edges.append((error, i, j))
                owners[j].add(event["owner"])
    seen_events, used_receipts, results = set(), set(), {}
    for error, i, j in sorted(edges):
        # Ambiguous across calls would contaminate the unit-economics CSV.
        if i in seen_events or j in used_receipts or len(owners[j]) > 1:
            continue
        seen_events.add(i)
        used_receipts.add(j)
        results[i] = (receipts[j], error)
    return results, used_receipts, sum(len(owners_) > 1 for owners_ in owners.values())


def gather_lane(lane):
    api, media, events = defaultdict(list), defaultdict(list), defaultdict(list)
    for build in ("base", "opt"):
        first_playback = {}
        for r in lines(lane / f"logs/api-{build}.log", "GSM_VOICE_TRACE "):
            stamp, call, stage = r["at_unix_ms"], r.get("call_id"), r["stage"]
            if call:
                api[(build, call)].append(r)
                if stage == "voice.playback.completed":
                    first_playback.setdefault(call, stamp)
            if stage in STAGES:
                provider = STAGES[stage]
                event = {"owner": (build, call), "end": stamp, "ok": r.get("ok"),
                         "start": stamp - r.get("elapsed_ms", 0), "status": r.get("status_code")}
                events[(build, provider)].append(event)
        if build == "base":
            for event in events[(build, "tts")]:
                event["greeting"] = event["end"] < first_playback.get(event["owner"][1], 0)
    done = {}
    for r in lines(lane / "logs/trace.jsonl"):
        sid = r.get("session_id")
        media[sid].append(r)
        if r["event"] == "tts_synthesis_done":
            done[r["request_id"]] = r["epoch_ms"]
    for sid, records in media.items():
        opening_end = min((r["epoch_ms"] for r in records if r["event"] == "native_greeting_done"), default=0)
        for r in records:
            if r["event"] == "tts_request":
                end = done.get(r["request_id"])
                events[("opt", "tts")].append({"owner": ("opt", sid), "start": r["epoch_ms"],
                                                 "end": end, "ok": True if end else None,
                                                 "greeting": r["epoch_ms"] < opening_end})
    return api, media, events


def apply(events, receipts, provider, values, threshold):
    joins, used, ambiguous = match(events, receipts, provider, threshold)
    for i, event in enumerate(events):
        row = values[event["owner"]]
        row[f"{provider}_requests"] += 1
        if provider == "vietmap" and event["status"] == 200:
            # A product-side HTTP response already identifies its call and one request.
            # The independent VM ledger is a count control, not the per-call price join.
            row["vietmap_priced"] += 1
        if i not in joins:
            continue
        attempt, error = joins[i]
        start, end = attempt["start"], attempt.get("end", {})
        row[f"{provider}_matched"] += 1
        row["max_match_ms"] = max(row["max_match_ms"], error)
        if provider == "stt":
            row["stt_requested_seconds"] += start["requested_units"]
            row["stt_reserved_seconds"] += start["reserved_units"]
            if end.get("billed_audio_seconds") is not None:
                row["stt_billed_seconds"] += end["billed_audio_seconds"]
                row["stt_priced"] += 1
            else:
                row["stt_unknown_reserved_seconds"] += start["reserved_units"]
        elif provider == "tts":
            if end.get("status") == "success":
                row["tts_chars"] += start["requested_units"]
                row["tts_priced"] += 1
                if event.get("greeting"):
                    row["tts_greeting_chars"] += start["requested_units"]
                    row["tts_greeting_requests"] += 1
            else:
                row["tts_unknown_requested_chars"] += start["requested_units"]
        elif provider in {"deepseek", "jev"}:
            if "actual" in end:
                inp, out = end["input_tokens"], end["completion_tokens"]
                assert end["actual"] == inp * (300 if provider == "deepseek" else 42) + out * (1200 if provider == "deepseek" else 0)
                row[f"{provider}_input_tokens"] += inp
                row[f"{provider}_output_tokens"] += out
                row[f"{provider}_nano_usd"] += end["actual"]
                row[f"{provider}_priced"] += 1
            else:
                row[f"{provider}_unknown_reserve_nano_usd"] += start["reserved"]
    unused = [r for i, r in enumerate(receipts) if i not in used]
    return {"requests": len(events), "receipts": len(receipts), "matched": len(joins),
            "ambiguous_across_owners": ambiguous, "unassigned_receipts": len(unused),
            "unassigned_settled_nano_usd": sum(r.get("end", {}).get("actual", 0) for r in unused),
            "unassigned_unsettled_reserve_nano_usd": sum(r["start"]["reserved"] for r in unused
                                                         if "end" not in r and "reserved" in r)}


def account(archives, thresholds):
    lanes, audit = {}, {}
    for label, archive in archives.items():
        global_events = defaultdict(list)
        audit[label] = {}
        for lane in sorted(archive.glob("lane-runs/*/p4a")):
            api, media, events = gather_lane(lane)
            usage = defaultdict(Counter)
            lanes[label, lane.parent.name] = (lane, api, media, usage)
            for (build, provider), batch in events.items():
                if provider in {"stt", "tts"}:
                    ledger = ("logs/trace.tts-usage.jsonl" if build == "opt" else
                              "logs/usage-base/voice-booking/google-usage.jsonl")
                    records, duplicates = attempts(lane / ledger, google=True)
                    records = [r for r in records if r.get("start", r.get("end", {})).get("service") == provider]
                    audit[label][f"{lane.parent.name}/{build}/{provider}"] = {
                        **apply(batch, records, provider, usage, thresholds[provider]), "identical_duplicate_rows": duplicates}
                else:
                    for event in batch:
                        global_events[provider].append({**event, "owner": (lane.parent.name, *event["owner"])})
        for provider in ("deepseek", "jev", "vietmap"):
            records, duplicates = attempts(archive / f"results/provider-B/{provider}.jsonl")
            global_usage = defaultdict(Counter)
            audit[label][provider] = {**apply(global_events[provider], records, provider, global_usage,
                                             thresholds[provider]), "identical_duplicate_rows": duplicates}
            for (lane_name, build, call), value in global_usage.items():
                target = lanes[label, lane_name][3][build, call]
                previous = target["max_match_ms"]
                target.update(value)
                target["max_match_ms"] = max(previous, value["max_match_ms"])
    return lanes, audit


def boundary(build, api, media):
    if build == "base":
        starts = [r["at_unix_ms"] for r in api if r["stage"] == "voice.response.scheduled"]
        ends = [r["at_unix_ms"] for r in api if r["stage"] == "voice.session.closed"]
    else:
        starts = [r["epoch_ms"] for r in media if r["event"] == "native_greeting"]
        ends = [r["epoch_ms"] for r in media if r["event"] == "native_dialogue_closed"]
    return min(starts, default=None), max(ends, default=None)


def session_row(meta, matches):
    (label, lane_name), (path, api, media, values) = matches[0]
    sid, build = meta["sid"], meta["build"]
    folder = path / "results/B2" / build / sid
    data = load(folder / "result.json")
    assert data["status"] == meta["status"]
    identity = load(folder / "session.json") if (folder / "session.json").exists() else {}
    call, session = identity.get("call_id"), identity.get("session_id")
    call_events, media_events = api[build, call] if call else [], media[session] if session else []
    start, end = boundary(build, call_events, media_events)
    if (end is not None and (folder / "stop").exists()):
        # File mtime is whole-second in the saved tar. Use only as a close sanity check.
        stop = int((folder / "stop").stat().st_mtime)
        stop_after_close_s = round(stop - end / 1000, 3)
    else:
        stop_after_close_s = None
    confirmed = sum(r["status"] == "CONFIRMED" for r in (data.get("db_before_teardown") or {}).get("bookings", []))
    successful = bool(confirmed and meta["expect_booking"] and meta["pickup"] != "FAIL" and meta["dropoff"] != "FAIL")
    assert bool(confirmed) == meta["booked"]
    use = values[build, call].copy() if call else Counter()
    if session:
        use.update(values[build, session])
    for provider in PROVIDERS:
        for field in ("requests", "matched", "priced"):
            use.setdefault(f"{provider}_{field}", 0)
    prices = {"stt": use["stt_billed_seconds"] * RATES["stt_second"],
              "tts": use["tts_chars"] * RATES["tts_char"],
              "deepseek": use["deepseek_nano_usd"] / 1e9,
              "jev": use["jev_nano_usd"] / 1e9,
              "vietmap": use["vietmap_priced"] * RATES["vietmap_request"]}
    ready = folder / "ready"
    eligible = data["status"] not in EXCLUDED
    return dict(scenario=sid, build=build, phase=4 if label == "J" else 3, vm=label, lane=lane_name,
                status=data["status"], eligible=eligible, booking_confirmed=confirmed, successful_booking=successful,
                transport_issue=bool(meta.get("transport")), customer_turns=data.get("customer_turns"),
                start_epoch_ms=start, end_epoch_ms=end,
                call_s=(end - start) / 1000 if eligible and start is not None and end is not None and start < end else None,
                browser_ready_epoch_ms=int(ready.read_text().strip()) if ready.is_file() else None,
                stop_after_close_s=stop_after_close_s, harness_wall_s=(data.get("wall_ms") or 0) / 1000 if eligible else None,
                simulator_s=(data.get("simulator_ms_total") or 0) / 1000 if eligible else None,
                simulator_usd=(data.get("simulator_usage") or {}).get("cost_usd"),
                customer_audio_s=data.get("injected_audio_seconds"),
                local_stt_final_count=sum(r.get("event") == "decoded" and r.get("has_final") is True for r in media_events),
                ai_subtotal_usd=sum(v for k, v in prices.items() if k != "vietmap"),
                api_subtotal_usd=sum(prices.values()), **{f"{k}_usd": v for k, v in prices.items()}, **use)


def summarize(rows):
    priced = {name: sum(r.get(f"{name}_usd", 0) for r in rows) for name in PROVIDERS}
    seconds = sum(r["call_s"] or 0 for r in rows)
    duration_count = sum(r["call_s"] is not None for r in rows)
    complete = all(r[f"{p}_requests"] == r[f"{p}_priced"] for r in rows for p in PROVIDERS)
    dollars = sum(priced.values())
    ai = sum(value for provider, value in priced.items() if provider != "vietmap")
    bookings = sum(r["successful_booking"] for r in rows)
    return dict(conversations=len(rows), duration_count=duration_count, duration_s=seconds,
                harness_wall_s=sum(r["harness_wall_s"] or 0 for r in rows),
                simulator_s=sum(r["simulator_s"] or 0 for r in rows),
                successful_bookings=bookings, bookings_confirmed=sum(r["booking_confirmed"] for r in rows),
                provider_usd=priced, ai_subtotal_usd=ai, api_subtotal_usd=dollars, observed_requests_all_priced=complete,
                ai_subtotal_per_minute=ai / (seconds / 60) if seconds and duration_count == len(rows) else None,
                ai_subtotal_per_conversation=ai / len(rows) if rows else None,
                ai_subtotal_per_successful_booking=ai / bookings if bookings else None,
                api_subtotal_per_minute=dollars / (seconds / 60) if seconds and duration_count == len(rows) else None,
                api_subtotal_per_conversation=dollars / len(rows) if rows else None,
                api_subtotal_per_successful_booking=dollars / bookings if bookings else None,
                local_stt_final_count=sum(r["local_stt_final_count"] for r in rows),
                vm_capacity_scenarios_per_minute={str(n): RATES["vm_hour"] / (60 * n) for n in (1, 2, 4)},
                simulator_usd=sum(r["simulator_usd"] or 0 for r in rows),
                usage={k: sum(r.get(k, 0) for r in rows) for k in sorted({k for r in rows for k in r if
                       k.endswith(("_requests", "_matched", "_priced", "_chars", "_tokens", "_seconds", "_nano_usd"))})})


def price_sensitivity(before, after):
    providers = [p for p in PROVIDERS if p != "vietmap"]
    if not all(r["duration_count"] == r["conversations"] and r["duration_s"] for r in (before, after)):
        return None
    changes = []
    for factors in product((.5, 1.5), repeat=len(providers)):
        a, b = [sum(row["provider_usd"][p] * scale for p, scale in zip(providers, factors))
                / (row["duration_s"] / 60) for row in (before, after)]
        if a:
            changes.append((b / a - 1) * 100)
    return [min(changes), max(changes)] if changes else None


def greeting_b1(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    output = {}
    for build in ("base", "opt"):
        sample = [r for r in rows if r["build"] == build]
        requests = sum(int(r["tts_greeting_rpc_count"] or 0) for r in sample)
        chars = sum(int(r["tts_greeting_chars_observed"] or 0) for r in sample)
        assert len(sample) == 40
        output[build] = {"sessions": len(sample), "greeting_requests": requests, "greeting_chars": chars,
                         "greeting_usd": chars * RATES["tts_char"],
                         "customer_audio_s": sum(float(r["audio_s"]) for r in sample),
                         "total_usd": sum(float(r["total_usd"]) for r in sample)}
    hit_share = 1 - output["base"]["greeting_requests"] / output["base"]["sessions"]
    output["hypothetical_usd_saved_40"] = hit_share * output["opt"]["greeting_usd"]
    output["hypothetical_usd_saved_per_call"] = output["hypothetical_usd_saved_40"] / output["opt"]["sessions"]
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fullbench", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--match-scale", type=float, default=1)
    args = parser.parse_args()
    if args.out.resolve().is_relative_to(args.fullbench.resolve()):
        parser.error("Use a separate output directory outside frozen evidence.")
    rb = args.fullbench / "results/rb"
    thresholds = {p: limit * args.match_scale for p, limit in
                  dict(deepseek=35, jev=35, vietmap=50, stt=65, tts=65).items()}
    lanes, audit = account({k: rb / v for k, v in ARCHIVES.items()}, thresholds)
    original, recovered = (load(args.fullbench / f"phase{phase}/final/executions_claude.json") for phase in (3, 4))
    chosen = {(m["build"], m["sid"], m["lane"]): m for m in original + recovered}
    recovered_ids = {(m["build"], m["sid"]) for m in recovered if m["lane"] == "p4-after"}
    rows = []
    for (build, sid, lane), meta in sorted(chosen.items()):
        selection = [(key, value) for key, value in lanes.items() if key[1] == lane and
                     (value[0] / "results/B2" / build / sid / "result.json").is_file()]
        assert len(selection) == 1, (sid, build, lane)
        item = session_row(meta, selection)
        item["in_phase3"] = item["phase"] == 3
        item["in_after_recovery"] = item["phase"] == 4 or (build, sid) not in recovered_ids
        rows.append(item)
    for sid in sorted({r["scenario"] for r in rows if r["build"] == "base"} - {r["scenario"] for r in rows if r["build"] == "opt"}):
        rows.append(dict(scenario=sid, build="opt", status="MISSING", eligible=False, in_phase3=True, in_after_recovery=True))
    result = {}
    for cohort, flag in (("phase3", "in_phase3"), ("after_recovery", "in_after_recovery")):
        eligible = [r for r in rows if r[flag] and r["eligible"]]
        before, after = ([r for r in eligible if r["build"] == b] for b in ("base", "opt"))
        paired_ids = {r["scenario"] for r in before} & {r["scenario"] for r in after}
        result[cohort] = {"all": [summarize(before), summarize(after)],
                          "paired": [summarize([r for r in group if r["scenario"] in paired_ids])
                                     for group in (before, after)]}
        result[cohort]["paired_ai_per_minute_change_pct_price_sensitivity"] = price_sensitivity(*result[cohort]["paired"])
    result["recovery_only"] = summarize([r for r in rows if r.get("phase") == 4 and r["eligible"]])
    result["b1_greeting"] = greeting_b1(args.fullbench / "analysis/cost-codex/cost_b1.csv")
    result["thresholds_ms"], result["attribution_audit"] = thresholds, audit
    args.out.mkdir(parents=True, exist_ok=True)
    fields = list(dict.fromkeys(k for r in rows for k in r))
    with (args.out / "per-session-cost.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    (args.out / "b2-cost-summary.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
