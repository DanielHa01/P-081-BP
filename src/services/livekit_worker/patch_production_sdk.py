"""Reproduce the three LiveKit Agents 1.9.0 changes verified on production.

Apply only in the optional voice-worker image. All original files and resulting
bytes are checked before replacing any files. The application image and the
production deployment definition are unaffected.
"""

from hashlib import sha256
from importlib import metadata
from pathlib import Path


SDK_VERSION = "1.9.0"

# Zero-based source line ranges from the pinned wheel. The captured production
# versions add Adaptive diagnostics and propagate the final STT request ID.
# Preserve exact UTF-8 bytes to make this equivalent to the former bind mounts.
PATCHES = (
    (
        "inference/interruption.py",
        "71360b1e5bfda798626ab3ef90320e005d8466bc6dfeb1537db3474bf9615bfc",
        "efbd069607ffc9d3a65af74c63d289c1669ada297cd41ba53f57f1970e04486d",
        (
            (828, 828, (
                b'                    logger.warning("ADAPT_DEMO request id=%s", created_at)\n'
            )),
            (898, 898, (
                b'                        logger.warning("ADAPT_DEMO response id=%s verdict=interruption rtt_ms=%.1f", msg.created_at, (perf_counter_ns()-msg.created_at)/1e6)\n'
            )),
            (938, 938, (
                b'                        logger.warning("ADAPT_DEMO response id=%s verdict=window_complete rtt_ms=%.1f", msg.created_at, (perf_counter_ns()-msg.created_at)/1e6)\n'
            )),
        ),
    ),
    (
        "voice/agent_activity.py",
        "64505a83ca64e9faecfbcaa2059eef2015d52e4ada30f75a21d24bb78544f2c6",
        "fe19821e5cc1f5ddf405b2c3889f0a807da18d9181e94bc5b5a0f1fb6c1bb737",
        (
            (2740, 2740, (
                b'        logger.warning("ADAPT_DEMO decision interruption=%s agent_ended=%s", ev.is_interruption, ev.agent_ended)\n'
            )),
            (5516, 5516, (
                b'        logger.warning("ADAPT_DEMO fallback=vad reason=%s", type(error.error).__name__ if error else "unknown")\n'
            )),
        ),
    ),
    (
        "voice/audio_recognition.py",
        "a8ec70f6ff342d9ffb9301783c44f6382f5a4ea517585cf46a43ed8b90782036",
        "37637b2bed83bfcdb11c303dc2da16186ff23a86fc7430db5bc36041d5e54a37",
        (
            (156, 156, (
                b'    gsm_final_request_id: str | None\n'
            )),
            (300, 300, (
                b'    _gsm_final_provenance = True\n'
            )),
            (349, 349, (
                b'        self._gsm_final_request_id: str | None = None\n'
            )),
            (1344, 1344, (
                b'            self._gsm_final_request_id = ev.request_id if not self._audio_transcript else None\n'
            )),
            (1936, 1937, (
                b"            bind_final = getattr(getattr(self._hooks, 'stt', None), 'bind_sdk_final', None)\n"
                b'            if bind_final is None:\n'
                b'                committed = self._hooks.on_end_of_turn(end_of_turn)\n'
                b'            else:\n'
                b'                request_id = (manual_turn_snapshot.gsm_final_request_id\n'
                b'                              if manual_turn_snapshot is not None else self._gsm_final_request_id)\n'
                b'                with bind_final(request_id):\n'
                b'                    committed = self._hooks.on_end_of_turn(end_of_turn)\n'
            )),
            (2076, 2076, (
                b'            gsm_final_request_id=self._gsm_final_request_id,\n'
            )),
        ),
    ),
)


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def apply_production_patches() -> None:
    installation = metadata.distribution("livekit-agents")
    if installation.version != SDK_VERSION:
        raise RuntimeError(f"LiveKit Agents version must be {SDK_VERSION}")
    root = Path(installation.locate_file("livekit/agents"))
    updates = {}
    for relative, upstream_sha, production_sha, changes in PATCHES:
        path = root / relative
        original = path.read_bytes()
        actual = digest(original)
        if actual == production_sha:
            continue
        if actual != upstream_sha:
            raise RuntimeError(f"Unexpected upstream LiveKit source: {relative}")
        lines = original.splitlines(keepends=True)
        for start, end, replacement in reversed(changes):
            lines[start:end] = [replacement]
        patched = b"".join(lines)
        if digest(patched) != production_sha:
            raise RuntimeError(f"Production patch checksum mismatch: {relative}")
        updates[path] = patched

    for path, patched in updates.items():
        path.write_bytes(patched)


if __name__ == "__main__":
    apply_production_patches()
