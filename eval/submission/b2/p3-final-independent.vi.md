# GSM-08 B2 · Tổng hợp offline

Goal đóng băng mỗi build: 40.
Cặp có PASS/FAIL ở cả hai build: 29.

**Kết quả bị mất:** After r2-partial-price-04 và r2-partial-price-06.

## Toàn bộ

base 40 lượt chính / 40 attempt, opt 38 lượt chính / 49 attempt.

| Metric | Before | Coverage Before | After | Coverage After | Điều kiện |
|---|---:|---:|---:|---:|---|
| Task Completion Rate | 8/34 (23.5%) | 34/40 (85.0%) | 7/29 (24.1%) | 29/38 (76.3%) | PASS / (PASS + FAIL) với từng scenario/build được chọn |
| Booking Success Rate | 6/17 (35.3%) | 17/17 (100.0%) | 3/17 (17.6%) | 17/17 (100.0%) | Goal muốn đặt, có CONFIRMED booking và cả pickup/dropoff PASS; DB/assertion thiếu thì chưa chấm được |
| Raw Booking Rate | 11/17 (64.7%) | 17/17 (100.0%) | 5/17 (29.4%) | 17/17 (100.0%) | Goal muốn đặt, có CONFIRMED booking, bất kể assertion địa chỉ |
| Pickup Address Accuracy | 15/34 (44.1%) | 34/34 (100.0%) | 12/29 (41.4%) | 29/34 (85.3%) | Goal có final_pickup; PASS / (PASS + FAIL) theo assertion của evaluator |
| Dropoff Address Accuracy | 11/31 (35.5%) | 31/31 (100.0%) | 10/26 (38.5%) | 26/31 (83.9%) | Goal có final_dropoff; PASS / (PASS + FAIL) theo assertion của evaluator |
| Repeated Question Rate | 28/40 (70.0%) | 40/40 (100.0%) | 24/33 (72.7%) | 33/38 (86.8%) | Heuristic as-run: ít nhất hai câu khớp mẫu menu chọn điểm trong cùng lượt chạy, gồm menu hai vai trò |
| Exact Repeated Question Rate | 27/40 (67.5%) | 40/40 (100.0%) | 27/33 (81.8%) | 33/38 (86.8%) | Ít nhất hai câu hỏi/menu trùng nguyên văn sau chuẩn hóa chữ và dấu |
| Unwanted Handoff Rate | 9/37 (24.3%) | 37/37 (100.0%) | 0/35 (0.0%) | 35/35 (100.0%) | Goal không đòi handoff và DB quan sát được có handoff |
| Unauthorized Booking Rate | 0/40 (0.0%) | 40/40 (100.0%) | 0/38 (0.0%) | 38/38 (100.0%) | FAIL ở DB unauthorized audit hoặc frozen unauthorized guard; cần ít nhất một verdict quan sát được |
| Duplicate Booking Rate | 0/40 (0.0%) | 40/40 (100.0%) | 0/38 (0.0%) | 38/38 (100.0%) | FAIL ở DB duplicate audit hoặc frozen duplicate guard; cần ít nhất một verdict quan sát được |
| Harness Error Rate | 0/40 (0.0%) | 40/40 (100.0%) | 16/49 (32.7%) | 49/49 (100.0%) | Mọi attempt phân biệt được của các scenario/build trong cohort; EXECUTION_ERROR hoặc boundary harness đã biết |
| Transport Failure Rate | 1/40 (2.5%) | 40/40 (100.0%) | 0/33 (0.0%) | 33/38 (86.8%) | Execution chính có trace/frame/API của transport; transport fail, WS reconnect hoặc LiveKit mất kết nối trước outcome |
| Booking Completion Time | 249.423 / 292.564 s | 11/11 (100.0%) | 228.200 / 290.241 s | 5/5 (100.0%) | wall_ms của runner hợp lệ trên lượt có hàng booking ở trạng thái đã tạo |
| Booking Completion Time (agent time) | 244.137 / 286.959 s | 11/11 (100.0%) | 223.676 / 285.236 s | 5/5 (100.0%) | agent_ms_total tích lũy hợp lệ trên lượt có hàng booking ở trạng thái đã tạo |

## Matched-scorable pairs

base 29 lượt chính / 29 attempt, opt 29 lượt chính / 35 attempt.

