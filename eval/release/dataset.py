import hashlib
import json
import wave
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from jsonschema import Draft202012Validator, FormatChecker


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def digest(path):
    with Path(path).open("rb") as artifact:
        return hashlib.file_digest(artifact, "sha256").hexdigest()


SCHEMA = read_json(Path(__file__).with_name("dataset.schema.json"))


def validate_record(kind, record):
    validator = Draft202012Validator(
        {**SCHEMA, "oneOf": [{"$ref": f"#/$defs/{kind}"}]}, format_checker=FormatChecker()
    )
    error = next(validator.iter_errors(record), None)
    if error:
        detail = error.context[0] if error.context else error
        raise ValueError(f"{kind} {detail.json_path}: {detail.message}")


def resolve_ref(root, reference):
    path = PurePosixPath(reference)
    if not path.parts or path.is_absolute() or ".." in path.parts or any(c in reference for c in "\\:\x00"):
        raise ValueError(f"Invalid relative artifact path: {reference!r}")
    resolved = root.joinpath(*path.parts).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ValueError(f"Artifact leaves its root: {reference!r}")
    return resolved


@dataclass(frozen=True)
class Dataset:
    manifest: dict
    sha256: str
    speech: dict
    journeys: dict
    fixtures: dict
    audio_paths: dict

    def case_modes(self):
        result = {(case_id, "audio"): case for case_id, case in self.speech.items()}
        result.update({(case_id, mode): case for case_id, case in self.journeys.items() for mode in case["modes"]})
        return result


def _read_lines(path, kind):
    result = {}
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        try:
            record = json.loads(line)
            validate_record(kind, record)
            case_id = record["case_id"]
            if case_id in result:
                raise ValueError(f"Duplicate case ID {case_id!r}")
            result[case_id] = record
        except ValueError as error:
            raise ValueError(f"{path.name}:{line_number}: {error}") from error
    return result


def load_dataset(manifest_path, audio_root=None):
    manifest_path = Path(manifest_path).resolve()
    root = manifest_path.parent
    audio_root = Path(audio_root).resolve() if audio_root else root
    manifest = read_json(manifest_path)
    validate_record("manifest", manifest)
    speech_path = resolve_ref(root, manifest["speech_file"])
    journey_path = resolve_ref(root, manifest["journeys_file"])
    speech = _read_lines(speech_path, "speech")
    journeys = _read_lines(journey_path, "journey")
    duplicates = speech.keys() & journeys.keys()
    if duplicates or not (speech or journeys):
        raise ValueError(f"Duplicate case IDs or empty dataset: {sorted(duplicates)}")
    inputs = {p.name: digest(p) for p in (manifest_path, speech_path, journey_path)}
    audio_paths = {}
    fixtures = {}

    def check_audio(record, label):
        reference = record["audio_ref"]
        path = resolve_ref(root, reference)
        if not path.is_file() and audio_root != root:
            path = resolve_ref(audio_root, reference)
        if not path.is_file():
            raise ValueError(f"{label}: missing WAV {reference}")
        if reference not in audio_paths:
            audio_paths[reference] = path
            inputs[f"audio/{reference}"] = digest(path)
        if inputs[f"audio/{reference}"] != record["audio_sha256"].lower():
            raise ValueError(f"{label}: WAV SHA-256 mismatch: {reference}")
        with wave.open(str(path), "rb") as wav:
            duration = wav.getnframes() * 1000 / wav.getframerate()
            if not duration or wav.getsampwidth() != 2 or wav.getnchannels() not in (1, 2):
                raise ValueError(f"{label}: expected nonempty 16-bit PCM mono/stereo WAV: {reference}")
            wav.setpos(wav.getnframes() - 1)
            if len(wav.readframes(1)) != wav.getsampwidth() * wav.getnchannels():
                raise ValueError(f"{label}: truncated WAV: {reference}")
        end = 0
        for start, stop in record.get("speech_segments_ms", []):
            if not (end <= start < stop <= duration + 1):
                raise ValueError(f"{label}: invalid speech segments: {reference}")
            end = stop

    source_ids = set()
    imported_hashes = {}
    for record in speech.values():
        case_id = record["case_id"]
        try:
            check_audio(record, case_id)
        except (wave.Error, EOFError) as error:
            raise ValueError(f"{case_id}: invalid WAV {record['audio_ref']}") from error
        if "hf_source" in manifest:
            if "source_row" not in record:
                raise ValueError(f"{case_id}: missing source_row for HF import")
            source_id = record["source_row"]["id"]
            if source_id in source_ids:
                raise ValueError(f"{case_id}: duplicate source row ID {source_id!r}")
            source_ids.add(source_id)
            checksum = record["audio_sha256"].lower()
            if checksum in imported_hashes:
                raise ValueError(f"{case_id}: duplicate audio from {imported_hashes[checksum]}")
            imported_hashes[checksum] = case_id

    fixture_root = resolve_ref(root, manifest["fixtures_dir"])
    fixture_ids = set()
    for case in journeys.values():
        reference = case["fixture_ref"]
        if reference not in fixtures:
            path = resolve_ref(root, reference)
            if not path.is_relative_to(fixture_root):
                raise ValueError(f"Invalid fixture location: {reference}")
            fixture = read_json(path)
            validate_record("fixture", fixture)
            if fixture["fixture_id"] in fixture_ids:
                raise ValueError(f"Duplicate fixture ID {fixture['fixture_id']!r}")
            fixture_ids.add(fixture["fixture_id"])
            fixtures[reference] = fixture
            inputs[reference] = digest(path)

        turns = case["turns"]
        ids = {turn["id"] for turn in turns}
        if len(ids) != len(turns):
            raise ValueError(f"Duplicate turn IDs in {case['case_id']}")
        for fault in fixtures[reference]["faults"]:
            if fault["turn_id"] not in ids:
                raise ValueError(f"Unknown fault turn {fault['turn_id']!r} in {case['case_id']}")
        for turn in turns:
            if "next_by_reply" in turn:
                if "max_turns" not in case:
                    raise ValueError(f"{case['case_id']}: branching requires max_turns")
                for target in turn["next_by_reply"].values():
                    if target is not None and target not in ids:
                        raise ValueError(f"{case['case_id']}/{turn['id']}: unknown branch turn {target}")
            if "speech_case_id" in turn and turn["speech_case_id"] not in speech:
                raise ValueError(f"Unknown speech case {turn['speech_case_id']!r}")
            if "audio_ref" in turn:
                check_audio(turn, f"{case['case_id']}/{turn['id']}")

    fingerprint = hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    return Dataset(manifest, fingerprint, speech, journeys, fixtures, audio_paths)
