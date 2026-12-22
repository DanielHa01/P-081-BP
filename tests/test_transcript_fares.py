"""Bound the option-to-fare metric with public, synthetic quotes."""
import asyncio
import hashlib
import json
from copy import deepcopy
from dataclasses import replace
from unittest.mock import patch

import pytest

from eval.release.transcript_cases import DATA, generate
from eval.release.transcript_driver import FixedBackend, VoiceBookingGraph, _ObservedGraph, execute_case, meaning
from eval.release.transcript_eval import score
from eval.release.transcript_fares import VERSION
from src.gsm.voice_text import spoken_fare_vnd


def journey():
    return next(c for c in generate() if c["case_id"] == "quote-unclear-01")


def test_current_backend_ids_and_nondefault_gold_amounts_reach_the_stored_score():
    case = journey()
    backend = FixedBackend(case)
    backend.option_id = "bike:7"
    backend.extra_options[0].update(option_id="car:E9", service_name="Ô tô", fare_vnd=54000)
    original_quote = backend.quote

    def quote(turn, quote_id):
        value = original_quote(turn, quote_id)
        value["options"][0]["fare_vnd"] = 32000
        return value

    for turn in case["turns"]:
        expected = turn["expected"]
        if expected["reply"] == "prices":
            expected["amounts_vnd"] = [32000, 54000]
            expected["words"] = ["xe máy", "ô tô"]
        elif expected["reply"] == "offer":
            expected["amounts_vnd"] = [54000]
    with patch.object(backend, "quote", quote), patch("eval.release.transcript_driver.FixedBackend", return_value=backend):
        rows = asyncio.run(execute_case(case))
    original = score(case, rows)
    assert all(not item["failed"] for item in original)
    assert [item[VERSION]["status"] for item in original] == ["not_applicable", "pass", "not_applicable", "pass", "pass"]
    for i in (1, 3):
        assert [(p["option_id"], p["spoken_vnd"]) for p in original[i][VERSION]["pairs"]] == [
            ("bike:7", [32000]), ("car:E9", [54000])]
    assert original[4][VERSION]["selected_option_id"] == "car:E9"
    rows[1]["text"] = "Ô tô: 54.000 đồng, xe máy 32.000 VND. Bác chọn xe máy hay ô tô ạ?"
    assert score(case, rows)[1][VERSION]["status"] == "pass"
    rows[1]["text"] = "Xe máy 54.000 đồng. Ô tô 32.000 đồng. Bác chọn xe máy hay ô tô ạ?"
    changed = score(case, rows)[1]
    assert "amounts_vnd" not in changed["failed"]
    assert changed[VERSION]["status"] == "contradiction"
    assert [p["status"] for p in changed[VERSION]["pairs"]] == ["contradiction", "contradiction"]
    rows[1]["text"] = "Xe máy có giá " + spoken_fare_vnd(132000) + ". Ô tô 54.000 đồng."
    assert "amounts_vnd" in score(case, rows)[1]["failed"]
    rows[1]["text"] = "Xe máy đón sau 32000 phút. Ô tô đến cổng 54000."
    assert "amounts_vnd" in score(case, rows)[1]["failed"]


@pytest.fixture
def target():
    case = journey()
    return case, asyncio.run(execute_case(case))


@pytest.mark.parametrize(("index", "change", "status"), [
    (1, {"advertised_ids": ["absent"]}, "inconclusive"),
    (1, {"quote_id": "previous"}, "inconclusive"),
    (1, {"revision": -1}, "inconclusive"),
    (1, {"case_id": "another"}, "inconclusive"),
    (3, {"turn_id": "t2"}, "inconclusive"),
    (4, {"confirmation_id": "old-offer"}, "inconclusive"),
    (4, {"selected_option_id": "unknown"}, "inconclusive"),
])
def test_missing_or_stale_binding_never_passes(target, index, change, status):
    case, rows = target
    rows[index]["fare_evidence"].update(change)
    assert score(case, rows)[index][VERSION]["status"] == status
    del rows[index]["fare_evidence"]
    assert score(case, rows)[index][VERSION]["status"] == "inconclusive"


def test_offer_binds_selected_service_and_excludes_eta_and_numbers_in_route(target):
    case, rows = target
    row = rows[-1]
    evidence = row["fare_evidence"]
    evidence["route"] = "Cổng 48000 đến Bến xe số 29"
    row["text"] = "Bác đi ô tô từ Cổng 48000 đến Bến xe số 29, giá là 29 nghìn đồng. Xe máy 48 nghìn đồng."
    detail = score(case, rows)[-1][VERSION]
    pair, = detail["pairs"]
    assert detail["status"] == pair["status"] == "contradiction"
    assert pair["option_id"] == evidence["selected_option_id"] and pair["spoken_vnd"] == [29000]
    assert detail["extra_or_omitted"][0]["reason"] == "not_advertised"


def test_subset_and_ambiguous_service_are_not_all_quote_options(target):
    case, rows = target
    row = rows[1]
    evidence = row["fare_evidence"]
    car = evidence["options"][1]
    car["service_name"] = "Ô tô 4 chỗ"
    larger_car = {**car, "option_id": "other-car", "service_name": "Ô tô 7 chỗ"}
    evidence["options"].append(larger_car)
    evidence["advertised_ids"] = [car["option_id"]]
    row["text"] = "Ô tô 4 chỗ 48 nghìn đồng, đón sau khoảng 29 phút."
    assert score(case, rows)[1][VERSION]["status"] == "pass"
    row["text"] = "Ô tô 48 nghìn đồng."
    assert score(case, rows)[1][VERSION]["status"] == "inconclusive"
    row["text"] = "Ô tô 7 chỗ 48 nghìn đồng."
    assert score(case, rows)[1][VERSION]["status"] == "contradiction"
    row["text"] = "Ô tô 4 chỗ 48 nghìn đồng. Tàu điện 29 nghìn đồng."
    assert score(case, rows)[1][VERSION]["status"] == "inconclusive"