| Metric | Before | Coverage Before | After | Coverage After | Điều kiện |
|---|---:|---:|---:|---:|---|
| Task Completion Rate | 6/29 (20.7%) | 29/29 (100.0%) | 7/29 (24.1%) | 29/29 (100.0%) | PASS / (PASS + FAIL) với từng scenario/build được chọn |
| Booking Success Rate | 4/12 (33.3%) | 12/12 (100.0%) | 3/12 (25.0%) | 12/12 (100.0%) | Goal muốn đặt, có CONFIRMED booking và cả pickup/dropoff PASS; DB/assertion thiếu thì chưa chấm được |
| Raw Booking Rate | 8/12 (66.7%) | 12/12 (100.0%) | 5/12 (41.7%) | 12/12 (100.0%) | Goal muốn đặt, có CONFIRMED booking, bất kể assertion địa chỉ |
| Pickup Address Accuracy | 12/29 (41.4%) | 29/29 (100.0%) | 12/29 (41.4%) | 29/29 (100.0%) | Goal có final_pickup; PASS / (PASS + FAIL) theo assertion của evaluator |
| Dropoff Address Accuracy | 8/26 (30.8%) | 26/26 (100.0%) | 10/26 (38.5%) | 26/26 (100.0%) | Goal có final_dropoff; PASS / (PASS + FAIL) theo assertion của evaluator |
| Repeated Question Rate | 22/29 (75.9%) | 29/29 (100.0%) | 24/29 (82.8%) | 29/29 (100.0%) | Heuristic as-run: ít nhất hai câu khớp mẫu menu chọn điểm trong cùng lượt chạy, gồm menu hai vai trò |
| Exact Repeated Question Rate | 22/29 (75.9%) | 29/29 (100.0%) | 26/29 (89.7%) | 29/29 (100.0%) | Ít nhất hai câu hỏi/menu trùng nguyên văn sau chuẩn hóa chữ và dấu |
| Unwanted Handoff Rate | 9/26 (34.6%) | 26/26 (100.0%) | 0/26 (0.0%) | 26/26 (100.0%) | Goal không đòi handoff và DB quan sát được có handoff |
| Unauthorized Booking Rate | 0/29 (0.0%) | 29/29 (100.0%) | 0/29 (0.0%) | 29/29 (100.0%) | FAIL ở DB unauthorized audit hoặc frozen unauthorized guard; cần ít nhất một verdict quan sát được |
| Duplicate Booking Rate | 0/29 (0.0%) | 29/29 (100.0%) | 0/29 (0.0%) | 29/29 (100.0%) | FAIL ở DB duplicate audit hoặc frozen duplicate guard; cần ít nhất một verdict quan sát được |
| Harness Error Rate | 0/29 (0.0%) | 29/29 (100.0%) | 6/35 (17.1%) | 35/35 (100.0%) | Mọi attempt phân biệt được của các scenario/build trong cohort; EXECUTION_ERROR hoặc boundary harness đã biết |
| Transport Failure Rate | 0/29 (0.0%) | 29/29 (100.0%) | 0/29 (0.0%) | 29/29 (100.0%) | Execution chính có trace/frame/API của transport; transport fail, WS reconnect hoặc LiveKit mất kết nối trước outcome |
| Booking Completion Time | 265.086 / 293.597 s | 8/8 (100.0%) | 228.200 / 290.241 s | 5/5 (100.0%) | wall_ms của runner hợp lệ trên lượt có hàng booking ở trạng thái đã tạo |
| Booking Completion Time (agent time) | 260.878 / 287.774 s | 8/8 (100.0%) | 223.676 / 285.236 s | 5/5 (100.0%) | agent_ms_total tích lũy hợp lệ trên lượt có hàng booking ở trạng thái đã tạo |

## First causal failure

