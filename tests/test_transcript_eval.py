import asyncio
import copy
import json
from unittest.mock import patch

import pytest

from eval.release.journey_path import matched_branch
from eval.release.scoring import scenario_result
from eval.release.transcript_cases import DATA, generate
from eval.release.transcript_driver import AnnotatedUnderstanding, FixedBackend, execute_case
from eval.release.transcript_eval import DUPLICATE_REPLY, expected_path, immediate_verbatim_double, provider, run, score
from eval.release.transcript_speech import spoken_question, words_match


def current_voice_case(case_id):
    case = next(c for c in generate() if c["case_id"] == case_id)
    for turn in case["turns"]:
        expected = turn["expected"]
        if expected["reply"] == "prices":
            expected["words"] = [word for word in expected["words"] if word != "đồng"]
        elif expected["reply"] == "booked":
            expected["words"] = ["mã chuyến", "màn hình"]
    return case


def test_offer_sheet_varies_only_the_nlu_override_within_each_pair():
    sheet = DATA.with_name("offer-corrections.jsonl")
    cases = {c["case_id"]: c for c in map(json.loads, sheet.read_text(encoding="utf-8").splitlines())}
    untagged = [case for key, case in cases.items() if key.endswith("-omitted")]
    assert len(cases) == 12 and len(untagged) == 5
    nlu = AnnotatedUnderstanding()
    for case in untagged:
        twin = cases[case["case_id"].removesuffix("-omitted") + "-supplied"]
        assert len(case["turns"]) == len(twin["turns"])
        for left, right in zip(case["turns"], twin["turns"], strict=True):
            assert left["text"] == right["text"] and left["expected"] == right["expected"]
            nlu.raw = left["input"]
            omitted = nlu(left["text"], {})
            nlu.raw = right["input"]
            supplied = nlu(right["text"], {})
            if "offer_context_edit" in right["input"]:
                assert supplied.pop("offer_context_edit") == right["input"]["offer_context_edit"]
            assert omitted == supplied


def test_corpus_matches_independent_generator_and_has_distinct_dialogues():
    cases = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines()]
    assert cases == generate()
    scripts = [tuple(t["text"] for t in expected_path(case)) for case in cases]
    assert len(cases) == 240
    # Paired geometry controls start identically and answer the actual follow-up.
    same = [c for c in cases if c["family"] == "identical-position"]
    distinct = [c for c in cases if c["family"] == "same-label-direction"]
    for a, b in zip(same, distinct, strict=True):
        assert a["turns"][0]["text"] == b["turns"][0]["text"]
        assert a["turns"][0]["expected"]["reply"] != b["turns"][0]["expected"]["reply"]
    # Five single-result branches share the words of the exact-duplicate control.
    assert len(set(scripts)) == 235
    assert all(len(s) >= 2 for s in scripts)
    assert {case["region"] for case in cases} == {"HCM", "HN", "OTHER"}


def test_mismatched_labels_do_not_steer_graph_or_hide_missing_turns():
    case = current_voice_case("book-01")
    wrong = copy.deepcopy(case)
    wrong["turns"][0]["expected"].update(pickup="sai", words=["không có"], operations=["confirm_booking"])
    actual = asyncio.run(execute_case(wrong))
    assert all(not row["failed"] for row in score(case, actual))
    assert set(score(wrong, actual)[0]["failed"]) == {"pickup", "words", "operations"}
    assert score(case, actual[:-1])[-1]["failed"]
    assert score(case, [*actual, actual[-1]])[-1]["failed"] == ["turn_id"]
    # Both names are present but assigning them to opposite roles must fail spoken UX.
    first = case["turns"][0]["expected"]
    actual[0]["text"] = first["dropoff"] + " rồi " + first["pickup"]
    assert "words" in score(case, actual)[0]["failed"]


@pytest.mark.parametrize(("kind", "variant"), [
    ("ask_number", "Bác vui lòng cho biết số thứ tự mình muốn chọn nhé."),
    ("ask_number", "Bác chọn số một hay số hai ạ?"),
    ("alternative", "Dạ, em chưa tra được cổng số 3. Mình đổi sang cổng chính được không ạ?"),
    ("ask_vehicle", "Bác muốn đi loại xe nào vậy ạ?"),
])
def test_spoken_equivalents(kind, variant):
    assert spoken_question(kind, variant)


def test_binding_does_not_excuse_wrong_audible_followup():
    case = generate()[0]
    rows = asyncio.run(execute_case(case))
    assert rows[0]["observed"]["binding"] == "CANDIDATE_LIST"
    rows[0]["text"] += " Bác có muốn đặt chuyến luôn không?"
    assert "spoken_question" in score(case, rows)[0]["failed"]
    assert not spoken_question("ask_vehicle", "Xe máy hai mươi nghìn đồng. Bác chọn xe nào?")
    assert not words_match(["cổng số 3", "cổng chính"], "Chọn cổng chính thay cho cổng số 3 nhé?", "alternative")


