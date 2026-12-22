import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.voice_ui_qa_map_judge import _candidate_verdict, analyze_addresses
from src.agents import voice_address_judge
from src.gsm import vietmap
from src.gsm.auth import GsmError


def _interpret(query):
    return {"intent": "BOOK", "route_updates": {"pickup": {"operation": "SET", "query": query}}}


def _propose(candidate="pickup-1"):
    return {"pickup": {"action": "PROPOSE", "ids": [candidate]}, "dropoff": {"action": "KEEP", "ids": []}}


def test_judge_must_assess_every_pin_and_backend_asks_if_multiple_match():
    data = {"endpoints": {
        "pickup": {"candidates": [{"id": "p1"}, {"id": "p2"}, {"id": "p3"}]},
        "dropoff": {"candidates": []},
    }}
    result = {
        "pickup": {"status": "ASSESS", "matches": {"p1": "MATCH", "p2": "OTHER", "p3": "MATCH"}},
        "dropoff": {"status": "KEEP", "matches": {}},
    }
    assert _candidate_verdict(result, data)["pickup"] == {"action": "ASK", "ids": ["p1", "p3"]}
    result["pickup"]["status"] = "UNCLEAR"
    assert _candidate_verdict(result, data)["pickup"] == {"action": "ASK", "ids": []}
    result["pickup"]["matches"].pop("p3")
    with pytest.raises(ValueError):
        _candidate_verdict(result, data)


def test_judge_schema_omits_the_endpoint_without_candidates(monkeypatch):
    data = {"endpoints": {"pickup": {"candidates": [{"id": "pickup-1"}]}, "dropoff": {"candidates": []}}}
    result = {"pickup": {"status": "ASSESS", "matches": {"pickup-1": "MATCH"}}}

    def respond(_client, payload):
        properties = payload["response_format"]["json_schema"]["schema"]["properties"]
        assert list(properties) == ["pickup"]
        assert properties["pickup"]["properties"]["matches"]["required"] == ["pickup-1"]
        content = json.dumps(result)
        return SimpleNamespace(status_code=200, json=lambda: {
            "choices": [{"finish_reason": "stop", "message": {"content": content}}],
        })

    monkeypatch.setattr(voice_address_judge, "record_nlu_request", lambda _ledger: None)
    monkeypatch.setattr(voice_address_judge.gsm_voice_understanding, "post_completion", respond)
    assert voice_address_judge._judge(SimpleNamespace(model="test", ledger=None), data) == _propose()


def test_judge_reuses_static_prompt_across_calls_and_retry(monkeypatch):
    data = {"endpoints": {"pickup": {"candidates": [{"id": "pickup-1"}]}, "dropoff": {"candidates": []}}}
    prompt_file = Path(voice_address_judge.__file__).with_name("voice_address_judge_prompt.md")
    expected_prompt = prompt_file.read_text(encoding="utf-8")
    valid = {"pickup": {"status": "ASSESS", "matches": {"pickup-1": "MATCH"}}}
    responses = iter(({}, valid, valid))
    requests = []

    def forbid_read(*_args, **_kwargs):
        pytest.fail("Judge prompt was read during a request")

    def respond(_client, payload):
        requests.append(payload)
        content = json.dumps(next(responses))
        return SimpleNamespace(status_code=200, json=lambda: {
            "choices": [{"finish_reason": "stop", "message": {"content": content}}],
        })

    monkeypatch.setattr(Path, "read_text", forbid_read)
    monkeypatch.setattr(voice_address_judge, "record_nlu_request", lambda _ledger: None)
    monkeypatch.setattr(voice_address_judge.gsm_voice_understanding, "post_completion", respond)
    client = SimpleNamespace(model="deepseek-fixture", ledger=None)

    assert voice_address_judge._judge(client, data) == _propose()
    assert voice_address_judge._judge(client, data) == _propose()
    assert len(requests) == 3
    first, retry, second = requests
    assert first == second
    assert first["model"] == "deepseek-fixture"
    assert first["messages"][0]["content"] == expected_prompt
    assert retry["messages"][0]["content"] == (
        expected_prompt
        + "\nReturn the assessment instance only. Top-level keys must be exactly: pickup."
        + " Fill status and one MATCH or OTHER per supplied ID. Omit schema, properties and required wrappers."
    )
    assert {key: value for key, value in retry.items() if key != "messages"} == {
        key: value for key, value in first.items() if key != "messages"
    }
    assert retry["messages"][1:] == first["messages"][1:]


