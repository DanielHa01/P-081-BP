"""Score the frozen route-ordinal cases on one verified graph export."""

import argparse
import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

ORACLE = Path(__file__).with_name("frozen-oracle.json")
ORACLE_SHA256 = "d405c6a8a67686634c6298e8d6af97324d871274594379334ce70b7bb8dd97ba"
GRAPH = "src/agents/voice_booking_graph.py"
HARNESS = "tests/test_api/test_voice_booking_graph.py"
BLOBS = {
    "baseline": {
        GRAPH: "ca56beb27af99440521c74e21ea270677e4ade81",
        HARNESS: "36a2b66159b16bd3b1b01c14c1c09c72b3949195",
    },
    "candidate": {
        GRAPH: "2462908224be8acd806116fca72a7c98d7148b01",
        HARNESS: "086d5ffc10cc5da89591cc15688cacd79fbda0f1",
    },
}
LATE_SELECT_CHECKS = (
    "no_unsupported_unresolved_role",
    "same_route_question",
    "next_yes_quotes_identical_route",
)
BASELINE_MISSES = {
    "no_list_pickup": LATE_SELECT_CHECKS,
    "no_list_dropoff": LATE_SELECT_CHECKS,
    "stale_single": LATE_SELECT_CHECKS,
    "stale_multi_pickup": LATE_SELECT_CHECKS,
    "stale_multi_dropoff": LATE_SELECT_CHECKS,
    "route_recall": ("recall_speaks_both_endpoints",),
}


def read_cases():
    raw = ORACLE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORACLE_SHA256:
        raise SystemExit("Frozen oracle SHA-256 mismatch")
    return json.loads(raw.decode("utf-8-sig"))["rows"]