@pytest.mark.parametrize(("template", "flagged", "failures"), [
    ("{text}", 0, {}),
    ("{text} {text}", 4, {}),
    ("{text} GHIM!", 0, {"natural_wording": 4}),
])
def test_wording_controls_preserve_legacy_verdict(template, flagged, failures):
    case = current_voice_case("book-01")
    rows = asyncio.run(execute_case(case))

    async def replay(case, nlu, observed):
        observed.extend(dict(row, text=template.format(text=row["text"])) for row in rows)

    with patch("eval.release.transcript_eval.execute_case", replay):
        report = asyncio.run(run([case], "fixture", None))
    assert report["diagnostics"][DUPLICATE_REPLY] == {"evaluated": 4, "flagged": flagged}
    assert report["failed_fields"] == failures
    assert report["failed_cases"] == ([case["case_id"]] if failures else [])


def test_verbatim_recall_across_turns_and_missing_reply():
    case = next(c for c in generate() if c["case_id"] == "list-recall-01")
    rows = asyncio.run(execute_case(case))
    # The customer explicitly asks to hear the choices again on the second turn.
    rows[1]["text"] = rows[0]["text"]
    details = score(case, rows[:2])
    assert [row["diagnostics"][DUPLICATE_REPLY] for row in details] == [False, False, None, None]


@pytest.mark.parametrize(("reply", "expected"), [
    ("  Dạ vâng.\nDạ vâng.  ", True),
    ("Dạ vâng. Dạ vâng!", False),
    ("Dạ vâng. dạ vâng.", False),
    ("Dạ vâng. Dạ vâng. Bác chọn xe nào?", False),
    ("  ", None),
])
def test_verbatim_double_scope(reply, expected):
    assert immediate_verbatim_double(reply) is expected


def test_finite_aliases_keep_city_gate_and_ambiguity():
    backend = FixedBackend(dict(places=["Hồ Hoàn Kiếm", "Văn Miếu"], pins=[], city="Hà Nội", map_faults=0))
    assert backend.place_key("Ho Guom, HN") == "Hồ Hoàn Kiếm"
    assert words_match(["Hồ Hoàn Kiếm", "Văn Miếu"], "Don tai Ho Guom den Van Mieu", "route")
    assert backend.place_key("cổng 2 Hồ Gươm") is None
    assert backend.place_key("Hồ Gươm, Đà Nẵng") is None
    backend.places.append("Hồ Gươm")
    assert backend.place_key("Hồ Gươm") is None


def test_live_budget_preserves_native_payload_and_stops_before_extra_call(monkeypatch):
    from src.services.voice_booking.deepseek import Completion, DeepSeekBookingClient
    monkeypatch.setenv("DEEPSEEK_API_KEY", "fixture")
    payloads = [{"messages": []}, {"max_completion_tokens": 2048}]
    with patch.object(DeepSeekBookingClient, "complete", return_value=Completion(200, {})) as http:
        with provider("deepseek", 2) as (nlu, usage):
            for payload in payloads:
                nlu._client.complete(payload)
            with pytest.raises(ValueError, match="limit exhausted"):
                nlu._client.complete({})
        assert [call.args[0] for call in http.call_args_list] == payloads
        assert usage["calls"] == 2 and usage["blocked"] == 1


def test_real_graph_skips_clarification_for_single_pin():
    case = current_voice_case("branch-pins-02")
    rows = asyncio.run(execute_case(case))
    assert [r["turn_id"] for r in rows] == ["t1", "t3"]
    assert all(not r["failed"] for r in score(case, rows))


def test_release_branch_rejects_reordered_and_extra_evidence():
    case = {"max_turns": 2, "turns": [
        {"id": "a", "expected": {}, "next_by_reply": {"CONFIRM_ROUTE": "c"}},
        {"id": "b", "expected": {}}, {"id": "c", "expected": {}},
    ], "expected_outcome": {"booking_count": 0}}
    start = {"turn_id": "a", "observed": {"reply_kind": "CONFIRM_ROUTE"}}
    end = {"turn_id": "c", "observed": {}}
    def check(rows):
        return scenario_result(case, {"turns": rows, "outcome": {"booking_count": 0}})
    assert check([start, end]) is True
    assert check([start]) is None
    assert check([{"turn_id": "a", "observed": {}}, end]) is None
    assert check([end, start]) is False
    assert check([start, end, end]) is False
    case["turns"][0]["next_by_reply"] = {"CONFIRM_ROUTE": "a"}
    assert matched_branch(case, [start, start])[1] is False
