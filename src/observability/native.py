"""Private correlation references shared by the Native LiveKit API and worker."""

import hmac
import os
import re
from uuid import UUID

_PROJECT = re.compile(r'[a-z][a-z0-9-]{4,28}[a-z0-9]')


def correlation_key() -> bytes | None:
    token = os.environ.get('GSM_LIVEKIT_WORKER_TOKEN', '').encode()
    return hmac.digest(token, b'gsm08:native-observability:v1', 'sha256') if len(token) >= 32 else None


def reference(key: bytes, kind: str, value) -> str | None:
    try:
        identity = UUID(str(value))
    except (TypeError, ValueError):
        return None
    return hmac.digest(key, kind.encode() + b':' + identity.bytes, 'sha256').hex()[:32]


def cloud_trace_fields(project: str, context) -> dict:
    if not context.is_valid or not _PROJECT.fullmatch(project):
        return {}
    return {
        'logging.googleapis.com/trace': f'projects/{project}/traces/{context.trace_id:032x}',
        'logging.googleapis.com/spanId': f'{context.span_id:016x}',
        'logging.googleapis.com/trace_sampled': context.trace_flags.sampled,
    }
