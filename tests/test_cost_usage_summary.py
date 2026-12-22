"""Synthetic GoogleVoiceUsage reservations and terminal receipts, adapted from the donor QA test."""

import hashlib
import json
import math
import subprocess
import sys

import pytest

from eval.cost.usage_summary import summarize

CARD = {"currency": "USD", "price_revision": "synthetic-v1", "unit_prices": {"stt_per_second": 0.01, "tts_per_character": 0.01}}


def pair(attempt, service, units, *, model="m", status="success", latency=1000.0, **extra):
    common = {"attempt_id": attempt, "provider": "google", "service": service, "model": model}
    return [
        {**common, "at_utc": "2026-11-25T12:00:00+00:00", "status": "reserved",
         "requested_units": units, "reserved_units": math.ceil(units)},
        {**common, "at_utc": "2026-11-26T12:00:00+00:00", "status": status, "latency_ms": latency, **extra},
    ]


def test_complete_control_keeps_donor_arithmetic_and_interpolates_adapter_duration():
    rows = (pair("a", "stt", 1.4, billed_audio_seconds=2.0, latency=900) + pair("b", "stt", 2.6, billed_audio_seconds=3.0)
            + pair("c", "tts", 100, latency=500) + pair("d", "tts", 300, latency=2500))
    report = summarize(rows, {"m": CARD})
    stt, tts = report["groups"]
    assert (stt["unit"], stt["known_units"], stt["complete_estimate_usd"]) == ("billed_audio_seconds", 5, 0.05)
    assert (tts["unit"], tts["known_units"], tts["complete_estimate_usd"]) == ("requested_characters", 400, 4.0)
    assert report["latency_quantile_method"] == "linear_interpolation"
    assert tts["successful_adapter_attempt_ms"] == {"n": 2, "p50": 1500.0, "p95": 2400.0}
    assert "successful_rpc_ms" not in tts
    assert report["complete_estimate_usd"] == report["known_subtotal_usd"] == 4.05


def test_missing_stt_bill_has_no_zero_dollar_estimate():
    report = summarize(pair("a", "stt", 2, billed_audio_seconds=None), {"m": CARD})
    [stt] = report["groups"]
    assert (stt["completed"], stt["missing_units_on_matched_success"], stt["with_known_units"]) == (1, 1, 0)
    assert stt["known_units"] is report["known_subtotal_usd"] is report["complete_estimate_usd"] is None


def test_partial_tts_and_retries_are_counted_by_attempt():
    paid = pair("retry", "tts", 100)
    failed = pair("first", "tts", 100, status="error", outcome_unknown=True)
    pending = pair("pending", "tts", 50)[:1]
    orphan = pair("orphan", "tts", 25)[1:]
    report = summarize(paid + failed + pending + orphan + paid + failed, {"m": CARD})
    [tts] = report["groups"]
    assert (tts["attempts"], tts["completed"], tts["errors"], tts["pending"], tts["missing_reservation"]) == (4, 3, 1, 1, 1)
    assert (tts["with_known_units"], tts["known_units"], report["known_subtotal_usd"]) == (1, 100, 1.0)
    assert tts["complete_estimate_usd"] is report["complete_estimate_usd"] is None


def test_no_price_keeps_units_and_empty_cohort_has_no_estimate():
    [group] = summarize(pair("a", "tts", 9))["groups"]
    assert group["known_units"] == 9 and group["usd_per_unit"] is None
    assert group["known_subtotal_usd"] is group["complete_estimate_usd"] is None
    assert summarize([])["complete_estimate_usd"] is None


@pytest.mark.parametrize("index,reason", [(0, "pending"), (1, "missing_reservation")])
def test_single_unmatched_row_has_no_cost(index, reason):
    [group] = summarize([pair("one", "tts", 100)[index]], {"m": CARD})["groups"]
    assert group[reason] == 1
    assert group["known_units"] is group["known_subtotal_usd"] is group["complete_estimate_usd"] is None


def test_success_without_requested_tts_characters_cannot_use_reserved_quota():
    rows = pair("a", "tts", 20)
    del rows[0]["requested_units"]
    [group] = summarize(rows, {"m": CARD})["groups"]
    assert group["missing_units_on_matched_success"] == 1 and group["complete_estimate_usd"] is None


def test_zero_bill_is_distinct_from_missing_evidence():
    rows = pair("a", "stt", 2, billed_audio_seconds=0)
    assert summarize(rows, {"m": CARD})["complete_estimate_usd"] == 0


def test_disagreeing_receipts_for_one_attempt_fail_closed():
    rows = pair("a", "tts", 20)
    with pytest.raises(ValueError, match="Conflicting receipts"):
        summarize([*rows, {**rows[-1], "status": "error"}])


@pytest.mark.parametrize("change", [{"currency": "EUR"}, {"unit_prices": {"tts_per_character": -1}}])
def test_invalid_price_is_rejected_before_reporting_usd(change):
    with pytest.raises(ValueError, match="price card"):
        summarize(pair("a", "tts", 1), {"m": {**CARD, **change}})


def test_cli_groups_models_and_reports_price_and_input_provenance(tmp_path):
    ledger = tmp_path / "synthetic.jsonl"
    rows = pair("a", "tts", 10, model="standard") + pair("b", "tts", 10, model="hd")
    ledger.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    cmd = [sys.executable, "-B", "-m", "eval.cost.usage_summary", "--ledger", str(ledger)]
    for model, rate in (("standard", 0.01), ("hd", 0.02)):
        path = tmp_path / f"{model}.json"
        card = {**CARD, "price_revision": f"synthetic-{model}", "unit_prices": {"tts_per_character": rate}}
        path.write_text(json.dumps(card), encoding="utf-8")
        cmd += ["--price-card", model, str(path)]
        output = json.loads(subprocess.check_output(cmd, text=True))
        if model == "standard":
            assert output["known_subtotal_usd"] == 0.1 and output["complete_estimate_usd"] is None
    assert output["ledger_sha256"] == hashlib.sha256(ledger.read_bytes()).hexdigest()
    assert output["currency"] == "USD" and output["complete_estimate_usd"] == pytest.approx(0.30)
    assert [(row["model"], row["price_revision"], row["usd_per_unit"]) for row in output["groups"]] == [
        ("hd", "synthetic-hd", 0.02), ("standard", "synthetic-standard", 0.01)]


def test_cli_rejects_repeated_ledger_in_either_order_without_output(tmp_path):
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    for path, units in ((a, 40), (b, 100)):
        path.write_text("".join(json.dumps(row) + "\n" for row in pair(path.stem, "tts", units)), encoding="utf-8")
    cmd = [sys.executable, "-B", "-m", "eval.cost.usage_summary"]
    for first, second in ((a, b), (b, a), (a, a)):
        result = subprocess.run([*cmd, "--ledger", first, "--ledger", second], capture_output=True, text=True)
        assert result.returncode == 2 and result.stdout == ""
        assert result.stderr.splitlines()[-1].endswith("error: --ledger must be supplied exactly once")
