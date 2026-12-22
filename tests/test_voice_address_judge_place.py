from contextvars import ContextVar
from threading import Event

from src.agents import voice_address_judge as judge
from src.gsm.auth import GsmError


def test_place_lookups_overlap_and_keep_judge_order(monkeypatch):
    second_started = Event()
    scope = ContextVar("test_place_scope", default=None)
    scope.set("current turn")

    def resolve(ref, query, *, autocomplete):
        assert scope.get() == "current turn"
        assert query == "query"
        assert autocomplete["ref_id"] == ref
        if ref == "first":
            assert second_started.wait(2), "Place lookups ran serially"
        elif ref == "second":
            second_started.set()
        else:
            raise GsmError(409, "CANDIDATE_INVALID", "Invalid candidate.", "CLARIFY")
        return {"display_address": ref, "location": {}}

    monkeypatch.setattr(judge.vietmap, "resolve", resolve)
    monkeypatch.setattr(judge.providers, "in_bounds", lambda _location: True)
    ids = ["first", "second", "invalid"]
    lookup = {"query": "query", "verified": [], "rejected": []}
    references = {ref: {"ref_id": ref} for ref in ids}

    addresses = judge._verify_place(lookup, {"ids": ids}, references)

    assert [address["display_address"] for address in addresses] == ["first", "second"]
    assert [item["id"] for item in lookup["verified"]] == ["first", "second"]
    assert lookup["rejected"] == [{"id": "invalid", "reason": "CANDIDATE_INVALID"}]
