"""Single authenticated worker operation, with no browser or mutation API client."""

import json
import logging
import os
import time

from .authority import InvalidScopeError
from .session import PendingDispatchError

LOG = logging.getLogger(__name__)


class Backend:
    def __init__(self, config, scope, client):
        self.url = config.backend_url + "/api/v1/internal/voice/livekit/" + scope.call_session_id + "/heartbeat"
        self.token = config.worker_token
        self.client = client
        self.baseline_mode = config.baseline_mode
        self.native_graph_key = "native_graph" if config.production else "native_graph_qa"
        self.native_graph = config.native_graph
        self.trace = os.getenv('GSM_LIVEKIT_AUTHORITY_TRACE') == '1'

    async def __call__(self, body):
        started = time.perf_counter()
        async with self.client.post(self.url, json=body, headers={"X-LiveKit-Worker-Token": self.token},
                                    allow_redirects=False) as response:
            headers = time.perf_counter()
            if response.content_length is not None and response.content_length > 16384:
                raise InvalidScopeError("invalid heartbeat")
            raw = bytearray()
            async for chunk in response.content.iter_chunked(4096):
                raw.extend(chunk)
                if len(raw) > 16384:
                    raise InvalidScopeError("invalid heartbeat")
            data = json.loads(raw)
            if self.trace:
                LOG.warning('RTC heartbeat HTTP status=%s headers_ms=%.1f body_ms=%.1f', response.status,
                            (headers - started) * 1000, (time.perf_counter() - headers) * 1000)
            if response.status == 503 and data.get("error", {}).get("code") == "VOICE_DISPATCH_PENDING":
                raise PendingDispatchError
            if response.status == 503 and data.get("error", {}).get("code") == "TOOL_UNAVAILABLE":
                raise TimeoutError("authority read unavailable")
            if response.status != 200 or not isinstance(data.get("data"), dict):
                raise InvalidScopeError("heartbeat rejected")
            if data["data"].get("baseline_mode", "") != self.baseline_mode:
                raise InvalidScopeError("QA baseline mode mismatch")
            if (data["data"].get(self.native_graph_key, False) is not self.native_graph
                    or (self.native_graph_key == "native_graph_qa" and data["data"].get("native_graph"))):
                raise InvalidScopeError("native graph mode mismatch")
            return data["data"]
