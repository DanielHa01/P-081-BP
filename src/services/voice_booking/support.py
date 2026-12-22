"""Cấu hình và file lock dùng chung, độc lập với provider/kiến trúc POC."""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[3]

def setting(name):
    value = os.environ.get(name, "").strip()
    if value:
        return value
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, separator, value = line.strip().removeprefix("export ").partition("=")
            if separator and key.strip() == name:
                value = value.strip()
                if value[:1] in ("'", '"') and value[-1:] == value[:1]:
                    return value[1:-1].strip()
                return value.split(" #", 1)[0].strip()
    return ""


@contextmanager
def ledger_lock(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_suffix(".lock").open("a+b") as lock:
        lock.seek(0, 2)
        if lock.tell() == 0:
            lock.write(b"0")
            lock.flush()
        lock.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield path
        finally:
            lock.seek(0)
            if os.name == "nt":
                msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)


# Hashed call reference of the voice turn being processed; set by the voice graph so the
# ledger can cap LLM requests per call. Unset outside a call (eval replay, POC).
NLU_CALL_REF: ContextVar[str | None] = ContextVar("gsm_nlu_call_ref", default=None)
NLU_LIMIT_CODE = "LLM_REQUEST_LIMIT"
_NLU_LEDGER_WRITE = Lock()
_DEFAULT_LIMITS = {"GSM_NLU_REQUESTS_PER_CALL": 40, "GSM_NLU_REQUESTS_PER_DAY": 2000}


def nlu_limit(name):
    if setting("GSM_NLU_DISABLE_LOCAL_CAP") == "1":
        return None
    raw = setting(name)
    if not raw:
        return _DEFAULT_LIMITS[name]
    value = int(raw)
    if value < 1:
        raise ValueError(f"{name} phải là số nguyên dương")
    return value


def record_nlu_request(path):
    """Reserve one LLM request in the ledger, refusing it past the per-call or per-day cap.

    The day is the UTC calendar day. A refusal raises GsmError LLM_REQUEST_LIMIT and writes nothing.
    """
    from src.gsm.auth import GsmError

    per_call, per_day = nlu_limit("GSM_NLU_REQUESTS_PER_CALL"), nlu_limit("GSM_NLU_REQUESTS_PER_DAY")
    call_ref, at = NLU_CALL_REF.get(), datetime.now(UTC)
    # Keep same-process Judge reservations from contending on the nonblocking file lock.
    with _NLU_LEDGER_WRITE, ledger_lock(path) as ledger:
        rows = [json.loads(line) for line in ledger.read_text(encoding='utf-8').splitlines()] if ledger.exists() else []
        if any(not isinstance(row, dict) or type(row.get('reserved_requests')) is not int or row['reserved_requests'] != 1 for row in rows):
            raise ValueError('Ledger NLU không hợp lệ; không tự reset')
        today = at.date().isoformat()
        scope = None
        if per_day is not None and sum(str(row.get('at_utc', ''))[:10] == today for row in rows) >= per_day:
            scope = "DAY"
        elif per_call is not None and call_ref is not None and sum(row.get('call_ref') == call_ref for row in rows) >= per_call:
            scope = "CALL"
        if scope is not None:
            raise GsmError(429, NLU_LIMIT_CODE, f"LLM request limit reached ({scope.lower()}).",
                           "ENABLE_MANUAL_OR_HANDOFF", False)
        entry = dict(at_utc=at.isoformat(), reserved_requests=1)
        if call_ref is not None:
            entry['call_ref'] = call_ref
        with ledger.open('a', encoding='utf-8', newline='\n') as stream:
            stream.write(json.dumps(entry)+'\n')
            stream.flush()
            os.fsync(stream.fileno())
