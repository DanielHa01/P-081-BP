"""Format voice replay observations and measured metrics for the JSON report."""

METRICS = {
    "booking_task_success_rate": ("Booking Task Success Rate", "MVP", "Số ca đặt xe đạt và có đúng một booking trong DB chia số ca hợp lệ có checkpoint đặt xe."),
    "wer": ("WER", "POC", "Tổng lỗi từ chia tổng số từ trong lời thoại chuẩn."),
    "intent_accuracy": ("Intent Accuracy", "POC", "Số câu hiểu đúng ý định chia số câu đã gắn nhãn."),
    "slot_accuracy": ("Slot Accuracy", "POC", "Số trường trích xuất đúng chia số trường cần chấm."),
    "address_accuracy": ("Address Accuracy", "POC", "Số địa chỉ xác định đúng chia tổng số địa chỉ kiểm thử."),
    "turn_detection": ("Turn Detection", "POC", "Lượt bị bỏ sót, cắt mất nội dung hoặc nhận nhầm tiếng ồn."),
    "stt_latency_ms": ("STT Latency", "POC", "Từ lúc khách hết lời đến khi có transcript cuối."),
    "final_slot_accuracy": ("Final Slot Accuracy", "MVP", "Số trường cuối cùng đúng sau xác nhận chia số trường đã chấm."),
    "tool_call_accuracy": ("Tool Call Accuracy", "MVP", "Số thao tác đúng công cụ và tham số chia số thao tác đã chấm."),
    "response_latency_ms": ("Response Latency", "MVP", "Từ lúc khách hết lời đến khi nghe phản hồi hữu ích."),
    "booking_completion_time_ms": ("Booking Completion Time", "MVP", "Từ lúc bắt đầu yêu cầu đến khi nhận được kết quả nghiệp vụ."),
    "transaction_error_rate": ("Transaction Error Rate", "MVP", "Số giao dịch sai hoặc trùng chia số giao dịch kiểm thử."),
    "scenario_pass_rate": ("Tỷ lệ ca đạt", None, "Số ca đạt trên số ca đã chấm, gồm cả ca kỳ vọng không tạo booking."),
    "provider_failure_rate": ("Tỷ lệ lỗi provider", None, "Lần thử lỗi provider chia tổng số lần thử trong suite."),
    "stt_call_latency_ms": ("Thời gian gọi STT", None, "Thời lượng lời gọi Google STT thành công, tính từ trace RPC."),
    "submit_to_first_chunk_ms": ("Từ lượt đã chốt đến khung audio đầu", None, "Độ trễ trên WebSocket của backend, tính từ trace theo lượt."),
    "cer": ("CER", None, "Tổng lỗi ký tự chia tổng số ký tự trong lời thoại chuẩn."),
}


def summarize_metrics(values, cohorts):
    measured, unavailable = {}, {}
    for key, (name, prd_stage, definition) in METRICS.items():
        readings = values.get(key, {})
        label = {"name": name, "prd_stage": prd_stage, "definition": definition}
        valid = {cid: {"mode": cohorts[cid]["mode"], **{k: v for k, v in reading.items()
                  if k not in {"method", "status", "reason"}}}
                 for cid, reading in readings.items() if reading["status"] == "measured"}
        if valid:
            measured[key] = {**label, "method": readings[next(iter(valid))]["method"], "by_cohort": valid}
        reasons = sorted({reading["reason"] for reading in readings.values() if reading["reason"]})
        if not valid and (prd_stage or key == "cer" or reasons):
            unavailable[key] = {**label, "reasons": reasons or ["no_attempts"]}
    return measured, unavailable


def turn_summary(turn, reference, include_transcripts, first_chunk_ms):
    row = {key: turn[key] for key in ("id", "checkpoint", "status", "db_booking_count") if key in turn}
    transcript = (turn.get("transcript") if include_transcripts else None) or (
        {"customer_reference": reference} if reference is not None else {}
    )
    if transcript:
        row["transcript"] = transcript
    observed = turn.get("observed", {})
    observations = {key: observed[key] for key in (
        "readback_purpose", "vehicle_category", "call_status", "original_quote_status", "original_confirmation_status",
        "word_errors", "reference_words", "character_errors", "reference_characters",
    ) if key in observed}
    stt_calls = [{"sequence": event["sequence"], "elapsed_ms": event["elapsed_ms"]}
                 for event in turn.get("events", []) if event["stage"] == "google.stt.rpc"
                 and event.get("ok") is True and "elapsed_ms" in event]
    if stt_calls:
        observations["google_stt_rpc"] = stt_calls
    if first_chunk_ms is not None:
        observations["submit_to_first_chunk_ms"] = first_chunk_ms
    if observations:
        row["observed"] = observations
    return row
