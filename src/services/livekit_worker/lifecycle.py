"""Opt-in, content-free diagnostics for the LiveKit worker."""

import asyncio
import logging
import os
import time
from contextlib import contextmanager
from pathlib import Path

LOG = logging.getLogger(__name__)


def _memory_fields():
    """Linux worker memory, with VmHWM cumulative over this process."""
    try:
        lines = Path("/proc/self/status").read_text().splitlines()
        fields = dict(line.split(":", 1) for line in lines if line.startswith(("VmRSS:", "VmHWM:")))
        rss = int(fields["VmRSS"].split()[0])
        peak = int(fields["VmHWM"].split()[0])
        return f" rss_kib={rss} peak_rss_kib={peak}"
    except (OSError, KeyError, ValueError, IndexError):
        return ""


@contextmanager
def stage(name, *, memory=False):
    """Record a fixed stage label and exit status without logging exception text."""
    if os.environ.get("GSM_LIVEKIT_LIFECYCLE_DIAGNOSTICS") != "1":
        yield
        return

    started = time.monotonic()
    LOG.warning("livekit.lifecycle stage=%s outcome=start", name)
    outcome = "ok"
    try:
        yield
    except asyncio.CancelledError:
        outcome = "cancelled"
        raise
    except Exception:
        outcome = "error"
        raise
    finally:
        LOG.warning("livekit.lifecycle stage=%s outcome=%s elapsed_ms=%.1f%s",
                    name, outcome, (time.monotonic() - started) * 1000,
                    _memory_fields() if memory else "")
