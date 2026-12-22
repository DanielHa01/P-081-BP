#!/usr/bin/env python3
"""Replay four frozen GSM-08 transcripts with the checkout's host fixtures.

Run with the repo's Python dependencies and --repo PATH --expect baseline|integrated.
Read the accepted interpretations from cases.json beside this script. The host driver
uses local map, quote, and playback doubles. The separate PostgreSQL run is authoritative
for persisted records. Replay stops after the final reply, before its playback.
"""
import argparse
import asyncio
import json
import sys
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from unittest.mock import patch

DIGESTS = {
    "offer-pickup-book-02-omitted": "014668882498c3b42d06aa844669d094313b6a9a93896f9bf8c653c3ccb6d1ae",
    "offer-dropoff-book-06-omitted": "b93fd5b8658084b5218d9140fbad5ee93aaadbb194afdbde7a9725729c088e04",
    "offer-dropoff-book-10-omitted": "8fb6f65509ea28493302f09947b864b395a360f415fc2d0a5459ce35b9be31cd",
    "offer-vague-pickup-omitted": "291e2ca8ef40ec04037cdfdea7a447df184a147ab0f2665eb5aaf5ed38d4fe93",
}
STATE_FIELDS = ("reply", "pickup", "dropoff", "confirmed", "operations",
                "pickup_identity_retained", "dropoff_identity_retained")


def require(condition, message):
    if not condition:
        raise SystemExit(message)


async def replay(driver, case, row, mode):
    case_id, final_id = row["case_id"], row["final_turn_id"]
    turns = case["turns"][:4]
    final = turns[-1]
    require(final["id"] == final_id and final["text"] == row["transcript"], f"{case_id}: final input differs")
    case = {**case, "turns": turns}
    frozen = json.dumps([case, row["interpretation"]], ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    digest = sha256(frozen.encode("utf-8")).hexdigest()
    require(digest == DIGESTS[case_id], f"{case_id}: case digest differs")
    setup_inputs = {turn["text"]: turn["input"] for turn in turns[:-1]}
    setup_labels = {slot: turns[2]["expected"][slot] for slot in ("pickup", "dropoff")}
    backend = driver.FixedBackend(case)

    class FrozenUnderstanding(driver.AnnotatedUnderstanding):
        final_calls = 0

        def __call__(self, text, context):
            if text == row["transcript"]:
                selected = {slot: address["display_address"] for slot, address in backend.selected_draft.items()}
                require(selected == setup_labels, f"{case_id}: selected setup endpoints differ")
                self.final_calls += 1
                return deepcopy(row["interpretation"])
            self.raw = setup_inputs[text]
            return super().__call__(text, context)

        def verify_booking_consent(self, _text, _context):
            return "UNCERTAIN"

    understanding = FrozenUnderstanding()
    case["turns"] = [*turns[:-1], {**final, "play": False}]
    with patch.object(driver, "FixedBackend", return_value=backend):
        results = await driver.execute_case(case, live=understanding)
    require([result["turn_id"] for result in results] == ["t1", "t2", "t3", final_id]
            and understanding.final_calls == 1, f"{case_id}: replay boundary differs")
    require([presentation.binding["purpose"] for _, _, presentation in backend.receipts] == ["ROUTE", "BOOKING"],
            f"{case_id}: expected route and booking playback receipts during setup")
    for turn, result in zip(turns[:-1], results[:-1], strict=True):
        actual, expected = result["observed"], turn["expected"]
        require(actual["bookings"] == 0 and all(actual[k] == expected[k] for k in expected.keys() & actual.keys()),
                f"{case_id}/{turn['id']}: unexpected setup observation {actual}")

    result = results[-1]
    actual = result["observed"]
    expected = {key: final["expected"][key] for key in STATE_FIELDS}
    vague = final_id == "clarify"
    red = vague and mode == "baseline"
    expected.update(quote=vague, offer=vague, bookings=0, binding=None if vague else "ROUTE",
                    next_slot="pickup" if vague else "route_consent")
    if red:
        expected.update(reply="unclassified", next_slot="route_slots")
    require(all(actual[key] == value for key, value in expected.items()), f"{case_id}: unexpected final {actual}")
    return {"case_id": case_id, "case_sha256": digest, "result": "red" if red else "green", **result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--expect", choices=("baseline", "integrated"), required=True)
    args = parser.parse_args()
    repo = args.repo.resolve()
    bundle = Path(__file__).resolve().parent
    provenance = json.loads((bundle / "provenance.json").read_bytes())
    graph = repo / "src/agents/voice_booking_graph.py"
    graph_lf = graph.read_bytes().replace(b"\r\n", b"\n")
    require(sha256(graph_lf).hexdigest() == provenance["graph_lf_sha256"][args.expect], "Graph fingerprint differs")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(repo))
    from eval.release import transcript_driver

    data = json.loads(Path(__file__).with_name("cases.json").read_bytes())
    rows = data["cases"] if isinstance(data, dict) else data
    require(len(rows) == 4 and {row["case_id"] for row in rows} == DIGESTS.keys(), "Frozen case set differs")
    dataset = repo / "eval/datasets/vn-transcript-v1/offer-corrections.jsonl"
    cases = {case["case_id"]: case for case in map(json.loads, dataset.read_text(encoding="utf-8").splitlines())}
    results = [asyncio.run(replay(transcript_driver, cases[row["case_id"]], row, args.expect)) for row in rows]
    outcomes = {row["case_id"]: row[args.expect] for row in json.loads((bundle / "outcomes.json").read_bytes())}
    for r in results:
        require(r["text"] == outcomes[r["case_id"]]["reply"], f"PostgreSQL reply differs for {r['case_id']}")
    print(json.dumps({"expect": args.expect, "graph_sha256": sha256(graph.read_bytes()).hexdigest(), "cases": results}))


if __name__ == "__main__":
    main()
