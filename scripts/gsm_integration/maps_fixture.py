"""Opt-in VietMap wire redirect for disposable integration processes ONLY."""

import os
from urllib.parse import urlsplit

import httpx


def install():
    """Redirect both VietMap routing profiles and address APIs to the loopback fixture."""
    origin = os.getenv("GSM_INTEGRATION_MAPS_FIXTURE", "")
    if not origin:
        return
    target = urlsplit(origin)
    database = urlsplit(os.environ["DATABASE_URL"])
    if target.hostname != "127.0.0.1" or not database.path.startswith("/gsm08_integration_"):
        raise ValueError("Maps fixture requires loopback HTTP and disposable integration database")
    from src.gsm import provider_http

    def send(method, url, *, headers, body, params):
        parts = urlsplit(url)
        if parts.hostname == "maps.vietmap.vn":
            # Drop even the synthetic token from fixture URLs.
            query = {k: v for k, v in (params or {}).items() if k != "apikey"}
            return httpx.request(method, origin + parts.path, json=body, params=query, timeout=5)
        return httpx.request(method, url, headers=headers, json=body, params=params, timeout=5)

    provider_http.send = send