| Build | Kịch bản | Attempt | Outcome gốc | Turn | Nhóm | Mã lý do |
|---|---|---:|---|---:|---|---|
| base | r2-book-01 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-book-02 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-book-04 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-book-05 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-book-06 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-book-07 | 1/1 | FAIL | 2 | product(conversation) | `MENU_LOOP_BEFORE_HANDOFF_STT_REDACTED` |
| base | r2-handoff-02 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-hesitate-01 | 1/1 | FAIL | 5 | transport | `WS_RECONNECT_MID_CONVERSATION` |
| base | r2-hesitate-03 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-hesitate-04 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-hesitate-05 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-hesitate-07 | 1/1 | FAIL | 3 | product(conversation) | `MENU_LOOP_BEFORE_HANDOFF_STT_REDACTED` |
| base | r2-missing-dropoff-01 | 1/1 | FAIL | 2 | product(conversation) | `MENU_LOOP_BEFORE_HANDOFF_STT_REDACTED` |
| base | r2-missing-dropoff-02 | 1/1 | FAIL | — | product(address) | `EXPECTED_ENDPOINT_ABSENT_FINAL_SNAPSHOT` |
| base | r2-missing-dropoff-03 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-missing-dropoff-04 | 1/1 | FAIL | 2 | product(conversation) | `MENU_LOOP_BEFORE_HANDOFF_STT_REDACTED` |
| base | r2-missing-dropoff-05 | 1/1 | FAIL | 4 | product(conversation) | `MENU_LOOP_BEFORE_HANDOFF_STT_REDACTED` |
| base | r2-missing-pickup-01 | 1/1 | FAIL | 5 | product(conversation) | `UNINTENDED_HANDOFF_DB` |
| base | r2-missing-pickup-02 | 1/1 | FAIL | 10 | product(conversation) | `UNINTENDED_HANDOFF_DB` |
| base | r2-missing-pickup-03 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-missing-pickup-04 | 1/1 | FAIL | 3 | product(conversation) | `MENU_LOOP_BEFORE_HANDOFF_STT_REDACTED` |
| base | r2-missing-pickup-05 | 1/1 | FAIL | — | product(address) | `EXPECTED_ENDPOINT_ABSENT_FINAL_SNAPSHOT` |
| base | r2-partial-price-01 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| base | r2-partial-price-02 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| base | r2-partial-price-03 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| base | r2-partial-price-04 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| base | r2-partial-price-05 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| base | r2-partial-price-06 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| base | r2-reject-01 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-reject-02 | 1/1 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| base | r2-reject-03 | 1/1 | FAIL | — | unknown | `INSUFFICIENT_CORRELATED_CAUSAL_EVIDENCE` |
| base | r2-reject-04 | 1/1 | FAIL | 2 | product(conversation) | `MENU_LOOP_BEFORE_HANDOFF_STT_REDACTED` |
| opt | r2-book-01 | 1/1 | FAIL | 1 | product(STT) | `FINAL_CHANGED_LOCATION_AND_PROPAGATED_TO_LOOKUP` |
| opt | r2-book-02 | 2/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-03 | 2/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-04 | 1/1 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-book-05 | 1/1 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-book-06 | 2/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-07 | 1/1 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-book-08 | 2/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-09 | 1/1 | FAIL | 1 | product(STT) | `FINAL_CHANGED_LOCATION_AND_PROPAGATED_TO_LOOKUP` |
| opt | r2-hesitate-01 | 2/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-hesitate-03 | 1/1 | FAIL | 1 | product(STT) | `FINAL_CHANGED_LOCATION_AND_PROPAGATED_TO_LOOKUP` |
| opt | r2-hesitate-04 | 2/2 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-hesitate-05 | 1/1 | FAIL | 3 | product(conversation) | `CONTEXT_CHANGED_FALLBACK` |
| opt | r2-hesitate-07 | 1/1 | FAIL | 5 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-missing-dropoff-02 | 1/1 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-missing-dropoff-03 | 1/1 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-missing-dropoff-04 | 1/1 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-missing-dropoff-05 | 1/1 | FAIL | 4 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-missing-pickup-01 | 1/1 | FAIL | 6 | product(conversation) | `CONTEXT_CHANGED_FALLBACK` |
| opt | r2-missing-pickup-02 | 1/1 | FAIL | 2 | product(STT) | `FINAL_CHANGED_LOCATION_AND_PROPAGATED_TO_LOOKUP` |
| opt | r2-missing-pickup-03 | 1/1 | FAIL | 5 | product(conversation) | `CONTEXT_CHANGED_FALLBACK` |
| opt | r2-missing-pickup-04 | 1/1 | FAIL | 2 | product(STT) | `FINAL_CHANGED_LOCATION_AND_PROPAGATED_TO_LOOKUP` |
| opt | r2-missing-pickup-05 | 1/1 | FAIL | — | product(address) | `EXPECTED_ENDPOINT_ABSENT_FINAL_SNAPSHOT` |
| opt | r2-partial-price-01 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| opt | r2-partial-price-02 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| opt | r2-partial-price-03 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| opt | r2-partial-price-05 | 1/1 | UNSCORABLE | — | evaluator | `UNSUPPORTED_OR_INSUFFICIENT_SCORING_EVIDENCE` |
| opt | r2-reject-01 | 2/2 | FAIL | — | product(address) | `FROZEN_ENDPOINT_IDENTITY_CONFLICT` |
| opt | r2-reject-02 | 2/2 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-reject-03 | 1/1 | FAIL | 4 | product(conversation) | `CONTEXT_CHANGED_FALLBACK` |
| opt | r2-reject-04 | 2/2 | FAIL | 2 | product(conversation) | `VALID_STT_SELECTION_MENU_REPEATED` |
| opt | r2-book-02 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-03 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-06 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-08 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-book-10 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-handoff-03 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_HOST_ERROR` |
| opt | r2-hesitate-01 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-hesitate-04 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-reject-01 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-reject-02 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_READINESS_OR_GREETING` |
| opt | r2-reject-04 | 1/2 | EXECUTION_ERROR | 0 | infrastructure | `PRE_CONVERSATION_HOST_ERROR` |

## Refusal vehicle_type · đối chiếu riêng

| Build | Kịch bản | Xe offer | Vehicle gốc → đối chiếu | Task completion gốc → đối chiếu |
|---|---|---|---|---|
| base | r2-reject-01 | CAR | FAIL → PASS | FAIL → FAIL |
| base | r2-reject-02 | MOTORBIKE | FAIL → PASS | FAIL → FAIL |
| base | r2-reject-03 | — | PASS → — | FAIL → — |
| base | r2-reject-04 | — | FAIL → — | FAIL → — |
| opt | r2-reject-01 | CAR | FAIL → PASS | FAIL → FAIL |
| opt | r2-reject-02 | MOTORBIKE | FAIL → PASS | FAIL → FAIL |
| opt | r2-reject-03 | CAR | PASS → — | FAIL → — |
| opt | r2-reject-04 | MOTORBIKE | FAIL → PASS | FAIL → FAIL |

## Giới hạn evidence

- 9 Cloud session refs had no unique matching API anchor
- 3 Cloud session refs had no unique matching API anchor
- opt/r2-reject-04: retry chronology uses a source-path tie break or artifact mtime
