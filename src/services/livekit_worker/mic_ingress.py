"""Read-only microphone-ingress diagnostics for authorized synthetic staging sessions.

A public RoomIO ``AudioInputOptions.noise_cancellation`` FrameProcessor that returns every frame object
untouched (same object, no copy, no mutation) and only aggregates bounded numeric statistics: frame and sample
counts, RMS/peak level, inter-frame gaps and a monotonic interval. Samples are read in place from the SDK's
read-only int16 view: no PCM copy is made. It is attached only when the existing worker
telemetry is active, and records only while the API's per-session grant is live. Any failure leaves audio flowing
unchanged. Never stores, copies or logs audio, tokens, identifiers or transcripts.
"""

import logging
import time

from livekit import rtc

from src.observability import worker as worker_telemetry

logger = logging.getLogger(__name__)
WINDOW_NS = 1_000_000_000          # one aggregated record per second per session
GAP_FACTOR = 2.5                   # a gap is an inter-arrival time beyond 2.5x the nominal frame duration
MAX_WINDOWS_PER_SESSION = 3600     # hard cap on records a single processor will ever emit
MAX_SAMPLES_PER_FRAME = 48_000     # frames above this (1 s at 48 kHz) are counted but not measured


class Window:
    """Bounded aggregate for one interval. Holds only integers; no audio."""

    __slots__ = ("frames", "samples", "sum_squares", "peak", "gaps", "max_gap_ns", "started_ns", "last_ns")

    def __init__(self, now_ns, last_ns=None):
        self.frames = self.samples = self.sum_squares = self.peak = self.gaps = self.max_gap_ns = 0
        self.started_ns, self.last_ns = now_ns, last_ns      # last_ns carries over so a gap spanning windows counts

    def add(self, pcm, count, now_ns, nominal_ns):
        self.frames += 1
        self.samples += count
        if pcm is not None:
            self.sum_squares += sum(sample * sample for sample in pcm)
            self.peak = max(self.peak, max(map(abs, pcm), default=0))
        if self.last_ns is not None and nominal_ns:
            gap = now_ns - self.last_ns
            if gap > nominal_ns * GAP_FACTOR:
                self.gaps += 1
                self.max_gap_ns = max(self.max_gap_ns, gap)
        self.last_ns = now_ns

    def record(self, now_ns, sample_rate):
        rms = int(1_000_000 * (self.sum_squares / self.samples) ** 0.5 / 32768) if self.samples else 0
        return {
            "frames": self.frames, "samples": self.samples, "sample_rate": sample_rate,
            "rms_micro": min(rms, 1_000_000), "peak_milli": min(1000 * self.peak // 32768, 1000),
            "gaps": self.gaps, "max_gap_ms": self.max_gap_ns // 1_000_000,
            "interval_ms": (now_ns - self.started_ns) // 1_000_000, "mono_ms": now_ns // 1_000_000,
        }


class MicIngressProcessor(rtc.FrameProcessor[rtc.AudioFrame]):
    """Pass-through processor. ``_process`` always returns the very frame it was given."""

    def __init__(self, scope, *, context=None, clock=time.monotonic_ns, emit=None):
        self._scope = scope
        self._context = context           # optional () -> dict of allowlisted ints (e.g. current generation)
        self._clock = clock
        self._emit = emit or worker_telemetry.observe
        self._window = None
        self._emitted = 0
        self._broken = False
        self._enabled = True

    @property
    def enabled(self) -> bool:
        return self._enabled

    @enabled.setter
    def enabled(self, value: bool) -> None:
        self._enabled = bool(value)

    def _on_stream_info_updated(self, *, room_name, participant_identity, publication_sid) -> None:
        self._window = None               # new track/lease: never aggregate across it

    def _on_credentials_updated(self, *, token, url) -> None:
        pass

    def _close(self) -> None:
        self._window = None

    def _authorized(self) -> bool:
        telemetry = worker_telemetry.get()
        return telemetry is not None and telemetry.granted(getattr(self._scope, "session_id", ""))

    def _process(self, frame: rtc.AudioFrame) -> rtc.AudioFrame:
        if self._broken or not self._enabled:
            return frame
        try:
            self._observe(frame)
        except Exception:
            self._broken = True           # fail open: stop measuring, keep passing frames through
            self._window = None
            logger.warning("mic_ingress_diagnostics_disabled")
        return frame

    def _observe(self, frame) -> None:
        if self._emitted >= MAX_WINDOWS_PER_SESSION:
            return
        if not self._authorized():
            self._window = None           # revoked or never granted: zero records, nothing retained
            return
        now = self._clock()
        if self._window is None:
            self._window = Window(now)
        rate = int(frame.sample_rate)
        per_channel = int(frame.samples_per_channel)
        pcm = frame.data                  # read-only int16 memoryview owned by the frame; iterated, never copied or kept
        count = len(pcm)
        if not 0 < count <= MAX_SAMPLES_PER_FRAME or pcm.format != "h":
            pcm = None
        nominal = 1_000_000_000 * per_channel // rate if rate > 0 else 0
        self._window.add(pcm, count, now, nominal)
        if now - self._window.started_ns >= WINDOW_NS:
            fields = self._window.record(now, rate)
            self._window = Window(now, now)
            self._emitted += 1
            extra = self._context() if self._context else {}
            self._emit(self._scope, "mic_ingress", {**fields, **extra})
