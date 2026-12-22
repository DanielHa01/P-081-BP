"""Audit paired denominators and replay out-of-grid synthetic controls offline."""

import asyncio
import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np
from probe import digest, replay, sources

HERE = Path(__file__).resolve().parent
NEAR_MS = 987
ECHO_PATH = ((737, 1), (789, 0.32), (843, 0.14))


def check_baseline(result):
    expected = dict(silence=1, far=8, near=8, overlap=32)
    rows = result["rows"]

    def key(r):
        return (r["voice"], r["profile"], r["far_gain"])

    assert Counter(r["kind"] for r in rows) == expected
    assert len({r["pcm_sha256"] for r in rows}) == 49
    far = {key(r): r["on_ms"] for r in rows if r["kind"] == "far"}
    counts = {kind: Counter() for kind in expected}
    for r in rows:
        assert r["off_ms"] is None
        kind = r["kind"]
        t = r["on_ms"]
        if t is None:
            counts[kind]["no_cancel"] += 1
        elif kind == "far":
            counts[kind]["false_cancel"] += 1
        else:
            onset = result["playback_start_ms"] + r["near_offset_ms"]
            paired_far = far.get(key(r))
            if t < onset:
                counts[kind]["pre_near"] += 1
                assert t == paired_far
            elif t - onset > result["late_ms"]:
                counts[kind]["late"] += 1
            elif kind == "overlap" and paired_far is not None and t >= paired_far:
                counts[kind]["timely_at_or_after_far_control"] += 1
            else:
                counts[kind]["timely_before_far_control" if kind == "overlap" else "timely"] += 1
    assert counts == {
        "silence": {"no_cancel": 1},
        "far": {"false_cancel": 8},
        "near": {"timely": 8},
        "overlap": {"pre_near": 16, "timely_at_or_after_far_control": 2, "timely_before_far_control": 14},
    }
    return counts


def heldout_sources():
    # Reverse phrase roles and hold out a new cut, rate and mixing condition.
    # Integer index transforms avoid version-dependent resampler settings.
    voices, hashes = sources()
    index = np.arange(16000, dtype=np.int64)
    far = voices[0, 1][1600 + (index * 6 // 5)]
    near = voices[1, 0][2400 + (index * 5 // 6)]
    return far, near, hashes


def impulse_control():
    samples = bytearray(102400)
    start = NEAR_MS * 32
    samples[start : start + 8] = bytes.fromhex("ff3f00c0002000e0")
    return bytes(samples)


def mix(far, near, far_gain, near_gain):
    samples = np.zeros(51200)
    for delay, scale in ECHO_PATH:
        start = delay * 16
        samples[start : start + len(far)] += far_gain * scale * far
    start = NEAR_MS * 16
    samples[start : start + len(near)] += near_gain * near
    assert np.max(np.abs(samples)) < 1
    return np.rint(samples * 32767).astype("<i2").tobytes()


def forbid_network(event, _args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("Offline probe blocked network")


async def main():
    sys.addaudithook(forbid_network)
    result = json.loads((HERE / "result.json").read_text(encoding="utf-8"))
    baseline_counts = check_baseline(result)
    far, near, hashes = heldout_sources()
    rows = []
    for far_gain, near_gain in product((0, 0.003, 0.03), (0, 0.18)):
        pcm = mix(far, near, far_gain, near_gain)
        off_ms = await replay(pcm, False)
        on_ms = await replay(pcm, True)
        rows.append(dict(far_gain=far_gain, near_gain=near_gain, pcm_sha256=digest(pcm), off_ms=off_ms, on_ms=on_ms))
    impulse = impulse_control()
    impulse_on, impulse_off = await replay(impulse, True), await replay(impulse, False)
    assert impulse_on is None and impulse_off is None
    assert all(r["off_ms"] is None for r in rows)
    print(
        json.dumps(
            dict(
                baseline_counts=baseline_counts,
                near_ms=NEAR_MS,
                echo_path=ECHO_PATH,
                source_wav_sha256=hashes,
                impulse=dict(pcm_sha256=digest(impulse), on_ms=impulse_on, off_ms=impulse_off),
                rows=rows,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
