"""Replay the 24 frozen echo-only conditions. Run from the repository root."""

import argparse
import asyncio
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = Path.cwd()
STUDY = ROOT / "eval/voice/barge-in-study"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def matches_pin(path, expected):
    data = path.read_bytes()
    if digest(data) == expected:
        return True
    if path.suffix not in (".py", ".json"):
        return False
    # The historical study hashed checkout bytes. Git can convert text line endings.
    lf = data.replace(b"\r\n", b"\n")
    return expected in (digest(lf), digest(lf.replace(b"\n", b"\r\n")))


async def main(wavs):
    cfg = json.loads((HERE / "protocol.json").read_bytes())
    frozen = json.loads((HERE / "results.json").read_bytes())
    if digest((HERE / "protocol.json").read_bytes()) != frozen["protocol_sha256"]:
        raise ValueError("Protocol differs from the measured study")
    for path, expected in cfg["pins"].items():
        if not matches_pin(ROOT / path, expected):
            raise ValueError(f"Source differs from the measured study: {path}")
    sys.path[:0] = [str(STUDY / "reference"), str(STUDY / "vietnamese"), str(STUDY), str(ROOT)]
    import run as ref  # installs offline guard after Windows asyncio creates its internal socketpair

    # isort: split
    import numpy as np
    import probe
    import replay as vi

    from src.services.voice_booking.audio import SileroStream

    old = json.loads((STUDY / "vietnamese/results.json").read_bytes())
    original = json.loads((STUDY / "vietnamese/protocol.json").read_bytes())
    model = Path(SileroStream(online=True).session._model_path)
    assert digest(model.read_bytes()) == old["model_sha256"]
    far = [asset for asset in old["assets"] if asset["role"] == "far"]
    if wavs:
        inputs = vi.read_wavs(wavs, far)
    else:
        packet = ROOT / original["far_packet"]
        if digest(packet.read_bytes()) != old["artifacts"][original["far_packet"]]:
            raise ValueError("QA packet differs from the historical recording packet")
        with ZipFile(packet) as archive:
            inputs = {row[2]: archive.read(row[1]) for row in original["assets"]}
    excerpts = []
    for i, (name, _, wav_sha, *_) in enumerate(original["assets"]):
        data = inputs[wav_sha]
        assert digest(data) == wav_sha
        source, _ = vi.prepare(data)
        clip_sha = digest(np.rint(source * 32767).astype("<i2").tobytes())
        meta = next(asset for asset in far if asset["pair"] == i)
        assert clip_sha == meta["excerpt_sha256"]
        excerpts.append((name, wav_sha, clip_sha, source))

    paths = cfg["paths_ms_factor"]
    assert probe.PLAY_START == 650 and probe.RATE == 16000 and probe.DURATION_MS == 3200
    assert list(probe.ECHO_GAINS) == cfg["gains"]
    assert all(paths[k] == [list(tap) for tap in probe.MODELS[k]] for k in ("direct", "reflected"))
    assert paths["delayed"] == paths["reflected"][:1]
    shift = (paths["delayed"][0][0] - paths["direct"][0][0]) * (probe.RATE // 1000) * 2
    previous = {r["hash"]: r["arms"] for r in old["observations"] if r["kind"] == "far"}
    matched = set()
    rows = []
    for name, wav_sha, clip_sha, source in excerpts:
        sent = ref.make_ref(source)
        for gain in cfg["gains"]:
            direct = probe.signal({(0, 0): source}, 0, "direct", gain, 0, 0)
            assert not any(direct[-shift:])  # Only silence is displaced beyond the horizon.
            echoes = {"direct": direct, "delayed": bytes(shift) + direct[:-shift],
                      "reflected": probe.signal({(0, 0): source}, 0, "reflected", gain, 0, 0)}
            arms = {}
            for path, pcm in echoes.items():
                mic = np.frombuffer(pcm, "<i2")
                host = await probe.replay(pcm, True)
                raw = ref.run_arm(mic, None, False)[0]
                one = ref.run_arm(mic, sent, True)[0]
                assert raw == host
                key = digest(pcm)
                arms[path] = dict(pcm_sha256=key, host_ms=host, raw_ms=raw, one_tap_ms=one)
                if key in previous:
                    assert host == previous[key]["auto"] and one == previous[key]["sent"]
                    matched.add(key)
            rows.append(dict(clip=name, gain=gain, wav_sha256=wav_sha, excerpt_sha256=clip_sha, paths=arms))
    assert matched == previous.keys() and len(matched) == 8
    transitions = {}
    for arm in ("host_ms", "raw_ms", "one_tap_ms"):
        transitions[arm] = {}
        for a, b in (("direct", "delayed"), ("delayed", "reflected")):
            counts = Counter()
            deltas = []
            for row in rows:
                left, right = (row["paths"][p][arm] for p in (a, b))
                counts[f"{int(left is not None)}->{int(right is not None)}"] += 1
                if left is not None and right is not None:
                    deltas.append(right - left)
            transitions[arm][a + "_to_" + b] = dict(n=len(rows), counts=counts, both_on_delta_ms=deltas)
    observed = dict(model_sha256=old["model_sha256"], historical_conditions_verified=len(matched),
                    conditions=sum(len(row["paths"]) for row in rows), transitions=transitions, rows=rows)
    for key, value in observed.items():
        if value != frozen[key]:
            raise ValueError(f"Replay differs from the measured study: {key}")
    print(json.dumps({"conditions": observed["conditions"], "transitions": transitions}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wavs", nargs="+", type=Path, help="Four agent WAVs, or their directory (default: local QA packet)")
    asyncio.run(main(parser.parse_args().wavs))
