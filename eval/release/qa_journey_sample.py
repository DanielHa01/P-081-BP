"""Create a private example from a reviewed user's recording and speech timing labels."""

import argparse
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from .dataset import digest, load_dataset

UTTERANCE = "Cho tôi gặp tổng đài viên để được hỗ trợ."


def create(directory, wav, start_ms, end_ms):
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "audio").mkdir()
    (directory / "fixtures").mkdir()
    audio = directory / "audio" / "operator.wav"
    shutil.copyfile(wav, audio)

    def save(name, data):
        (directory / name).write_text(json.dumps(data, ensure_ascii=False, indent=None) + "\n", encoding="utf-8")

    save(
        "manifest.json",
        {
            "dataset_version": "gsm08-v1",
            "description": "Isolated QA operator claim smoke",
            "speech_file": "speech.jsonl",
            "journeys_file": "journeys.jsonl",
            "fixtures_dir": "fixtures",
        },
    )
    save(
        "fixtures/fresh.json",
        {
            "fixture_id": "fresh",
            "description": "Fresh call on the pinned QA fleet snapshot",
            "initial_state": {"clock_utc": datetime.now(UTC).isoformat(), "clock_mode": "live_wall_clock"},
            "faults": [],
        },
    )
    save(
        "speech.jsonl",
        {
            "case_id": "operator-speech",
            "description": "Private QA operator request recording",
            "audio_ref": "audio/operator.wav",
            "audio_sha256": digest(audio),
            "source": "consented-human-recording",
            "reference_text": UTTERANCE,
            "primary_group": "quiet",
            "conditions": {"region": None, "noise": "quiet"},
            "speech_segments_ms": [[start_ms, end_ms]],
            "metrics": ["wer"],
        },
    )
    save(
        "journeys.jsonl",
        {
            "case_id": "operator-claim",
            "description": "Request operator and verify claim",
            "modes": ["transcript", "audio"],
            "fixture_ref": "fixtures/fresh.json",
            "turns": [
                {
                    "id": "request",
                    "description": "Ask to speak with an operator",
                    "action": {"kind": "SAY"},
                    "speech_case_id": "operator-speech",
                    "customer_reference": UTTERANCE,
                    "expected_nlu": {"intent": "HANDOFF"},
                    "expected": {"reply_kind": "HANDOFF_WAITING", "booking_count": 0},
                },
                {
                    "id": "claim",
                    "description": "QA operator accepts the waiting call",
                    "action": {"kind": "OPERATOR_CLAIM"},
                    "expected": {"handoff_status": "CLAIMED", "booking_count": 0},
                },
            ],
            "expected_outcome": {"handoff_status": "CLAIMED", "booking_count": 0},
            "metrics": ["scenario_pass_rate", "handoff_success_rate", "transaction_error_rate", "intent_accuracy"],
        },
    )
    return load_dataset(directory / "manifest.json")


def create_booking(directory, recordings, annotations):
    """Convert the existing public four-turn replay to paired QA gold with independently checked map identities."""
    import re

    scenario_path = Path(__file__).resolve().parents[1] / "voice" / "replay-scenarios.json"
    scenarios = json.loads(scenario_path.read_text(encoding="utf-8"))
    scenario = next(case for case in scenarios["cases"] if case["id"] == "happy-path")
    references = {field: annotations[field] for field in ("pickup_id", "destination_id")}
    if not all(re.fullmatch(r"vietmap-[0-9a-f]{64}", value) for value in references.values()):
        raise ValueError("Provide independently verified VietMap place reference hashes for both public pins")
    if references["pickup_id"] == references["destination_id"]:
        raise ValueError("Booking sample needs two different public pins")
    directory.mkdir(parents=True, exist_ok=False)
    (directory / "audio").mkdir()
    (directory / "fixtures").mkdir()

    def save(name, rows):
        (directory / name).write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
        )

    save(
        "manifest.json",
        [
            {
                "dataset_version": "gsm08-v1",
                "description": scenario["title"],
                "speech_file": "speech.jsonl",
                "journeys_file": "journeys.jsonl",
                "fixtures_dir": "fixtures",
            }
        ],
    )
    save(
        "fixtures/fresh.json",
        [
            {
                "fixture_id": "fresh",
                "description": "New simulated fleet call on QA",
                "initial_state": {"clock_mode": "live_wall_clock", "clock_utc": datetime.now(UTC).isoformat()},
                "faults": [],
            }
        ],
    )
    speech, turns = [], []
    final = {
        **references,
        "reply_kind": "BOOKING_CONFIRMED",
        "booking_count": 1,
        "booking_code": "PRESENT",
        "booking_matches_offer": True,
        "vehicle_category": "CAR",
    }
    expected = {
        "route": {"booking_count": 0},
        "route-confirmation": {**references, "booking_count": 0, "quote_status": "ACTIVE"},
        "vehicle": {**references, "booking_count": 0, "offer_presented": True, "vehicle_category": "CAR"},
        "booking-consent": final,
    }
    for turn in scenario["turns"]:
        name = turn["id"]
        wav = directory / "audio" / turn["audio"]
        shutil.copyfile(recordings / turn["audio"], wav)
        speech_id = "speech-" + name
        speech.append(
            {
                "case_id": speech_id,
                "description": turn["expected"],
                "reference_text": turn["reference"],
                "source": "consented-human-recording",
                "primary_group": "quiet",
                "conditions": {"noise": "quiet", "region": None},
                "audio_ref": "audio/" + turn["audio"],
                "audio_sha256": digest(wav),
                "speech_segments_ms": annotations["segments_ms"][name],
                "metrics": ["wer"],
            }
        )
        turns.append(
            {
                "id": name,
                "description": turn["expected"],
                "customer_reference": turn["reference"],
                "action": {"kind": "SAY"},
                "speech_case_id": speech_id,
                "expected_nlu": {"intent": "BOOK" if name == "route" else "CONTINUE"},
                "expected": expected[name],
            }
        )
    save("speech.jsonl", speech)
    save(
        "journeys.jsonl",
        [
            {
                "case_id": "booking-happy",
                "description": scenario["title"],
                "modes": ["audio", "transcript"],
                "fixture_ref": "fixtures/fresh.json",
                "turns": turns,
                "expected_outcome": final,
                "metrics": [
                    "booking_task_success_rate",
                    "scenario_pass_rate",
                    "final_slot_accuracy",
                    "intent_accuracy",
                    "slot_accuracy",
                    "address_accuracy",
                    "automation_rate",
                    "reliability",
                    "stt_latency_ms",
                    "response_latency_ms",
                    "booking_completion_time_ms",
                    "transaction_error_rate",
                ],
            }
        ],
    )
    return load_dataset(directory / "manifest.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--wav", type=Path)
    parser.add_argument("--booking-wavs", type=Path)
    parser.add_argument("--annotations", type=Path)
    parser.add_argument("--start-ms", type=int)
    parser.add_argument("--end-ms", type=int)
    args = parser.parse_args()
    if args.booking_wavs and args.annotations:
        print(
            create_booking(
                args.output, args.booking_wavs, json.loads(args.annotations.read_text(encoding="utf-8-sig"))
            ).sha256
        )
    elif args.wav and args.start_ms is not None and args.end_ms is not None:
        print(create(args.output, args.wav, args.start_ms, args.end_ms).sha256)
    else:
        parser.error("Provide --booking-wavs and --annotations, or --wav with --start-ms and --end-ms")
