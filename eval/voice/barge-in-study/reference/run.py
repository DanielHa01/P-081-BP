"""Compare far-end echo rejection and near-speech detection on frozen synthetic PCM."""

import argparse
import hashlib
import json
import sys
import time
from collections import Counter
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
P = json.loads((HERE / "frozen.json").read_text())


def forbid_network(event, args):
    if event in {"socket.connect", "socket.getaddrinfo", "socket.sendto"}:
        raise RuntimeError("offline evaluation")


sys.addaudithook(forbid_network)
import numpy as np  # noqa: E402 -- install the offline guard before importing the audio stack

FRAME = P["frame_samples"]
H = P["fit_samples"]
D = P["max_delay_samples"]
RATE = P["sample_rate"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


class OneTap:
    """Previous mic frames fit one signed gain/delay; current mic is used only for subtraction."""

    def __init__(self):
        self.ref = np.zeros(D + H)
        self.mic = np.zeros(H)
        self.active_frames = 0
        self.fft_size = 1 << (D + H + H - 2).bit_length()

    def feed(self, mic, sent):
        # Both histories end at the start of this frame. Pre-first-send history is silence.
        predicted = 0
        energy = self.mic @ self.mic
        if energy > 1e-12 and np.any(self.ref):
            products = np.fft.rfft(self.ref, n=self.fft_size) * np.fft.rfft(self.mic[::-1], n=self.fft_size)
            dots = np.fft.irfft(products, n=self.fft_size)[H - 1 : D + H]
            prefix = np.r_[0.0, np.cumsum(self.ref**2)]
            powers = np.maximum(0, prefix[H:] - prefix[:-H])
            valid = powers >= H * P["min_reference_rms"] ** 2
            correlations = np.zeros_like(dots)
            np.divide(abs(dots), np.sqrt(energy * powers), out=correlations, where=valid)
            # Starts are in descending delay order. A tie goes to the shorter lag.
            start = D - np.argmax(correlations[::-1])
            if correlations[start] >= P["min_abs_correlation"]:
                gain = dots[start] / (powers[start] * (1 + P["ridge_relative"]))
                available = np.concatenate((self.ref, sent))
                predicted = gain * available[start + H : start + H + FRAME]
                self.active_frames += 1
        self.mic[:-FRAME] = self.mic[FRAME:]
        self.mic[-FRAME:] = mic
        self.ref[:-FRAME] = self.ref[FRAME:]
        self.ref[-FRAME:] = sent
        return np.clip(mic - predicted, -1, 32767 / 32768)


def run_arm(pcm, ref, assisted):
    from src.services.voice_booking.audio import SileroStream

    detector = SileroStream(online=True)
    candidate = OneTap() if assisted else None
    first = None
    frametimes = []
    begin = time.perf_counter()
    for offset in range(0, len(pcm), FRAME):
        start = time.perf_counter()
        mic = pcm[offset : offset + FRAME].astype(np.float64) / 32768
        if candidate is not None:
            # Nominal media position since first send. Reveal just this frame, no burst lookahead.
            sent = ref[offset : offset + FRAME].astype(np.float64) / 32768
            mic = candidate.feed(mic, sent)
        decisions = detector.feed(mic)
        if first is None and any(d.kind == "onset" for d in decisions):
            first = (offset + FRAME) * 1000 // RATE
        frametimes.append(1000 * (time.perf_counter() - start))
    return first, time.perf_counter() - begin, frametimes


def make_ref(source):
    ref = np.zeros(P["window_ms"] * 16, dtype="<i2")
    ref[: len(source)] = np.rint(32767 * source).astype("<i2")
    return ref


def group_summary(rows, arm):
    groups = {}
    for row in rows:
        k = (row["set"], row["reference"], row["kind"])
        groups.setdefault(k, []).append(row)
    result = []
    for (study, ref, kind), items in groups.items():
        counts = Counter()
        latencies = []
        for row in items:
            cancel, onset = row[arm], row["near_onset_ms"]
            if onset is None:
                counts["quiet" if cancel is None else "false"] += 1
            elif cancel is None:
                counts["miss"] += 1
            else:
                latency = cancel - onset
                latencies.append(latency)
                bucket = "early" if latency < 0 else "late" if latency > P["timely_ms"] else "timely"
                counts[bucket] += 1
                if kind == "both" and bucket == "timely":
                    echo = row[arm + "_far_control"]
                    counts["timely_advanced" if echo is None or cancel < echo else "timely_not_advanced"] += 1
        result.append(
            dict(
                set=study,
                reference=ref,
                kind=kind,
                n=len(items),
                **counts,
                first_minus_near_ms_min_median_max=np.percentile(latencies, [0, 50, 100]).tolist()
                if latencies
                else None,
            )
        )
    return result


def main(repo, output):
    if output.exists():
        raise SystemExit("Choose a new output file to preserve previous observations.")
    root = repo / "eval/voice/barge-in-study"
    sys.path[:0] = [str(repo), str(root)]
    import probe
    import review

    from src.services.voice_booking.audio import SileroStream

    detector = SileroStream(online=True)  # Warm the shared model, exclude load time from timing.
    wav, hashes = probe.sources()
    archived = json.loads((root / "result.json").read_text())
    held = json.loads((root / "heldout.json").read_text())
    heldrows = {r["pcm_sha256"]: r["on_ms"] for r in held["rows"]}
    assert archived["clips"] == hashes
    cases = []
    for r in archived["rows"]:
        side, profile = r["voice"], r["profile"]
        pcm = probe.signal(wav, side, profile, r["far_gain"], r["near_gain"], r["near_offset_ms"] or 0)
        assert sha(pcm) == r["pcm_sha256"]
        key = (side, profile, r["far_gain"])
        cases.append(
            (
                "grid",
                r["kind"],
                key,
                pcm,
                wav[side, 0],
                wav[1 - side, 0],
                650 + r["near_offset_ms"] if r["near_offset_ms"] is not None else None,
            )
        )

    far, near, _ = review.heldout_sources()
    wrong = wav[1, 1][: len(far)]
    for fg in (0, 0.003, 0.03):
        for ng in (0, 0.18):
            kind = "overlap" if ng and fg else "near" if ng else "far" if fg else "silence"
            pcm = review.mix(far, near, fg, ng)
            assert sha(pcm) in heldrows
            cases.append(("archived-held", kind, (fg,), pcm, far, wrong, 987 if ng else None))
    for offset in P["unseen_clock_offsets_samples"]:
        path = np.array(P["unseen_path_samples_since_first_send"]) + offset
        onset = int(path[0]) + P["unseen_near_minus_direct_samples"]
        for fg in [0, *P["unseen_far_gains"]]:
            for ng in (0, P["unseen_near_gain"]):
                if not (fg or ng):
                    continue
                x = np.zeros(P["window_ms"] * 16)
                for at, scale in zip(path, P["unseen_path_coefficients"], strict=True):
                    x[at : at + len(far)] += fg * scale * far
                x[onset : onset + len(near)] += ng * near
                assert np.max(abs(x)) < 1
                pcm = np.rint(32767 * x).astype("<i2").tobytes()
                kind = "overlap" if ng and fg else "near" if ng else "far"
                cases.append((f"unseen-{offset / 16:+.3f}ms", kind, (fg,), pcm, far, wrong, onset / 16 if ng else None))

    baseline = {r["pcm_sha256"]: r["on_ms"] for r in archived["rows"]} | heldrows
    rows, far_controls = [], {}
    runtime = {arm: {"seconds": 0, "audio_seconds": 0, "frames": []} for arm in ("raw", "one")}
    for study, kind, key, pcm, reference, mismatch, onset in cases:
        y = np.frombuffer(pcm, "<i2")
        raw, sec, times = run_arm(y, None, False)
        runtime["raw"]["seconds"] += sec
        runtime["raw"]["audio_seconds"] += len(y) / RATE
        runtime["raw"]["frames"].extend(times)
        if study in ("grid", "archived-held"):
            assert raw == baseline[sha(pcm)], (kind, raw, baseline[sha(pcm)])
        for label, x in (("sent", reference), ("wrong", mismatch)):
            one, sec, times = run_arm(y, make_ref(x), True)
            runtime["one"]["seconds"] += sec
            runtime["one"]["audio_seconds"] += len(y) / RATE
            runtime["one"]["frames"].extend(times)
            row = dict(
                set=study,
                reference=label,
                kind="both" if kind == "overlap" else kind,
                pcm_sha256=sha(pcm),
                group=key,
                near_onset_ms=onset,
                raw=raw,
                one=one,
            )
            rows.append(row)
            if kind == "far":
                far_controls[study, label, key] = row
    for row in rows:
        if row["kind"] == "both":
            pair = far_controls[row["set"], row["reference"], row["group"]]
            for arm in runtime:
                row[arm + "_far_control"] = pair[arm]
    for stats in runtime.values():
        stats["rtf"] = stats["seconds"] / stats["audio_seconds"]
        stats["frame_ms_p50_p95_p99"] = np.percentile(stats.pop("frames"), [50, 95, 99]).tolist()
    report = dict(
        model_sha256=sha(Path(detector.session._model_path).read_bytes()),
        clips=hashes,
        config_sha256=sha((HERE / "frozen.json").read_bytes()),
        script_sha256=sha(Path(__file__).read_bytes()),
        versions={p: version(p) for p in ("numpy", "onnxruntime", "faster-whisper")},
        runtime=runtime,
        summary={arm: group_summary(rows, arm) for arm in runtime},
        rows=rows,
    )
    with output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(len(cases), "paired mic conditions;", len(rows), "reference comparisons;", runtime)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    main(args.repo.resolve(), args.output)
