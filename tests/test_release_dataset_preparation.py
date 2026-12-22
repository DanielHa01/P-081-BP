import json
import shutil
import sys
import wave
from pathlib import Path
from types import SimpleNamespace

import pytest

from eval.release.cli import main as release
from eval.release.dataset import digest, load_dataset
from eval.release.prepare_dataset import coverage, main


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")


def wav(path, sample):
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, 16000, 0, "NONE", ""))
        stream.writeframes(sample.to_bytes(2, "little") * 16000)


def setup_rows(root):
    rows = root / "rows.jsonl"
    wav(root / "one.wav", 1)
    dump(rows, {"filename": "a_b", "text": "đi về", "region": "NORTH", "audio": "one.wav"})
    return rows


def command(rows, output):
    return ["import-hf", "--rows", str(rows), "--output", str(output), "--repository", "example/speech",
            "--revision", "a" * 40, "--split", "test", "--usage-terms", "Private synthetic test data",
            "--audio-origin", "synthetic"]


def test_import_validate_and_fingerprint(tmp_path):
    rows = setup_rows(tmp_path)
    out = tmp_path / "pack"
    assert main(command(rows, out)) == 0
    manifest = out / "manifest.json"
    assert release(["validate-dataset", "--manifest", str(manifest)]) == 0
    initial = load_dataset(manifest)
    clip = next(iter(initial.speech.values()))
    assert clip["source_row"]["region"] == "NORTH"
    assert coverage(initial)["region"]["north"] == 1
    assert coverage(initial)["noise"]["unknown"] == 1
    assert "speech_segments_ms" not in clip
    clip["reference_text"] += " nhé"
    dump(out / "speech.jsonl", clip)
    edited = load_dataset(manifest).sha256
    assert initial.sha256 != edited
    wav(out / clip["audio_ref"], 2)
    clip["audio_sha256"] = digest(out / clip["audio_ref"])
    dump(out / "speech.jsonl", clip)
    assert edited != load_dataset(manifest).sha256


@pytest.mark.parametrize("change,reason", [
    ({"filename": "different"}, "duplicate audio"),
    ({}, "duplicate source ID"),
    ({"text": " "}, "missing reference transcript"),
    ({"audio": "absent.wav"}, "missing WAV"),
    ({"audio": "../outside.wav"}, "Invalid relative artifact path"),
])
def test_bad_source_rows_leave_no_pack(tmp_path, capsys, change, reason):
    rows = setup_rows(tmp_path)
    row = json.loads(rows.read_text(encoding="utf-8"))
    with rows.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps({**row, **change}) + "\n")
    with pytest.raises(SystemExit) as error:
        main(command(rows, tmp_path / "pack"))
    assert error.value.code == 2
    stderr = capsys.readouterr().err
    assert reason in stderr and ("source row 2" in stderr or "clip-" in stderr)
    assert not (tmp_path / "pack").exists()


def test_golden_branches_and_unknown_coverage(tmp_path):
    root = tmp_path / "golden"
    shutil.copytree(Path("eval/datasets/golden-starter"), root)
    manifest = root / "manifest.json"
    result = coverage(load_dataset(manifest))
    assert result["scenarios"]["changed_address"] == 1
    assert result["scenarios"]["timeout_after_commit"] == 0
    row = json.loads((root / "journeys.jsonl").read_text(encoding="utf-8"))
    row["turns"][0]["next_by_reply"]["FARE"] = "missing-turn"
    dump(root / "journeys.jsonl", row)
    with pytest.raises(ValueError, match="route-edit/change-destination: unknown branch turn"):
        load_dataset(manifest)


def test_hub_stream_uses_pinned_split_and_embedded_audio(tmp_path, monkeypatch):
    rows = setup_rows(tmp_path)
    row = json.loads(rows.read_text(encoding="utf-8"))
    row["region"] = "local-north"
    row["audio"] = {"path": "original.wav", "bytes": (tmp_path / "one.wav").read_bytes()}

    def stream(repository, *, split, revision, streaming):
        assert (repository, split, revision, streaming) == ("example/speech", "test", "a" * 40, True)
        return SimpleNamespace(decode=lambda enabled: [] if enabled else [row])

    monkeypatch.setitem(sys.modules, "datasets", SimpleNamespace(load_dataset=stream))
    mapping = tmp_path / "region.json"
    dump(mapping, {"local-north": "north"})
    out = tmp_path / "hub-pack"
    args = command(rows, out)
    del args[1:3]
    assert main([*args, "--region-map", str(mapping)]) == 0
    data = load_dataset(out / "manifest.json")
    clip = next(iter(data.speech.values()))
    assert clip["conditions"]["region"] == "north" and clip["source_row"]["region"] == "local-north"
