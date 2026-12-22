"""Mic-ingress diagnostics: frames are returned unchanged and telemetry is bounded (offline, no providers)."""

import struct
from types import SimpleNamespace

import pytest

pytest.importorskip("livekit.rtc")
from livekit import rtc  # noqa: E402

from src.gsm.livekit_api import DiagnosticEvent  # noqa: E402
from src.observability import worker  # noqa: E402
from src.services.livekit_worker import mic_ingress  # noqa: E402

RATE = 16000
SAMPLES = 320            # 20 ms


def frame(value=1000):
    return rtc.AudioFrame(struct.pack("<h", value) * SAMPLES, RATE, 1, SAMPLES)


class Clock:
    def __init__(self):
        self.now = 10_000_000_000

    def __call__(self):
        return self.now

    def tick(self, ms=20):
        self.now += ms * 1_000_000


def make(granted=True, **kwargs):
    records = []
    telemetry = SimpleNamespace(granted=lambda session: granted)
    scope = SimpleNamespace(session_id="s1")
    return mic_ingress.MicIngressProcessor(scope, emit=lambda s, e, f: records.append((e, f)), **kwargs), records, telemetry


@pytest.fixture(autouse=True)
def grant(monkeypatch):
    state = SimpleNamespace(telemetry=None)
    monkeypatch.setattr(worker, "get", lambda: state.telemetry)
    return state


def test_returns_same_frame_unchanged_and_aggregates(grant):
    processor, records, grant.telemetry = make(clock=(clock := Clock()))
    original = bytes(frame().data)
    sent = []
    for _ in range(60):
        item = frame()
        sent.append(item)
        assert processor._process(item) is item
        clock.tick()
    assert all(bytes(item.data) == original for item in sent)
    assert [event for event, _ in records] == ["mic_ingress"]
    fields = records[0][1]
    assert fields["frames"] == 51 and fields["samples"] == 51 * SAMPLES and fields["gaps"] == 0
    assert fields["rms_micro"] == pytest.approx(1_000_000 * 1000 / 32768, abs=1) and fields["interval_ms"] == 1000
    assert set(fields) <= worker.WORKER_EVENTS["mic_ingress"]


def test_gaps_counted(grant):
    processor, records, grant.telemetry = make(clock=(clock := Clock()))
    for step in (20, 20, 200, 20):
        processor._process(frame())
        clock.tick(step)
    assert processor._window.gaps == 1 and processor._window.max_gap_ns == 200_000_000


@pytest.mark.parametrize("granted,enabled", [(False, True), (True, False)])
def test_unauthorized_or_disabled_records_nothing_and_passes_frame(grant, granted, enabled):
    processor, records, grant.telemetry = make(granted=granted, clock=(clock := Clock()))
    processor.enabled = enabled
    for _ in range(120):
        item = frame()
        assert processor._process(item) is item
        clock.tick()
    assert records == [] and processor._window is None


def test_no_telemetry_means_no_records(grant):
    processor, records, _ = make(clock=(clock := Clock()))
    grant.telemetry = None
    for _ in range(120):
        item = frame()
        assert processor._process(item) is item
        clock.tick()
    assert records == []


def test_failure_fails_open_and_stops_measuring(grant):
    class Broken:
        sample_rate, num_channels, samples_per_channel = RATE, 1, SAMPLES
        data = None                                   # unreadable payload

    processor, records, grant.telemetry = make(clock=(clock := Clock()))
    item = Broken()
    assert processor._process(item) is item and processor._broken
    good = frame()
    assert processor._process(good) is good and records == []


def test_emit_failure_fails_open(grant):
    def boom(*args):
        raise RuntimeError("sink down")

    processor, _, grant.telemetry = make(clock=(clock := Clock()))
    processor._emit = boom
    for _ in range(60):
        item = frame()
        assert processor._process(item) is item
        clock.tick()
    assert processor._broken


def test_window_count_is_bounded(grant, monkeypatch):
    monkeypatch.setattr(mic_ingress, "MAX_WINDOWS_PER_SESSION", 2)
    processor, records, grant.telemetry = make(clock=(clock := Clock()))
    for _ in range(400):
        processor._process(frame())
        clock.tick()
    assert len(records) == 2


def test_track_change_resets_window(grant):
    processor, _, grant.telemetry = make(clock=(clock := Clock()))
    processor._process(frame())
    processor._on_stream_info_updated(room_name="r", participant_identity="p", publication_sid="t")
    assert processor._window is None


def test_context_adds_only_allowlisted_numbers(grant):
    processor, records, grant.telemetry = make(clock=(clock := Clock()), context=lambda: {"generation": 3})
    for _ in range(60):
        processor._process(frame())
        clock.tick()
    assert records[0][1]["generation"] == 3


def test_rtp_outbound_diagnostic_is_closed_numeric():
    event = DiagnosticEvent.model_validate({"kind": "rtp_outbound", "target": "microphone", "elapsed_ms": 1000,
                                            "packets": 50, "bytes": 4000, "audio_level_milli": 120})
    assert event.packets == 50
    for bad in ({"packets": "50"}, {"bytes": -1}, {"audio_level_milli": 1001}, {"packets": 1.5}, {"raw": "x"},
                {"label": "mic"}):
        with pytest.raises(Exception):
            DiagnosticEvent.model_validate({"kind": "rtp_outbound", **bad})


def test_gap_spanning_windows_is_kept(grant):
    processor, records, grant.telemetry = make(clock=(clock := Clock()))
    for _ in range(51):                              # closes the first window at the 51st frame
        processor._process(frame())
        clock.tick()
    clock.tick(300)
    processor._process(frame())
    assert processor._window.gaps == 1 and processor._window.frames == 1


def test_frame_data_is_not_copied_or_consumed(grant):
    processor, _, grant.telemetry = make(clock=(clock := Clock()))
    item = frame()
    view = item.data
    processor._process(item)
    assert item.data is view or item.data == view