def test_place_uses_judge_choice_from_unfiltered_autocomplete(monkeypatch):
    calls = []

    def response(endpoint, params):
        calls.append((endpoint, params))
        if endpoint == "autocomplete":
            return [
                {"ref_id": "provider-1", "name": "Nhà Hát Lớn Hà Nội", "display": "Nhà Hát Lớn Hà Nội"},
                {"ref_id": "provider-2", "name": "Cổng Đón Trả Khách", "display": "Nhà Hát Lớn Hà Nội Cổng Đón Trả Khách"},
            ]
        return {"display": "Cổng Đón Trả Khách", "lat": 21.0242, "lng": 105.8574}

    def judge(data):
        assert [item["id"] for item in data["endpoints"]["pickup"]["candidates"]] == ["pickup-1", "pickup-2"]
        assert "provider-" not in str(data)
        return _propose("pickup-2")

    monkeypatch.setattr(vietmap, "_get", response)
    result = analyze_addresses("Đón ở cổng Nhà hát Lớn.", _interpret("Nhà hát Lớn"), judge)
    assert result["endpoints"]["pickup"]["verified"][0]["label"] == "Cổng Đón Trả Khách"
    assert calls[-1] == ("place", {"refid": "provider-2"})
    assert "provider-" not in str(result)


@pytest.mark.parametrize(("legacy_name", "place_city", "place_ward", "place_district", "kept"), [
    ("Thủ Đức", "Hồ Chí Minh", "Hiệp Bình", "", True),
    ("Bình Thạnh", "Hồ Chí Minh", "Hiệp Bình", "", True),
    (None, "Hồ Chí Minh", "Hiệp Bình", "", False),
    ("Thủ Đức", "Hà Nội", "Hiệp Bình", "", False),
    ("Thủ Đức", "Hồ Chí Minh", "Linh Xuân", "", False),
    ("Thủ Đức", "Hồ Chí Minh", "Hiệp Bình", "Quận 1", False),
])
def test_place_uses_legacy_locality_from_the_same_autocomplete_record(
        monkeypatch, legacy_name, place_city, place_ward, place_district, kept):
    query = f"Gigamall, {legacy_name or 'Thủ Đức'}"
    label = "Gigamall, Đường Phạm Văn Đồng, Phường Hiệp Bình, Thành phố Hồ Chí Minh"
    candidate = {
        "ref_id": "gigamall-ref", "display": label,
        "boundaries": [{"type": 0, "name": "Hồ Chí Minh"}, {"type": 2, "name": "Hiệp Bình"}],
    }
    if legacy_name:
        candidate["data_old"] = {"boundaries": [{"type": 1, "name": legacy_name}]}
    place = {"display": label, "city": place_city, "ward": place_ward, "district": place_district,
             "lat": 10.8245, "lng": 106.7228}

    def response(endpoint, params):
        if endpoint == "autocomplete":
            sibling = {**candidate, "ref_id": "sibling-ref",
                       "data_old": {"boundaries": [{"type": 1, "name": "Thủ Đức"}]}}
            return [candidate, sibling]
        assert params == {"refid": "gigamall-ref"}
        return place

    def judge(data):
        assert "data_old" not in str(data) and "gigamall-ref" not in str(data)
        return _propose()

    monkeypatch.setattr(vietmap, "_get", response)
    result = analyze_addresses(f"Đón ở {query}.", _interpret(query), judge)
    lookup = result["endpoints"]["pickup"]
    assert [entry["label"] for entry in lookup["verified"]] == ([label] if kept else [])
    assert lookup["rejected"] == ([] if kept else [{"id": "pickup-1", "reason": "CANDIDATE_INVALID"}])


def test_legacy_district_is_not_evidence_for_a_ward_with_the_same_number(monkeypatch):
    query = "Điểm thử, phường 1"
    candidate = {"ref_id": "same-ref", "city": "Hồ Chí Minh", "ward": "Hiệp Bình",
                 "data_old": {"district": "Quận 1"}}
    monkeypatch.setattr(vietmap, "_get", lambda *_: {
        "display": "Điểm thử, Hiệp Bình, TP.HCM", "city": "Hồ Chí Minh", "ward": "Hiệp Bình",
        "lat": 10.8245, "lng": 106.7228,
    })
    with pytest.raises(GsmError) as error:
        vietmap.resolve("same-ref", query, autocomplete=candidate)
    assert error.value.data["code"] == "CANDIDATE_INVALID"


@pytest.mark.parametrize(("transcript", "proposal"), [
    ("Đón ở số 11 phố Tràng Tiền.", "1 Tràng Tiền"),
    ("Đón ở số 11 phố Tràng Tiền.", "Tràng Tiền"),
    ("Đón ở số 11 phố Tràng Tiền.", "Đường Tràng Tìn"),
    ("Đón ở số 11 ngõ 2 Lạc Long Quân.", "2 Lạc Long Quân"),
])
def test_blocks_query_if_model_changes_or_drops_spoken_house_number(monkeypatch, transcript, proposal):
    def unexpected(*_args):
        pytest.fail("A changed numeric address must not reach VietMap or the judge")

    monkeypatch.setattr(vietmap, "_get", unexpected)
    result = analyze_addresses(transcript, _interpret(proposal), unexpected)
    assert result["endpoints"]["pickup"]["error"] == "HOUSE_NUMBER_UNGROUNDED"


