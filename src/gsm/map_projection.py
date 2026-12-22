"""Bounded process-local active-quote display projection; never a DB receipt."""

from collections import OrderedDict
from copy import deepcopy
from datetime import datetime
from threading import Lock, Timer

from src.gsm.auth import now

_items = OrderedDict()
_lock = Lock()
_sweeper = None


def put(option_id, result, expires_at):
    """Keep optional geometry out of durable records, bounded by the active quote.

    Every provider is projected to the same shape: a GeoJSON LineString ([lng, lat])
    plus the provider and engine profile.
    """
    if not result.geometry:
        return
    item = {
        "provider": result.metrics.provider,
        "profile": result.profile or result.metrics.provider.lower(),
        "geometry": result.geometry,
        "expires_at": expires_at.isoformat(),
        "warnings": result.warnings,
    }
    with _lock:
        _purge()
        _items[str(option_id)] = item
        while len(_items) > 1000:
            _items.popitem(last=False)
        _schedule_purge()


def get(option_id):
    """Read a temporary map projection without changing business state or doing I/O."""
    with _lock:
        _purge()
        return deepcopy(_items.get(str(option_id)))


def _purge():
    expired = [key for key, value in _items.items() if datetime.fromisoformat(value["expires_at"]) <= now()]
    for key in expired:
        _items.pop(key)


def _schedule_purge():
    global _sweeper
    if _sweeper is None and _items:
        _sweeper = Timer(1, _expire)
        _sweeper.daemon = True
        _sweeper.start()


def _expire():
    global _sweeper
    with _lock:
        _purge()
        _sweeper = None
        _schedule_purge()
