import wave

from .compare import compare_reports
from .dataset import digest, load_dataset, resolve_ref
from .evidence import stable_bytes, write_json
from .report import build_report
from .runner import run_release
from .seed import SeedDriver, seed_dataset


def _dataset(root):
    wav_path = root / "audio" / "fixture.wav"
    wav_path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(wav_path), "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\x00\x00" * 8000)
    manifest = {"dataset_version": "gsm08-v1", "description": "Synthetic inputs for testing the harness",
                "speech_file": "speech.jsonl", "journeys_file": "journeys.jsonl", "fixtures_dir": "fixtures"}
    write_json(root / "manifest.json", manifest)
    speech = {"case_id": "sample-speech", "description": "Recorded transcript and latency fixture",
              "audio_ref": "audio/fixture.wav", "audio_sha256": digest(wav_path), "source": "synthetic silence",
              "primary_group": "quiet", "conditions": {"noise": "simulated", "region": None},
              "reference_text": "Đến Nhà Hát Lớn", "speech_segments_ms": [[0, 700]],
              "metrics": ["wer", "stt_latency_ms"]}
    noise = {**speech, "case_id": "sample-noise", "description": "Noise-only turn detection fixture",
             "primary_group": "noise_only", "reference_text": "", "speech_segments_ms": [], "metrics": ["turn_detection"]}
    (root / "speech.jsonl").write_bytes(b"".join(
        b" ".join(stable_bytes(record).splitlines()) + b"\n" for record in (speech, noise)
    ))
    write_json(root / "fixtures/booking-race.json", {
        "fixture_id": "booking-race", "description": "Synthetic call with a preapproved offer",
        "initial_state": {"clock_utc": "2026-11-26T09:00:00Z"}, "faults": [
            {"turn_id": "confirm", "stage": "BOOKING", "effect": "RESPONSE_DROPPED_AFTER_COMMIT",
             "description": "Drop one synthetic response after commit"}]})
    journey = {"case_id": "booking-race", "description": "Voice and button confirmation return one booking",
               "modes": ["transcript"], "fixture_ref": "fixtures/booking-race.json", "turns": [
                   {"id": "confirm", "description": "Confirm the selected ride by voice and button",
                    "action": {"kind": "VOICE_BUTTON_CONFIRM"}, "customer_reference": "Đồng ý đặt chuyến này",
                    "expected": {"booking_count": 1, "responses_share_booking_code": True}}],
               "expected_outcome": {"booking_count": 1, "booking_code": "PRESENT", "booking_matches_offer": True},
               "metrics": ["booking_task_success_rate", "transaction_error_rate"]}
    (root / "journeys.jsonl").write_bytes(b" ".join(stable_bytes(journey).splitlines()) + b"\n")
    return load_dataset(root / "manifest.json")


class FixtureDriver:
    treatment = "fixture"

    def __init__(self, builds, candidate):
        self.builds = builds
        self.candidate = candidate

    def __call__(self, request):
        if request["action"] == "preflight":
            return {"modes": {
                "audio": {"measurements": ["speech", "turn_detection"]},
                "transcript": {"actions": ["VOICE_BUTTON_CONFIRM"], "fixtures": True, "browser": True,
                               "faults": ["BOOKING:RESPONSE_DROPPED_AFTER_COMMIT"]},
            }}
        case_id = request["case"]["case_id"]
        turns = []
        spans = []
        if case_id == "sample-speech":
            status = "error" if self.candidate and request["index"] == 0 else "completed"
            spans.append(("audio.input", 0, {"ended_at_ms": 700}))
            if status == "completed":
                transcript_final = 925 if self.candidate else 1172
                turns = [{"turn_id": "speech", "transcript": "Đến Nhà Hát Lớn" if self.candidate else "Đến Nhà Hát",
                          "speech_end_ms": 700, "transcript_final_ms": transcript_final}]
                spans.append(("stt.final", transcript_final, {"transcript": turns[0]["transcript"]}))
            else:
                spans.append(("stt.provider_error", 860, {"code": "RATE_LIMITED"}))
            observation = {"turns": turns, "provider_observed": True}
        elif case_id == "sample-noise":
            status = "completed"
            turns = [{"turn_id": "speech", "turn_detected": False}]
            observation = {"turns": turns, "provider_observed": False}
            spans.append(("client.turn_detection", 1000, {"turn_detected": False}))
        else:
            status = "completed"
            booking_count = 1 if self.candidate else 2
            turns = [{"turn_id": "confirm", "observed": {"booking_count": booking_count,
                                                        "responses_share_booking_code": self.candidate}}]
            observation = {"turns": turns, "provider_observed": False, "transaction_verified": True, "booking_before_consent": False,
                           "outcome": {"booking_count": booking_count, "booking_code": "PRESENT", "booking_matches_offer": True}}
            spans.extend([("agent.consent", 0, {"consent": "accepted"}),
                          ("booking.confirm", 85, {"response_dropped_after_commit": True}),
                          ("db.verify", 140, {"booking_count": booking_count})])
        turn_id = turns[0]["turn_id"] if turns else "speech"
        return {"runtime": self.builds, "provider_profile": {}, "observation": observation,
                "execution_status": status, "failure_kind": "provider" if status == "error" else None,
                "reason": "Simulated provider failure before retry" if status == "error" else None,
                "spans": [{"span_id": f"span-{index}", "turn_id": turn_id, "stage": stage,
                           "status": "simulated", "at_ms": at, "data": data}
                          for index, (stage, at, data) in enumerate(spans, 1)]}