def load_harness(tree, version):
    for name, expected in BLOBS[version].items():
        raw = (tree / name).read_bytes().replace(b"\r\n", b"\n")
        header = f"blob {len(raw)}\0".encode("ascii")
        actual = hashlib.sha1(header + raw).hexdigest()
        if actual != expected:
            raise SystemExit(f"{version} blob mismatch for {name}: expected {expected}, got {actual}")
    sys.path.insert(0, str(tree))
    spec = importlib.util.spec_from_file_location("route_ordinal_harness", tree / HARNESS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def require_offline(event, _args):
    if event in {"socket.connect", "socket.sendto", "socket.getaddrinfo"}:
        raise RuntimeError(f"Unexpected network access in fixture replay: {event}")


def fields(kind, text, update):
    if kind.startswith("typed_"):
        _, role, number = kind.split("_")
        slots = {"pickup": update(), "dropoff": update()}
        slots[role] = update("SELECT", number=int(number), evidence=text.rstrip("."))
        return {"intent": "BOOK", "action": "CONTINUE", "route_updates": slots}
    if kind == "legacy_number_2":
        return {"intent": "BOOK", "action": "CONTINUE", "candidate_number": 2}
    if kind == "recall":
        return {"intent": "CONTINUE", "action": "RECALL_CHOICES"}
    if kind == "yes":
        return {"action": "CONFIRM"}
    if kind == "no":
        return {"action": "REJECT"}
    if kind == "vehicle":
        return {"vehicle": "MOTORBIKE"}
    if kind.startswith("edit_"):
        slot = kind.split("_")[1]
        slots = {"pickup": update(), "dropoff": update()}
        slots[slot] = update("SET", query="Tràng Tiền", evidence=text.rstrip("."))
        return {"intent": "BOOK", "action": "CONTINUE", "route_updates": slots}
    raise AssertionError(kind)


def presentation(prompt):
    if not prompt:
        return None
    menu = prompt.candidate_list
    return {
        "revision": prompt.revision,
        "bind": dict(prompt.binding),
        "choices": [c.candidate_id for c in menu.choices] if menu else [],
        "slot": menu.slot if menu else None,
        "labels": [c.spoken_label for c in menu.choices] if menu else [],
    }


def setup(call, kind, update):
    if kind == "ordinary_route":
        return call.route()
    slot = "dropoff" if "dropoff" in kind else "pickup"
    if kind == "selected_single_gps_route":
        _, old, fresh, _ = call.failed_pickup_then_gps_suggestions()
        call.backend.candidates["pickup"]["candidates"] = [fresh, old]
        turn, reply = call.send("Tôi muốn đặt xe.", intent="BOOK")
        assert [c.candidate_id for c in reply.presentation.candidate_list.choices] == [fresh["candidate_id"]]
    else:
        turn, reply, _ = call.candidate_list_turn(slot=slot)
    if kind == "played_pickup_list":
        return turn, reply
    call.play(turn, reply)
    choice_text = "Số một."
    turn, reply = call.send(choice_text, **fields(f"typed_{slot}_1", choice_text, update))
    assert reply.presentation.binding["purpose"] == "ROUTE"
    return turn, reply


def run(row, fixture):
    name, kind, text, decoder, oracle, follow = row
    call = fixture.VoiceBookingGraphTests()
    call.setUp()
    confirmed = []
    original = call.backend.confirm

    def confirm(turn, prompt, receipt):
        value = original(turn, prompt, receipt)
        confirmed.append(presentation(prompt))
        return value

    call.backend.confirm = confirm
    turn, reply = setup(call, kind, fixture.address_update)
    call.play(turn, reply)
    context = call.graph._call_for(turn)

    def state():
        backend = call.backend
        return {
            "revision": backend.revision,
            "candidates": {
                slot: [
                    {key: value for key, value in item.items() if key in {"candidate_id", "address", "label"}}
                    for item in (group or {}).get("candidates", [])
                ]
                for slot, group in copy.deepcopy(backend.candidates).items()
            },
            "draft": copy.deepcopy(backend.selected_draft),
            "confirmed": backend.route_confirmed,
            "quote": backend.quote_id if backend.quote_active else None,
            "offer": backend.confirmation_id if backend.confirmation_active else None,
            "bookings": list(backend.bookings),
            "selected": dict(context.selected),
            "unresolved": sorted(context.unresolved),
            "pending": presentation(context.pending.presentation) if context.pending else None,
        }

    start = state()

    def advance(text, key):
        command_count = len(call.backend.commands)
        confirmation_count = len(confirmed)
        next_turn, response = call.send(text, **fields(key, text, fixture.address_update))
        observation = {
            "input": text,
            "interpretation": fields(key, text, fixture.address_update),
            "reply": response.text,
            "clarification": response.clarification,
            "presentation": presentation(response.presentation),
            "state": state(),
            "operations": copy.deepcopy(
                [op for op in call.backend.commands[command_count:] if op[0] != "read_call"]
            ),
            "confirmed": confirmed[confirmation_count:],
        }
        if response.presentation:
            call.play(next_turn, response)
        return observation

    first = advance(text, decoder)
    follow_text, follow_key = {
        "route_yes": ("Đúng rồi.", "yes"),
        "choose_2": ("Số hai.", "typed_pickup_2"),
        "vehicle": ("Chọn xe máy.", "vehicle"),
        "edit_dropoff": ("Đổi điểm đến sang Tràng Tiền.", "edit_dropoff"),
    }[follow]
    next_turn = advance(follow_text, follow_key)
    return {
        "case": name,
        "oracle": oracle,
        "setup": kind,
        "before": {"prompt": reply.text, "presentation": presentation(reply.presentation), "state": start},
        "tested": first,
        "following": next_turn,
    }


def binding(p):
    return (p or {}).get("bind") or {}


def ids(p):
    b = binding(p)
    return tuple(b.get(f"{slot}_candidate_id") for slot in ("pickup", "dropoff"))


def purpose(p):
    return binding(p).get("purpose")


def same_core(a, b):
    keys = ("revision", "candidates", "draft", "selected", "confirmed", "quote", "offer", "bookings")
    return all(a[k] == b[k] for k in keys)


def quoted(obs, p):
    return (
        obs["state"]["confirmed"]
        and bool(obs["state"]["quote"])
        and any(purpose(pr) == "ROUTE" and ids(pr) == ids(p) for pr in obs["confirmed"])
    )


def score(row):
    before = row["before"]
    tested = row["tested"]
    following = row["following"]
    before_prompt = before["presentation"]
    tested_prompt = tested["presentation"]
    following_prompt = following["presentation"]
    start = before["state"]
    tested_state = tested["state"]
    following_state = following["state"]
    check = {"zero_bookings": not tested_state["bookings"] and not following_state["bookings"]}
    action = row["oracle"]
    if action in {"route_retry", "recall_route"}:
        check.update(
            unchanged_route_quote_offer=same_core(start, tested_state),
            no_unsupported_unresolved_role=tested_state["unresolved"] == start["unresolved"],
            same_route_question=purpose(tested_prompt) == "ROUTE"
            and ids(before_prompt) == ids(tested_prompt),
            next_yes_quotes_identical_route=bool(quoted(following, before_prompt)),
        )
        if action == "recall_route":
            labels = []
            for slot, candidate_id in zip(("pickup", "dropoff"), ids(before_prompt)):
                labels.append(
                    next(
                        candidate["label"]
                        for candidate in start["candidates"][slot]
                        if candidate["candidate_id"] == candidate_id
                    )
                )
            check["recall_speaks_both_endpoints"] = all(label in tested["reply"] for label in labels)
    elif action == "select_list":
        check.update(
            number_two_binds_second_id=ids(tested_prompt)[0] == before_prompt["choices"][1]
            and purpose(tested_prompt) == "ROUTE",
            untouched_dropoff=ids(tested_prompt)[1] == start["candidates"]["dropoff"][0]["candidate_id"],
            waits_for_confirmation=not tested_state["quote"] and not tested_state["confirmed"],
            next_yes_quotes_bound_pair=bool(quoted(following, tested_prompt)),
        )
    elif action in {"retry_list", "recall_list"}:
        check.update(
            unchanged_route_quote_offer=same_core(start, tested_state),
            same_order=purpose(tested_prompt) == "CANDIDATE_LIST"
            and tested_prompt["choices"] == before_prompt["choices"],
            next_valid_choice=purpose(following_prompt) == "ROUTE"
            and ids(following_prompt)
            == (before_prompt["choices"][1], start["candidates"]["dropoff"][0]["candidate_id"]),
            no_quote=following_state["quote"] is None,
        )
    elif action == "address_edit":
        check.update(
            correct_pickup=tested_state["candidates"]["pickup"][0]["label"] == "Tràng Tiền"
            and ids(tested_prompt)[0] == tested_state["candidates"]["pickup"][0]["candidate_id"],
            other_slot_retained=ids(tested_prompt)[1] == ids(before_prompt)[1],
            fresh_route_waits=purpose(tested_prompt) == "ROUTE"
            and not tested_state["confirmed"]
            and tested_state["quote"] is None,
            next_yes_quotes_changed_pair=bool(quoted(following, tested_prompt)),
        )
    elif action == "route_yes":
        check.update(
            yes_quotes_bound_pair=bool(quoted(tested, before_prompt)),
            vehicle_prepares_offer=purpose(following_prompt) == "BOOKING"
            and bool(following_state["offer"])
            and following_state["quote"] == tested_state["quote"],
        )
    elif action == "route_no":
        check.update(
            draft_preserved=same_core(start, tested_state),
            asks_which_endpoint="điểm đón hay điểm đến" in tested["reply"],
            changed_only_requested_dropoff=purpose(following_prompt) == "ROUTE"
            and ids(following_prompt)[0] == ids(before_prompt)[0]
            and following_state["candidates"]["dropoff"][0]["label"] == "Tràng Tiền"
            and ids(following_prompt)[1] == following_state["candidates"]["dropoff"][0]["candidate_id"],
            no_quote=following_state["quote"] is None,
        )
    else:
        raise AssertionError(action)
    return check


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=BLOBS)
    parser.add_argument("tree", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    cases = read_cases()
    sys.addaudithook(require_offline)
    fixture = load_harness(args.tree.resolve(), args.version)
    rows = []
    misses = {}
    print(f"{args.version} cases")
    for case in cases:
        row = run(case, fixture)
        checks = score(row)
        failed = tuple(key for key, passed in checks.items() if not passed)
        if failed:
            misses[row["case"]] = failed
        print(f"  {row['case']}: " + (", ".join(failed) if failed else "PASS"))
        rows.append({**row, "checks": checks, "passed": not failed})
    with args.output.open("x", encoding="utf-8") as output:
        json.dump(rows, output, ensure_ascii=False, indent=2)
        output.write("\n")
    print(f"{args.version}: {len(rows) - len(misses)}/{len(rows)} passed")
    expected = BASELINE_MISSES if args.version == "baseline" else {}
    if misses != expected:
        raise SystemExit(f"{args.version} failed checks differ from the recorded result")


if __name__ == "__main__":
    main()
