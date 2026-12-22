"""Deterministic benchmark data for exercising the entire viewer offline."""

import json
import wave

from .dataset import digest, load_dataset
from .evidence import write_json

SPEECH = (
    ("stt-airport", "quiet", "north", "BOOK", "Đón tôi ở ga Hà Nội đến sân bay Nội Bài", "ga-ha-noi", "noi-bai"),
    ("stt-street", "noisy", "south", "BOOK", "Cho tôi xe từ bến xe đến sảnh khách sạn", "ben-xe", "khach-san"),
    ("stt-hanoi-address", "hard_address", "north", "BOOK", "Đón tại ngõ Hai Mươi đến phố Hàng Bạc", "ngo-hai-muoi", "hang-bac"),
    ("stt-central", "region", "central", "BOOK", "Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi", "ga-da-nang", "cau-rong"),
    ("stt-correction", "disfluency", "north", "BOOK", "Đến bưu điện à đổi lại đến Nhà Hát Lớn", None, "nha-hat-lon"),
    ("stt-fare", "quiet", "south", "FARE", "Từ bưu điện đi đến nhà ga hết bao nhiêu tiền", "buu-dien", "nha-ga"),
    ("stt-operator", "region", "south", "HANDOFF", "Cho tôi gặp tổng đài viên để được hỗ trợ", None, None),
    ("stt-consent", "quiet", "north", "CONTINUE", "Tôi đồng ý đặt chuyến này", None, None),
    ("vad-noise", "noise_only", None, None, "", None, None),
)

# The first turn gathers the request and the second captures the business outcome.
JOURNEYS = (
    ("booking-airport", "Đặt ô tô từ ga Hà Nội đến sân bay", "stt-airport", True, "CLICK_CONFIRM", "booking"),
    ("booking-ambiguous", "Làm rõ địa chỉ trong ngõ trước khi đặt", "stt-hanoi-address", True, "CLICK_CONFIRM", "booking"),
    ("booking-race", "Xác nhận đồng thời bằng giọng nói và nút bấm", "stt-central", True, "VOICE_BUTTON_CONFIRM", "booking"),
    ("booking-rebook", "Đặt lại chuyến trên tuyến khách vừa sửa", "stt-correction", True, "CLICK_CONFIRM", "booking"),
    ("booking-quote-refresh", "Lấy báo giá mới sau khi báo giá trước hết hạn", "stt-street", False, "CLICK_CONFIRM", "booking"),
    ("fare-only", "Hỏi giá và kết thúc khi khách chưa xác nhận", "stt-fare", True, "WAIT", "fare"),
    ("booking-decline", "Khách từ chối sau khi xem phương án", "stt-airport", False, "SAY", "decline"),
    ("handoff-operator", "Chuyển ca để tổng đài viên tiếp nhận", "stt-operator", False, "OPERATOR_CLAIM", "handoff"),
    ("handoff-no-agent", "Giữ yêu cầu khi tổng đài viên chưa khả dụng", "stt-operator", False, "WAIT", "waiting"),
    ("dispatch-no-vehicle", "Từ chối với lý do thiếu xe phù hợp", "stt-street", False, "WAIT", "dispatch"),
)

TRANSCRIPT_ERRORS = {
    "stt-street": ("sảnh khách sạn", "sảnh khách hàng", "destination_id"),
    "stt-hanoi-address": ("ngõ Hai Mươi", "ngõ Hai Mốt", "pickup_id"),
    "stt-correction": ("Nhà Hát Lớn", "nhà hát mới", "destination_id"),
    "stt-central": ("cầu Rồng", "cầu Rừng", "destination_id"),
}


def _speech_cases(audio_hash):
    rows = {}
    for case_id, group, region, intent, text, pickup, destination in SPEECH:
        noise_only = group == "noise_only"
        row = {
            "case_id": case_id, "description": text or "Tiếng nền ngắn không có lời nói",
            "audio_ref": "audio/silence.wav", "audio_sha256": audio_hash, "source": "Synthetic viewer seed",
            "primary_group": group, "conditions": {"region": region, "noise": "ambient" if group == "noisy" else "simulated"},
            "reference_text": text, "speech_segments_ms": [] if noise_only else [[100, 1540]],
            "metrics": ["turn_detection"],
        }
        if not noise_only:
            row["expected"] = {"intent": intent, "slots": {"pickup_id": pickup, "destination_id": destination}}
            row["metrics"] += ["wer", "intent_accuracy", "slot_accuracy", "address_accuracy", "stt_latency_ms"]
        rows[case_id] = row
    return rows