def run_demo(output, viewer_assets=None, *, profile="smoke"):
    seeded = profile == "seed"
    dataset = (seed_dataset if seeded else _dataset)(output / "dataset")
    pairs = [{"case_id": case_id, "mode": mode} for case_id, mode in dataset.case_modes()]
    policy = {"version": "demo-v1", "description": "Fixture verification policy", "required_cases": pairs,
              "required_metrics": ["wer", "booking_task_success_rate"], "thresholds": {},
              "allowed_provider_changes": ["stt_model"] if seeded else []}
    write_json(output / "policy.json", policy)
    reports = []
    for label, character, release_id in (("baseline", "a", "gsm08-v1"), ("candidate", "b", "gsm08-v2-rc1")):
        git_sha = character * 40
        component = {"git_sha": git_sha, "digest": character * 64}
        builds = {"backend": component, "frontend": component}
        candidate = label == "candidate"
        providers = {"stt_provider": "Google", "stt_model": "Chirp 3" if candidate else "Chirp 2",
                     "llm_provider": "Groq", "tts_provider": "Google", "map_provider": "VietMap"} if seeded else {}
        plan = {"environment": "fixture", "release": {"id": release_id, "git_sha": git_sha,
                "builds": builds, "provider_profile": providers}, "harness": {"git_sha": "0" * 40, "digest": "0" * 64},
                "limits": {"attempts": len(pairs) + (4 if seeded else 1)}, "partitions": {"main": [
                    {**pair, "reserve": {"attempts": 1}, "max_attempts": 2} for pair in pairs]}}
        root = output / label
        driver = SeedDriver(builds, candidate, providers) if seeded else FixtureDriver(builds, candidate)
        run_release(dataset, policy, plan, release_id, git_sha, profile, root, driver)
        report = build_report(root)
        write_json(root / "evaluation.json", report)
        reports.append(report)
    comparison = compare_reports(*reports, policy)
    comparison["description"] = f"GSM-08 synthetic {profile} comparison for the offline viewer"
    write_json(output / "comparison.json", comparison)
    if viewer_assets is not None:
        _export_viewer_assets(output, viewer_assets, comparison, profile)


def _export_viewer_assets(output, destination, comparison, profile):
    traces = {side: {} for side in ("baseline", "candidate")}
    for side, entries in traces.items():
        for reference in comparison[side]["traces"].values():
            path = reference["path"]
            trace = resolve_ref(output / side, path).read_bytes()
            target = resolve_ref(destination / side, path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(trace)
            entries[path] = trace.decode("utf-8")

    write_json(destination / "comparison.json", comparison)
    bundle = {"profile": profile, "comparison": comparison, "traces": traces}
    (destination / "data.js").write_bytes(b"// Generated with eval.release demo --viewer-assets.\n"
                                          b"globalThis.gsm08Demo = " + stable_bytes(bundle).rstrip() + b";\n")