def test_place_rejects_judge_pin_with_wrong_number_even_inside_bounds(monkeypatch):
    monkeypatch.setattr(vietmap, "_get", lambda endpoint, _params: (
        [{"ref_id": "provider-1", "name": "1 Tràng Tiền", "display": "1 Tràng Tiền"}]
        if endpoint == "autocomplete" else {"display": "1 Tràng Tiền", "lat": 21.0242, "lng": 105.8574}
    ))
    result = analyze_addresses("Đón ở số 11 phố Tràng Tiền.", _interpret("11 Tràng Tiền"), lambda _data: _propose())
    assert result["endpoints"]["pickup"]["verified"] == []
    assert result["endpoints"]["pickup"]["rejected"] == [{"id": "pickup-1", "reason": "ADDRESS_NUMBER_UNVERIFIED"}]


def test_judge_cannot_use_an_unknown_candidate_id(monkeypatch):
    def response(endpoint, _params):
        assert endpoint == "autocomplete"
        return [{"ref_id": "provider-1", "name": "Ga Hà Nội", "display": "Ga Hà Nội"}]

    monkeypatch.setattr(vietmap, "_get", response)
    result = analyze_addresses("Đón ở Ga Hà Nội.", _interpret("Ga Hà Nội"), lambda _data: _propose("dropoff-1"))
    assert result["judge_error"] == "JUDGE_INVALID_RESPONSE"
    assert result["endpoints"]["pickup"]["verified"] == []


def test_invalid_judge_json_retries_once_on_the_same_suggestions(monkeypatch):
    query = "Ga Hà Nội"
    calls = []
    shapes = iter([{"properties": {}}, {"pickup": {"status": "ASSESS", "matches": {"pickup-1": "MATCH"}}}])

    def completion(_client, payload):
        calls.append(payload)
        return SimpleNamespace(status_code=200, json=lambda: {
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(next(shapes))}}],
        })

    map_calls = []

    def lookup(endpoint, _params):
        map_calls.append(endpoint)
        return ([{"ref_id": "fixture", "display": query}] if endpoint == "autocomplete"
                else {"display": query, "city": "Hà Nội", "lat": 21.0242, "lng": 105.8574})

    monkeypatch.setattr(voice_address_judge, "record_nlu_request", lambda _ledger: None)
    monkeypatch.setattr(voice_address_judge.gsm_voice_understanding, "post_completion", completion)
    monkeypatch.setattr(vietmap, "_get", lookup)
    addresses, _ = voice_address_judge.checked_lookup(SimpleNamespace(model="test", ledger=None), query, "pickup", query)
    assert [address["display_address"] for address in addresses] == [query]
    assert map_calls == ["autocomplete", "place"] and len(calls) == 2
    assert calls[0]["messages"][1] == calls[1]["messages"][1]


def test_completed_schema_envelope_is_rejected_before_place_lookup(monkeypatch):
    query = "Ga Hà Nội"
    assessment = {"status": "ASSESS", "matches": {"pickup-1": "MATCH"}}
    envelope = {"type": "object", "properties": {"pickup": assessment}, "required": ["pickup"]}
    client = SimpleNamespace(model="test", ledger=None)
    result = SimpleNamespace(status_code=200, json=lambda: {
        "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(envelope)}}],
    })
    monkeypatch.setattr(voice_address_judge, "record_nlu_request", lambda _ledger: None)
    monkeypatch.setattr(voice_address_judge.gsm_voice_understanding, "post_completion", lambda *_: result)
    operations = []
    stages = []
    monkeypatch.setattr(voice_address_judge.timing, "instant", lambda stage, **fields: stages.append((stage, fields)))

    def autocomplete_only(endpoint, _params):
        operations.append(endpoint)
        assert endpoint == "autocomplete"
        return [{"ref_id": "fixture", "name": query, "display": query}]

    monkeypatch.setattr(vietmap, "_get", autocomplete_only)
    report = analyze_addresses(query, _interpret(query), lambda data: voice_address_judge._judge(client, data))
    assert report["judge_error"] == "JUDGE_INVALID_RESPONSE"
    assert report["judge_error_detail"] == "UNEXPECTED_ASSESSMENT_ROOT"
    assert report["endpoints"]["pickup"]["error"] is None
    assert report["endpoints"]["pickup"]["verified"] == []
    with pytest.raises(GsmError) as failure:
        voice_address_judge.checked_lookup(client, query, "pickup", query)
    assert failure.value.data["code"] == "ADDRESS_JUDGE_INVALID_FORMAT"
    assert not failure.value.data["retryable"]
    assert operations == ["autocomplete", "autocomplete"]
    assert ("graph.map_judge.lookup_failed", {"code": "JUDGE_INVALID_RESPONSE"}) in stages