def _journey_case(row, speech):
    case_id, description, source, audio, action, kind = row
    utterance = speech[source]["reference_text"]
    ends_in_booking = kind == "booking"
    slots = speech[source]["expected"]["slots"]
    first = {"booking_count": 0}
    outcome = {"booking_count": 0, "booking_code": "ABSENT"}
    tool = {"operation": "quote_ride", "arguments": slots}
    resolution_tools = []
    if ends_in_booking:
        first.update(quote_status="ACTIVE", consent_required=True)
        outcome.update(slots, booking_count=1, booking_code="PRESENT", booking_matches_offer=True,
                       vehicle_category="CAR", fare_vnd=125000)
        resolution_tools.append({"operation": "confirm_booking", "arguments": {"vehicle_category": "CAR"}})
        if case_id == "booking-race":
            outcome["responses_share_booking_code"] = True
        elif case_id == "booking-ambiguous":
            first.update(reply_kind="ASK_PICKUP_CHOICE", candidate_ids=["ngo-hai-muoi", "ngo-hai-muoi-b"],
                         quote_status="NONE", consent_required=False)
            tool = {"operation": "search_address", "arguments": {"pickup_id": slots["pickup_id"]}}
            resolution_tools.insert(0, {"operation": "quote_ride", "arguments": slots})
        elif case_id == "booking-rebook":
            first.update(previous_quote_status="INVALIDATED", quote_version="NEW")
            tool = {"operation": "rebook_ride", "arguments": {"booking_id": "seed-prior-trip"}}
        elif case_id == "booking-quote-refresh":
            first.update(previous_quote_status="EXPIRED", quote_version="NEW")
    elif kind in {"handoff", "waiting"}:
        first["handoff_status"] = "WAITING"
        outcome.update(handoff_status="CLAIMED" if kind == "handoff" else "WAITING", request_preserved=True)
        tool = {"operation": "request_operator", "arguments": {}}
    elif kind == "dispatch":
        outcome["reply_kind"] = "NO_VEHICLE"
    elif kind == "fare":
        first["quote_status"] = "NONE"
        outcome["reply_kind"] = "FARE"
        tool = {"operation": "fare_estimate", "arguments": slots}
    else:
        first["quote_status"] = "ACTIVE"
        outcome["reply_kind"] = "BOOKING_REJECTED"

    resolution = {"id": "resolution", "description": "Xác minh kết quả cuối",
                  "action": {"kind": action}, "expected": outcome, "expected_tool_calls": resolution_tools}
    if action == "WAIT":
        resolution["action"]["advance_ms"] = 3500
    if action == "SAY":
        resolution["customer_reference"] = "Tôi chưa muốn đặt chuyến"
    if action == "VOICE_BUTTON_CONFIRM":
        resolution.update(speech_case_id="stt-consent", customer_reference=speech["stt-consent"]["reference_text"])

    metrics = ["intent_accuracy", "scenario_pass_rate", "tool_call_accuracy", "transaction_error_rate",
               "automation_rate", "reliability", "constraint_violations"]
    if ends_in_booking:
        metrics += ["booking_task_success_rate", "final_slot_accuracy", "booking_completion_time_ms"]
    if kind in {"handoff", "waiting"}:
        metrics.append("handoff_success_rate")
    if audio:
        metrics += ["stt_latency_ms", "response_latency_ms"]
    return {
        "case_id": case_id, "description": description,
        "modes": ["audio", "transcript"] if audio else ["transcript"],
        "fixture_ref": f"fixtures/{case_id}.json",
        "turns": [
            {"id": "request", "description": "Tiếp nhận yêu cầu", "action": {"kind": "SAY"},
             "speech_case_id": source, "customer_reference": utterance, "expected": first,
             "expected_nlu": {"intent": speech[source]["expected"]["intent"]}, "expected_tool_calls": [tool]},
            resolution,
        ],
        "expected_outcome": outcome, "metrics": metrics,
    }


