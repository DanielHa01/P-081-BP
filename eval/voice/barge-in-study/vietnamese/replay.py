"""Audit the historical rows with stdlib, or verify them against eight supplied synthetic WAVs."""

import argparse
import asyncio
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
RESULT_SHA = "9add6404ac1a171ff658ca69dc3a96f9837da242ad231fe499da11fc9f9b9c73"
ARMS = {"default": "host cancel, automatic barge-in off", "auto": "host cancel, automatic barge-in on",
        "sent": "detector onset, sent reference", "wrong": "detector onset, different reply"}


def read_frozen(name, expected):
    data = (HERE / name).read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Frozen bytes differ: {name}")
    return json.loads(data)


def latency_range(times):
    return [min(times), median(times), max(times)] if times else None


def summarize(rows, timely_ms):
    echo = {(r["pair"], r["path"]): r["arms"] for r in rows if r["kind"] == "far"}
    summary = {}
    for arm in ARMS:
        summary[arm] = table = {}
        for kind in ("far", "near", "both", "silent-mic", "all-silent"):
            group = [r for r in rows if r["kind"] == kind]
            counts = Counter()
            times, timely_times = [], []
            for row in group:
                first, onset = row["arms"][arm], row["onset"]
                if onset is None:
                    counts["quiet" if first is None else "false"] += 1
                elif first is None:
                    counts["absent"] += 1
                else:
                    elapsed = first - onset
                    times.append(elapsed)
                    if elapsed < 0:
                        counts["early"] += 1
                    elif elapsed > timely_ms:
                        counts["late"] += 1
                    else:
                        counts["timely"] += 1
                        timely_times.append(elapsed)
                        if kind == "both":
                            control = echo[row["pair"], row["path"]][arm]
                            advanced = control is None or first < control
                            counts["timely_advanced" if advanced else "timely_ambiguous"] += 1
            table[kind] = dict(n=len(group), **counts, latency_ms_min_med_max=latency_range(times),
                               timely_ms_min_med_max=latency_range(timely_times))
    return summary


def read_wavs(paths, assets):
    if len(paths) == 1 and paths[0].is_dir():
        paths = [p for p in paths[0].iterdir() if p.is_file() and p.suffix.lower() == ".wav"]
    expected = {asset["wav_sha256"] for asset in assets}
    if len(paths) != len(expected):
        raise ValueError(f"Expected exactly {len(expected)} WAVs, received {len(paths)}")
    files = {}
    for path in paths:
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest not in expected or digest in files:
            raise ValueError(f"Unexpected or duplicate WAV digest: {digest}")
        files[digest] = data
    return files


def prepare(data):
    import numpy as np

    from src.services.voice_booking.voice_pcm import wav_to_pcm

    pcm = np.frombuffer(wav_to_pcm(data), "<i2").astype(np.float64)
    start = int(np.flatnonzero(abs(pcm) >= 64)[0])
    clip = pcm[start:start + 22400].copy()
    clip *= 0.75 / max(abs(clip))
    clip = np.pad(clip, (0, 22400 - len(clip)))
    rms = np.sqrt(np.mean(clip.reshape(-1, 160) ** 2, axis=1))
    voiced = rms >= 10 ** (-45 / 20)
    onset_ms = int(np.flatnonzero(voiced[1:] & voiced[:-1])[0]) * 10
    return clip, onset_ms


async def replay(repo, protocol, frozen, files):
    # Import the checked-in study after asyncio initializes its local Windows socketpair.
    study = repo / "eval/voice/barge-in-study"
    settings = (study / "reference/frozen.json").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(settings).hexdigest() != frozen["artifacts"]["eval/voice/barge-in-study/reference/frozen.json"]:
        raise ValueError("Reference settings differ from the frozen study")
    sys.path[:0] = [str(study / "reference"), str(study), str(repo)]
    import numpy as np
    import probe
    import run as reference  # installs the original offline guard

    from src.services.voice_booking.audio import SileroStream

    model = Path(SileroStream(online=True).session._model_path)
    if hashlib.sha256(model.read_bytes()).hexdigest() != frozen["model_sha256"]:
        raise ValueError("Silero model differs from the measured model")
    clips, onsets = {}, {}
    for asset in frozen["assets"]:
        key = (asset["pair"], asset["role"])
        clips[key], onsets[key] = prepare(files[asset["wav_sha256"]])
        excerpt = np.rint(clips[key] * 32767).astype("<i2").tobytes()
        if probe.digest(excerpt) != asset["excerpt_sha256"] or onsets[key] != asset["sustained_onset_delta_ms"]:
            raise ValueError(f"Prepared excerpt differs for {key}")

    def conditions():
        for i, path, far, near, offset in protocol["blocks_pair_path_farGain_nearGain_nearOffsetMs"]:
            sources = {(0, 0): clips[i, "far"], (1, 1): clips[i, "near"]}
            for kind in ("far", "near", "both"):
                pcm = probe.signal(sources, 0, path, 0 if kind == "near" else far, 0 if kind == "far" else near, offset)
                onset = None if kind == "far" else probe.PLAY_START + offset + onsets[i, "near"]
                yield i, path, kind, onset, pcm
        silence = bytes(probe.DURATION_MS * 32)
        for i in range(len(protocol["assets"])):
            yield i, "silent", "silent-mic", None, silence
        yield None, "silent", "all-silent", None, silence

    host = {}
    rows = []
    for i, path, kind, onset, pcm in conditions():
        digest = probe.digest(pcm)
        mic = np.frombuffer(pcm, "<i2")
        if digest not in host:
            off, auto = await probe.replay(pcm, False), await probe.replay(pcm, True)
            if auto != reference.run_arm(mic, None, False)[0]:
                raise ValueError(f"Raw detector and enabled host differ for {i}/{path}/{kind}")
            host[digest] = (off, auto)
        off, auto = host[digest]
        if i is None:
            sent = wrong = np.zeros(22400)
        else:
            sent, wrong = clips[i, "far"], clips[(i + 1) % len(protocol["assets"]), "far"]
        arms = {"default": off, "auto": auto, "sent": reference.run_arm(mic, reference.make_ref(sent), True)[0],
                "wrong": reference.run_arm(mic, reference.make_ref(wrong), True)[0]}
        rows.append(dict(pair=i, path=path, kind=kind, onset=onset, hash=digest, arms=arms))
    for expected, actual in zip(frozen["observations"], rows, strict=True):
        if expected != actual:
            raise ValueError(f"Replay differs for {actual['pair']}/{actual['path']}/{actual['kind']}: {actual}")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wavs", nargs="+", type=Path, help="Eight WAVs in any order, or a folder containing exactly eight")
    parser.add_argument("--repo", type=Path, default=Path.cwd(), help="Product checkout for PCM replay (default: current directory)")
    args = parser.parse_args()
    result = read_frozen("results.json", RESULT_SHA)
    protocol = read_frozen("protocol.json", result["protocol_sha256"])
    rows = result["observations"]
    if args.wavs:
        files = read_wavs(args.wavs, result["assets"])
        rows = asyncio.run(replay(args.repo.resolve(), protocol, result, files))
    summary = summarize(rows, timely_ms=300)
    unique = len({r["hash"] for r in rows})
    if (len(rows), unique, summary) != (result["conditions"], result["unique_mic"], result["summary"]):
        raise ValueError("Computed counts or timing differ from frozen aggregates")
    print(json.dumps(dict(mode="pcm-replay" if args.wavs else "rows-only", arms=ARMS,
                          conditions=len(rows), unique_mic=unique, summary=summary), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
