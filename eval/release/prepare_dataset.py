"""Prepare a private regional speech pack or inspect coverage of a frozen dataset."""

import argparse
import hashlib
import itertools
import json
import re
import shutil
import tempfile
from collections import Counter
from pathlib import Path

from .dataset import SCHEMA, digest, load_dataset, resolve_ref


def _rows(args):
    if args.rows:
        with args.rows.open(encoding="utf-8-sig") as stream:
            for index, line in enumerate(stream, 1):
                try:
                    yield json.loads(line)
                except json.JSONDecodeError as error:
                    raise ValueError(f"{args.rows.name}:{index}: invalid JSON") from error
        return
    try:
        from datasets import load_dataset as load_hub_dataset
    except ImportError as error:
        raise ValueError("Install datasets for Hub import or pass --rows for an offline export") from error
    stream = load_hub_dataset(args.repository, split=args.split, revision=args.revision,
                              streaming=True).decode(False)
    yield from stream


def _label(row, column):
    if column is None or row[column] is None:
        return None
    return str(row[column]) if str(row[column]).strip() else None


def _write_clip(args, row, audio_dir):
    source_id = _label(row, args.id_column)
    reference = row[args.text_column]
    if not source_id or not source_id.strip():
        raise ValueError("missing source ID")
    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("missing reference transcript")
    case_id = "clip-" + hashlib.sha256(source_id.encode()).hexdigest()[:24]
    wav = audio_dir / f"{case_id}.wav"
    audio = row[args.audio_column]
    if isinstance(audio, dict) and isinstance(audio.get("bytes"), bytes):
        wav.write_bytes(audio["bytes"])
    elif args.rows:
        relative = audio.get("path") if isinstance(audio, dict) else audio
        if not isinstance(relative, str):
            raise ValueError("expected a relative WAV path")
        source_path = resolve_ref(args.audio_root or args.rows.parent, relative)
        if not source_path.is_file():
            raise ValueError("missing WAV")
        shutil.copyfile(source_path, wav)
    else:
        raise ValueError("Hub row has no embedded audio bytes; prepare a local WAV export using --rows")

    region = _label(row, args.region_column)
    noise = _label(row, args.noise_column)
    speaker = _label(row, args.speaker_column)

    def canonical(raw, values, mapping):
        key = (raw or "").strip().casefold()
        return mapping.get(key, key if key in values else None)

    return {
        "case_id": case_id, "description": "Regional speech sample", "source": args.repository,
        "audio_ref": f"audio/{wav.name}", "audio_sha256": digest(wav), "audio_origin": args.audio_origin,
        "reference_text": reference, "primary_group": "region", "metrics": ["wer"],
        "source_row": {"id": source_id, "region": region, "noise": noise, "speaker": speaker},
        "conditions": {"region": canonical(region, {"north", "central", "south"}, args.region_map),
                       "noise": canonical(noise, {"quiet", "ambient", "simulated"}, args.noise_map)},
    }


def coverage(dataset):
    rows = list(dataset.speech.values())
    conditions = {}
    for key, levels in (("region", ["north", "central", "south"]), ("noise", ["quiet", "ambient", "simulated"])):
        counts = Counter(row["conditions"].get(key) or "unknown" for row in rows)
        conditions[key] = {level: counts[level] for level in [*levels, "unknown"]}
    scenarios = Counter(tag for case in dataset.journeys.values() for tag in case.get("scenarios", []))
    catalog = SCHEMA["$defs"]["journey"]["properties"]["scenarios"]["items"]["enum"]
    speakers = [row.get("source_row", {}).get("speaker") for row in rows]
    groups = Counter(row["primary_group"] for row in rows)
    return {"sha256": dataset.sha256, "speech": len(rows), "journeys": len(dataset.journeys),
            **conditions, "known_speakers": len(set(filter(None, speakers))),
            "unknown_speaker_clips": speakers.count(None), "hard_address": groups["hard_address"],
            "disfluency": groups["disfluency"], "scenarios": {tag: scenarios[tag] for tag in catalog}}


def import_speech(args):
    if not re.fullmatch(r"[0-9a-fA-F]{40}", args.revision):
        raise ValueError("--revision must be an immutable 40-character Hugging Face commit SHA")
    if args.limit is not None and args.limit <= 0:
        raise ValueError("--limit must be positive")
    if args.output.exists():
        raise ValueError("output directory already exists")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        root = Path(temp) / "pack"
        audio_dir = root / "audio"
        audio_dir.mkdir(parents=True)
        (root / "fixtures").mkdir()
        (root / "journeys.jsonl").touch()
        ids = set()
        with (root / "speech.jsonl").open("w", encoding="utf-8", newline="\n") as output:
            for index, row in enumerate(itertools.islice(_rows(args), args.limit), 1):
                try:
                    if not isinstance(row, dict):
                        raise ValueError("expected a JSON object")
                    clip = _write_clip(args, row, audio_dir)
                    if clip["case_id"] in ids:
                        raise ValueError("duplicate source ID")
                    ids.add(clip["case_id"])
                    output.write(json.dumps(clip, ensure_ascii=False) + "\n")
                except (KeyError, ValueError, OSError, TypeError) as error:
                    raise ValueError(f"source row {index}: {error}") from error
        manifest = {"dataset_version": args.dataset_version, "description": "Regional speech import",
                    "speech_file": "speech.jsonl", "journeys_file": "journeys.jsonl", "fixtures_dir": "fixtures",
                    "hf_source": {key: getattr(args, key) for key in ("repository", "revision", "split", "usage_terms")}}
        path = root / "manifest.json"
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        result = coverage(load_dataset(path))
        root.rename(args.output)
        return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    speech = commands.add_parser("import-hf")
    for name in ("repository", "revision", "split", "usage-terms"):
        speech.add_argument("--" + name, required=True)
    speech.add_argument("--output", type=Path, required=True)
    speech.add_argument("--rows", type=Path, help="Offline JSONL export of the selected revision and split")
    speech.add_argument("--audio-root", type=Path, help="Relative WAV paths in offline export resolve here")
    speech.add_argument("--dataset-version", default="gsm08-v1")
    speech.add_argument("--audio-origin", choices=["recorded", "tts", "synthetic"], required=True)
    speech.add_argument("--limit", type=int)
    for name, default in (("id", "filename"), ("text", "text"), ("region", "region"),
                          ("speaker", None), ("noise", None), ("audio", "audio")):
        speech.add_argument("--" + name + "-column", default=default)
    for name in ("region", "noise"):
        speech.add_argument("--" + name + "-map", type=Path, help="JSON object mapping raw labels to canonical values")
    inspect = commands.add_parser("coverage")
    inspect.add_argument("--manifest", type=Path, required=True)
    inspect.add_argument("--audio-root", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "coverage":
            result = coverage(load_dataset(args.manifest, args.audio_root))
        else:
            for name, allowed in (("region_map", {"north", "central", "south"}),
                                  ("noise_map", {"quiet", "ambient", "simulated"})):
                path = getattr(args, name)
                mapping = json.loads(path.read_text(encoding="utf-8-sig")) if path else {}
                if not isinstance(mapping, dict) or any(not isinstance(value, str) or value not in allowed for value in mapping.values()):
                    raise ValueError(f"invalid {name}; allowed outputs {sorted(allowed)}")
                setattr(args, name, {key.strip().casefold(): value for key, value in mapping.items()})
            result = import_speech(args)
        print(json.dumps(result, indent=2))
        return 0
    except (ValueError, OSError) as error:
        parser.exit(2, f"dataset: {error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