def test_unknown_or_conditional_clauses_cannot_supply_a_pass(target):
    case, rows = target
    for text in ("Nếu xe máy 29 nghìn đồng. Ô tô 48 nghìn đồng.",
                 "Xe máy không phải 48 nghìn đồng mà 29 nghìn đồng. Ô tô 48 nghìn đồng.",
                 "Xe máy 29 nghìn đồng? Ô tô 48 nghìn đồng.",
                 "Xe máy phụ thu thêm 29 nghìn đồng. Ô tô 48 nghìn đồng."):
        rows[1]["text"] = text
        assert score(case, rows)[1][VERSION]["status"] == "inconclusive"
    assert all(r[VERSION]["status"] == "not_applicable" for r in score(case, rows, fixture=False))

def test_frozen_fourteen_contrasts():
    case = journey()
    replies = []
    original_run = VoiceBookingGraph.run

    def observe(graph, turn):
        reply = original_run(graph, turn)
        replies.append(reply)
        return reply

    with patch.object(VoiceBookingGraph, "run", observe):
        rows = asyncio.run(execute_case(case))
    sheet = DATA.with_name("fare-binding-contrasts.jsonl")
    frozen = sheet.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(frozen).hexdigest() == "e31dc10f6aeae44f9277926a1c714a2706ef6887c0ba9c0b89f15f6f868e54fb"
    contrasts = [json.loads(line) for line in frozen.splitlines()]
    assert len(contrasts) == 14
    for contrast in contrasts:
        trial = deepcopy(rows)
        index = next(i for i, row in enumerate(trial) if row["turn_id"] == contrast["turn"])
        row = trial[index]
        row["text"] = contrast["text"]
        kind, slot = meaning(replace(replies[index], text=row["text"]))
        row["observed"].update(reply=kind, reply_kind=kind, next_slot=slot)
        verdict = score(case, trial)[index]
        legacy = not verdict["failed"]
        binding = verdict[VERSION]["status"]
        assert legacy == contrast["legacy_pass"], contrast["variant"]
        assert binding == ("pass" if contrast["valid"] else "contradiction"), contrast["variant"]
        print(f"{contrast['turn']} {contrast['variant']}: legacy={legacy} {VERSION}={binding}")

def test_only_the_subset_actually_rendered_counts():
    case = journey()
    case["turns"] = case["turns"][:2]
    render = _ObservedGraph._vehicle_choices

    def first_only(graph, call, quote, options=None):
        return render(graph, call, quote, quote["options"][:1])

    with patch.object(_ObservedGraph, "_vehicle_choices", first_only):
        rows = asyncio.run(execute_case(case))
    evidence = rows[1]["fare_evidence"]
    assert len(evidence["options"]) == 2
    assert evidence["advertised_ids"] == [evidence["options"][0]["option_id"]]
    result = score(case, rows)[1]
    assert result[VERSION]["status"] == "pass"
    assert "amounts_vnd" in result["failed"]  # The independent corpus expects both vehicles.


@pytest.mark.parametrize(("text", "status", "bike", "car"), [
    ("Xe máy 29.000 đồng. Giá bên ô tô: 48.000 đồng.", "inconclusive", "correct", "unmeasured"),
    ("Giá bên xe máy: 29.000 đồng. Giá bên ô tô: 48.000 đồng.", "inconclusive", "unmeasured", "unmeasured"),
    ("Xe máy 48.000 đồng. Em xin đính chính, xe máy 29.000 đồng. Ô tô 48.000 đồng.",
     "inconclusive", "unmeasured", "correct"),
    ("Xe máy 48.000 đồng. Ô tô 48.000 đồng. Chúc bác một ngày vui.", "contradiction", "contradiction", "correct"),
    ("Xe máy 48.000 đồng. Giá bên ô tô: 48.000 đồng.", "contradiction", "contradiction", "unmeasured"),
    ("Xe máy 29.000 đồng.", "contradiction", "correct", "missing"),
    ("Xe máy 29.000 đồng. Ô tô đón sau khoảng 6 phút.", "contradiction", "correct", "omitted"),
    ("Xe máy 48 nghìn đồng. Em xin đính chính. Xe máy 29 nghìn đồng. Ô tô 48 nghìn đồng.",
     "inconclusive", "unmeasured", "correct"),
    ("Ô tô đón sau khoảng 6 phút. Bên ô tô giá 48 nghìn. Xe máy 29 nghìn đồng.",
     "inconclusive", "correct", "unmeasured"),
    ("Xe máy 29.000 đồng. Ô tô 48.000 đồng. Ô tô đón sau khoảng 6 phút.", "pass", "correct", "correct"),
    ("", "inconclusive", "unmeasured", "unmeasured"),
])
def test_partial_fare_evidence_is_reported_per_option(target, text, status, bike, car):
    case, rows = target
    rows[1]["text"] = text
    result = score(case, rows)[1][VERSION]
    assert {p["vehicle_category"]: p["status"] for p in result["pairs"]} == {"MOTORBIKE": bike, "CAR": car}
    assert result["status"] == status
    assert {p["option_id"] for p in result["pairs"] if p["status"] == "omitted"} == {
        item["option_id"] for item in result["extra_or_omitted"] if item["reason"] == "fare_omitted"
    }
