"""Optional, short-lived Redis cache for VietMap provider responses."""

import hmac
import json
import time
from functools import lru_cache

from httpx import QueryParams
from redis import ConnectionPool, Redis
from redis.backoff import NoBackoff
from redis.connection import parse_url
from redis.exceptions import RedisError
from redis.retry import Retry

from src.services.voice_booking.timing import instant, span

_MAX_PAYLOAD_BYTES = 128 * 1024
_CACHE_ERRORS = (RedisError, OSError, TypeError, ValueError, RecursionError, OverflowError)


@lru_cache(maxsize=4)
def _connection(url):
    options = parse_url(url)
    # Dedicated timeout budget for best-effort lookups, including with URL overrides.
    options.update(
        socket_connect_timeout=0.05, socket_timeout=0.05, max_connections=4,
        decode_responses=False, health_check_interval=0, retry_on_timeout=False, retry_on_error=[],
        retry=Retry(NoBackoff(), 0),
    )
    return Redis.from_pool(ConnectionPool(**options))


def request_key(endpoint, scope, params, api_key):
    """Include the full effective provider request without exposing identifiers in Redis keys."""
    # Match HTTPX parameter serialization and preserve value order for repeated parameters.
    query = sorted(QueryParams(params).multi_items(), key=lambda pair: pair[0])
    encoded = json.dumps((scope, endpoint, query), ensure_ascii=True, separators=(",", ":"))
    digest = hmac.digest(api_key.encode(), encoded.encode(), "sha256").hex()
    return f"gsm08:vietmap:v1:{endpoint}:{digest}"


def lookup(url, endpoint, key, valid):
    """Return a validated cached response and a client for a subsequent best-effort refill."""
    name = f"vietmap.{endpoint}.cache"
    started = time.perf_counter()
    try:
        with span(f"{name}.lookup"):
            client = _connection(url)
            raw = client.get(key)
            data = json.loads(raw) if isinstance(raw, bytes) and len(raw) <= _MAX_PAYLOAD_BYTES else None
            hit = raw is not None and valid(endpoint, data)
    except _CACHE_ERRORS:
        instant(f"{name}.read_error", lookup_ms=round((time.perf_counter() - started) * 1000, 2), fallback=True)
        return None, None

    outcome = "hit" if hit else ("miss" if raw is None else "invalid")
    instant(f"{name}.{outcome}", lookup_ms=round((time.perf_counter() - started) * 1000, 2),
            api_calls_avoided=int(hit), fallback=not hit)
    return (data if hit else None), client


def _response_ttl(ttl, headers):
    freshness_names = {"max-age", "s-maxage"}
    directives = {}
    for directive in headers.get("Cache-Control", "").split(","):
        name, _, value = directive.partition("=")
        name = name.strip().lower()
        if name in freshness_names and name in directives:
            return 0
        directives[name] = value.strip().strip('"')
    vary = {field.strip().lower() for field in headers.get("Vary", "").split(",")}
    if ({"no-store", "no-cache", "private"} & directives.keys() or vary - {"", "accept-encoding"}
            or headers.get("Pragma", "").lower() == "no-cache"):
        return 0
    try:
        age = max(0, int(headers.get("Age", 0)))
        freshness = [int(directives[name]) - age for name in freshness_names & directives.keys()]
        return min([ttl, *freshness])
    except ValueError:
        return 0


def store(client, endpoint, key, data, ttl, headers):
    """Store only bounded JSON with expiry, honoring provider response cache directives."""
    ttl = _response_ttl(ttl, headers)
    if ttl <= 0:
        return
    try:
        encoded = json.dumps(data, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()
        if len(encoded) <= _MAX_PAYLOAD_BYTES:
            client.set(key, encoded, ex=ttl)
    except _CACHE_ERRORS:
        instant(f"vietmap.{endpoint}.cache.write_error")
