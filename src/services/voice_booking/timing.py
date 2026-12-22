"""Opt-in timing logs with bounded numeric data and opaque identifiers."""

import json
import logging
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from uuid import UUID

from src.observability import outcomes, semantic
from src.observability import runtime as observability

_LOG = logging.getLogger("uvicorn.error.gsm_voice_timing")
_IDENTIFIERS: ContextVar[tuple[UUID | None, UUID | None, UUID | None]] = ContextVar(
    "voice_timing_identifiers", default=(None, None, None),
)
_observer = None
_detail_observer = None


def set_inspector(observer, detail_observer):
    """Attach observers from the dedicated local launcher only."""
    global _observer, _detail_observer
    _observer, _detail_observer = observer, detail_observer


def _event(stage):
    event = {"stage": stage, "at_unix_ms": time.time_ns() // 1_000_000}
    event.update({name: str(value) for name, value in zip(
        ("call_id", "turn_id", "response_id"), _IDENTIFIERS.get(), strict=True,
    ) if value is not None})
    return event


def detail(stage: str, **fields: str | int | bool | None) -> None:
    """Pass opted-in details to the local inspector, outside the log pipeline."""
    if semantic.granted():
        semantic.emit(stage, **fields)  # QA-only, per-session grant; never raises
    if _detail_observer is not None and _IDENTIFIERS.get()[0] is not None:
        _detail_observer(_event(stage), fields)


@contextmanager
def binding(*, call_id: UUID | None = None, turn_id: UUID | None = None, response_id: UUID | None = None):
    """Associate operations with the call, turn and response across asyncio.to_thread."""
    current_call, current_turn, current_response = _IDENTIFIERS.get()
    ids = (call_id or current_call, turn_id or current_turn, response_id or current_response)
    token = _IDENTIFIERS.set(ids)
    semantic_token = semantic.set_ids(*ids)
    try:
        yield
    finally:
        semantic.reset_ids(semantic_token)
        _IDENTIFIERS.reset(token)


def _enabled() -> bool:
    return os.getenv("GSM_VOICE_TRACE") == "1" and _LOG.isEnabledFor(logging.INFO)


def instant(stage: str, **metrics: int | float | bool) -> None:
    """Record timing, counts, and status flags without customer or provider content."""
    observability.marker(stage)
    call_id, turn_id, response_id = _IDENTIFIERS.get()
    outcomes.timing_event(stage, call_id=call_id, turn_id=turn_id, response_id=response_id, **metrics)
    if semantic.granted() and (stage.startswith(('voice.endpoint.', 'voice.cancel.', 'voice.capture.',
                                                'voice.playback.', 'voice.response.', 'voice.session.',
                                                'voice.tts.failure.'))
                               or stage in {'voice.first_chunk', 'voice.input.started', 'voice.transport.failed'}):
        semantic.emit('voice.interaction', source='api', stage=stage, metrics=metrics)
    if not _enabled():
        return
    event = _event(stage)
    event.update({key: value for key, value in metrics.items() if type(value) in (int, float, bool)})
    _LOG.info("GSM_VOICE_TRACE %s", json.dumps(event, separators=(",", ":")))
    if _observer is not None:
        _observer(event)


@contextmanager
def span(stage: str, **metrics: int | float | bool):
    """Measure a named operation and record whether it completed."""
    with observability.phase(stage):
        if not _enabled():
            yield
            return
        started = time.perf_counter()
        ok = False
        try:
            yield
            ok = True
        finally:
            instant(stage, elapsed_ms=round((time.perf_counter() - started) * 1000, 2), ok=ok, **metrics)
