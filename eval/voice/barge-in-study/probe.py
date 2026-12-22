"""Offline PCM -> actual TurnSession/Silero -> host interrupt boundary. Run from repo root."""

import asyncio
import base64
import hashlib
import json
import sys
import wave
from importlib.metadata import version
from itertools import product
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import numpy as np

from src.services.voice_booking.audio import RATE, SileroStream
from src.services.voice_booking.gsm_turns import Presentation, VoiceReply
from src.services.voice_booking.host import VoiceHost, _Response, _VoiceCall

OUT = Path(__file__).resolve().parent
PLAY_START = 650
DURATION_MS = 3200
MODELS = {"direct": [(45, 1.0)], "reflected": [(120, 1.0), (168, 0.38), (216, 0.18)]}
ECHO_GAINS = (0.03, 0.25)
NEAR_GAINS = (0.10, 0.40)
OFFSETS = (40, 600)
LATE_MS = 300


def digest(b):
    return hashlib.sha256(b).hexdigest()


def sources():
    voices = {}
    hashes = {}
    for voice, side in product(range(2), range(2)):
        p = OUT / f"qa-{voice}-{side}.wav"
        with wave.open(str(p)) as w:
            assert (w.getframerate(), w.getsampwidth(), w.getnchannels()) == (16000, 2, 1)
            x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64)
        x = x[np.flatnonzero(np.abs(x) >= 64)[0] :][:22400]
        assert x.size == 22400
        voices[voice, side] = x * (0.75 / np.max(np.abs(x)))
        hashes[p.name] = digest(p.read_bytes())
    return voices, hashes


def signal(voices, voice, profile, gain_far, gain_near, offset):
    x = np.zeros(DURATION_MS * 16)

    def add(samples, ms, gain):
        start = (PLAY_START + ms) * 16
        x[start : start + len(samples)] += gain * samples

    if gain_far:
        for delay, factor in MODELS[profile]:
            add(voices[voice, 0], delay, gain_far * factor)
    if gain_near:
        add(voices[1 - voice, 1], offset, gain_near)
    assert np.max(np.abs(x)) < 1
    return np.rint(x * 32767).astype("<i2").tobytes()


async def replay(pcm, enabled, guard="ordinary", explicit=False):
    clock_ms = 0
    calls, sends, submits = [], [], []

    class Backend:
        def interrupt(self, ticket, epoch, response_id, reason):
            assert response_id == response.id and epoch == 0 and reason == "BARGE_IN"
            calls.append(clock_ms)

    async def send(suffix, **payload):
        sends.append(suffix)
        return True

    async def synced():
        pass

    call = _VoiceCall(
        VoiceHost(Backend(), None, None, None, origins=set(), auto_barge_in=enabled),
        SimpleNamespace(call_id=uuid4()),
        None,
    )
    call.send, call.sync = send, synced
    call.submit = lambda *args: submits.append(clock_ms)
    turn = str(uuid4())
    response = _Response(
        uuid4(),
        0,
        VoiceReply("QA", Presentation(0, {"purpose": "BOOKING"}) if guard == "booking" else None),
        started=True,
    )
    call.response = response
    await call.handle("client.audio.start", {"turn_id": turn})
    if guard != "before_first_pcm":
        response.first_pcm_capture = (turn, 0)
    if explicit:
        for identity, epoch in [(str(uuid4()), 0), (str(response.id), 1), (str(response.id), 0)]:
            await call.handle("client.interrupt", {"response_id": identity, "audio_epoch": epoch})
            if identity != str(response.id) or epoch != 0:
                assert not calls
    else:
        for i in range(len(pcm) // 640):
            clock_ms = (i + 1) * 20
            await call.handle(
                "client.audio.append",
                {
                    "turn_id": turn,
                    "chunk_index": i,
                    "pcm_s16le_base64": base64.b64encode(pcm[i * 640 : (i + 1) * 640]).decode("ascii"),
                },
            )
            if calls:
                break
    call.capture.close()
    assert len(calls) <= 1 and not submits
    if calls:
        assert call.response is None and (explicit or "input.started" in sends)
    return calls[0] if calls else None


async def main():
    def offline(event, args):
        if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
            raise RuntimeError("Offline probe blocked network")

    sys.addaudithook(offline)
    voices, wav_hash = sources()
    rows = []

    async def pair(kind, voice=0, profile="direct", far=0, near=0, offset=0):
        pcm = signal(voices, voice, profile, far, near, offset)
        row = dict(
            kind=kind,
            voice=voice,
            profile=profile,
            far_gain=far,
            near_gain=near,
            near_offset_ms=offset if near else None,
            pcm_sha256=digest(pcm),
        )
        for flag in (False, True):
            row["on_ms" if flag else "off_ms"] = await replay(pcm, flag)
        rows.append(row)

    await pair("silence")
    for v, p, g in product(range(2), MODELS, ECHO_GAINS):
        await pair("far", v, p, g)
    for v, g, o in product(range(2), NEAR_GAINS, OFFSETS):
        await pair("near", v, near=g, offset=o)
    for v, p, f, n, o in product(range(2), MODELS, ECHO_GAINS, NEAR_GAINS, OFFSETS):
        await pair("overlap", v, p, f, n, o)
    pcm = signal(voices, 0, "direct", 0, 0.4, 40)
    guards = {g: await replay(pcm, True, g) for g in ("booking", "before_first_pcm")}
    guards["explicit_after_two_stale_booking"] = await replay(pcm, False, "booking", explicit=True)
    detector = SileroStream(online=True)
    model_file = Path(detector.session._model_path)
    result = dict(
        rate=RATE,
        playback_start_ms=PLAY_START,
        late_ms=LATE_MS,
        clips=wav_hash,
        script_sha256=digest(Path(__file__).read_bytes()),
        onnx=model_file.name,
        model_sha256=digest(model_file.read_bytes()),
        runtime=detector.session.get_providers(),
        versions={x: version(x) for x in ("faster-whisper", "onnxruntime", "numpy")},
        guards=guards,
        rows=rows,
    )
    (OUT / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(len(rows), "paired conditions", guards)


if __name__ == "__main__":
    asyncio.run(main())