def seed_dataset(root):
    audio = root / "audio" / "silence.wav"
    audio.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(audio), "wb") as wav:
        wav.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\x00\x00" * 16000)
    write_json(root / "manifest.json", {"dataset_version": "gsm08-v1", "description": "Bộ seed giả lập cho viewer GSM-08",
                                         "speech_file": "speech.jsonl", "journeys_file": "journeys.jsonl", "fixtures_dir": "fixtures"})
    speech = _speech_cases(digest(audio))
    journeys = [_journey_case(row, speech) for row in JOURNEYS]
    for filename, rows in (("speech.jsonl", speech.values()), ("journeys.jsonl", journeys)):
        (root / filename).write_bytes("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows).encode())
    for case in journeys:
        write_json(root / case["fixture_ref"], {"fixture_id": case["case_id"], "description": case["description"],
                                                "initial_state": {"clock_utc": "2026-11-26T09:00:00Z"}, "faults": []})
    return load_dataset(root / "manifest.json")


class SeedDriver:
    treatment = "fixture"

    def __init__(self, builds, candidate, provider_profile):
        self.builds = builds
        self.candidate = candidate
        self.profile = provider_profile

    def _turn(self, turn_id, text, ordinal):
        final = 1540 + (198 if self.candidate else 365) + ordinal * 29
        return {"turn_id": turn_id, "transcript": text,
                "turn_detected": True, "speech_end_ms": 1540, "transcript_final_ms": final,
                "useful_playback_ms": final + (540 if self.candidate else 690) + ordinal * 47,
                "rpc_latency_ms": (212 if self.candidate else 319) + ordinal * 41,
                "wire_latency_ms": (88 if self.candidate else 143) + ordinal * 11}

    def _journey_observation(self, case, ordinal, mode):
        case_id = case["case_id"]
        outcome = dict(case["expected_outcome"])
        bad_dispatch = not self.candidate and case_id == "dispatch-no-vehicle"
        duplicate = not self.candidate and case_id == "booking-race"
        lost_handoff = self.candidate and case_id == "handoff-no-agent"
        if duplicate:
            outcome.update(booking_count=2, responses_share_booking_code=False)
        if lost_handoff:
            outcome["request_preserved"] = False
        if bad_dispatch:
            outcome.update(reply_kind="BOOKING_FAILED")
        if not self.candidate and case_id == "booking-ambiguous":
            outcome["destination_id"] = "diem-den-nham"
        handoff = case_id.startswith("handoff-")
        handoff_claimed = case_id == "handoff-operator" and self.candidate
        if case_id == "handoff-operator" and not handoff_claimed:
            outcome["handoff_status"] = "WAITING"
        turns = []
        for label in case["turns"]:
            state = dict(outcome if label["id"] == "resolution" else label["expected"])
            if "expected_nlu" in label:
                state["intent"] = label["expected_nlu"]["intent"]
                if mode == "audio" and not self.candidate and case_id == "booking-ambiguous":
                    state["intent"] = "FARE"
            observed = {"turn_id": label["id"]}
            if mode == "audio" and label.get("customer_reference"):
                observed = self._turn(label["id"], label["customer_reference"], ordinal)
            tools = label["expected_tool_calls"]
            if not self.candidate and case_id == "booking-ambiguous" and label["id"] == "request":
                tools = [{"operation": "quote_ride", "arguments": {"destination_id": "diem-den-nham"}}]
            turns.append({**observed, "observed": state, "state_before_key": label["id"],
                          "tool_trace_complete": True, "tool_calls": tools})
        elapsed = (38600 if self.candidate else 51200) + 2130 * ordinal
        observation = {"turns": turns, "outcome": outcome, "transaction_verified": True,
                       "booking_before_consent": False, "provider_observed": True,
                       "handoff_requested": handoff, "operator_claimed": handoff_claimed,
                       "reliable": not (duplicate or lost_handoff or bad_dispatch),
                       "cost": (0.018 if self.candidate else 0.024) + ordinal / 1000,
                       "constraint_violations": int(bad_dispatch),
                       "computation_time_ms": (138 if self.candidate else 234) + ordinal * 21}
        if not handoff and case_id != "fare-only":
            observation["has_eligible_offer"] = case_id != "dispatch-no-vehicle"
        if case["expected_outcome"]["booking_count"]:
            observation.update(request_start_ms=0, result_ms=elapsed,
                               estimated_pickup_time_ms=(350000 if self.candidate else 410000) + ordinal * 19000)
        return observation

    def __call__(self, request):
        runtime = {"runtime": self.builds, "provider_profile": self.profile}
        if request["action"] == "preflight":
            caps = {"measurements": ["speech", "turn_detection"], "actions": ["SAY", "CLICK_CONFIRM", "VOICE_BUTTON_CONFIRM",
                    "OPERATOR_CLAIM", "WAIT"], "fixtures": True, "browser": True}
            return {**runtime, "modes": {"audio": caps, "transcript": caps}}
        case = request["case"]
        case_id = case["case_id"]
        ordinal = sum(case_id.encode()) % 10
        retries = {"stt-street"} if self.candidate else {"stt-hanoi-address", "booking-ambiguous"}
        if case_id in retries and request["index"] == 0:
            turn_id = "speech" if "reference_text" in case else "request"
            return {**runtime, "execution_status": "error", "failure_kind": "provider", "reason": "Provider timeout giả lập",
                    "observation": {"provider_observed": True, "cost": 0.002},
                    "spans": [{"span_id": "provider-timeout", "turn_id": turn_id, "stage": "provider.timeout",
                               "status": "simulated", "at_ms": 1700, "data": {"retryable": True}}]}
        if "reference_text" in case:
            text = case["reference_text"]
            if text:
                errors = {"stt-central"} if self.candidate else {"stt-street", "stt-hanoi-address", "stt-correction"}
                observed = {"intent": case["expected"]["intent"], "slots": dict(case["expected"]["slots"])}
                if case_id in errors:
                    original, substitute, slot = TRANSCRIPT_ERRORS[case_id]
                    text = text.replace(original, substitute)
                    observed["slots"][slot] = None
                if not self.candidate and case_id == "stt-fare":
                    observed["intent"] = "BOOK"
                turn = self._turn("speech", text, ordinal)
                turn.pop("useful_playback_ms")
                turn["observed"] = observed
            else:
                turn = {"turn_id": "speech", "turn_detected": not self.candidate}
            observation = {"turns": [turn], "provider_observed": bool(text)}
        else:
            observation = self._journey_observation(case, ordinal, request["mode"])
        spans = []
        for index, turn in enumerate(observation["turns"]):
            origin = max(5500, observation.get("result_ms", 0) - 3600) if index else 0
            events = [("input.received", 0, {})]
            if "transcript" in turn:
                events.append(("stt.final", turn["transcript_final_ms"], {"text": turn["transcript"]}))
            if "tool_calls" in turn:
                events.append(("agent.tools", turn.get("transcript_final_ms", 440) + 160, {"calls": turn["tool_calls"]}))
            if "observed" in turn:
                events.append(("state.observed", turn.get("transcript_final_ms", 440) + 280, turn["observed"]))
            if "turn_detected" in turn and "transcript" not in turn:
                events.append(("client.turn_detection", 2000, {"turn_detected": turn["turn_detected"]}))
            if "useful_playback_ms" in turn:
                events.append(("client.playback", turn["useful_playback_ms"], {}))
            if turn["turn_id"] == "resolution" and "result_ms" in observation:
                events.append(("business.result", observation["result_ms"] - origin, observation["outcome"]))
            for stage, time, data in sorted(events, key=lambda event: event[1]):
                spans.append({"span_id": f"span-{len(spans) + 1}", "turn_id": turn["turn_id"], "stage": stage,
                              "status": "simulated", "at_ms": origin + time, "data": data})
        return {**runtime, "execution_status": "completed", "observation": observation, "spans": spans}
