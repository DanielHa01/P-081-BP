// Generated with eval.release demo --viewer-assets.
globalThis.gsm08Demo = {
  "comparison": {
    "artifact_type": "gsm08_release_comparison",
    "baseline": {
      "cases": [
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000001",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000001"
            }
          ],
          "case_id": "stt-airport",
          "description": "Đón tôi ở ga Hà Nội đến sân bay Nội Bài",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "noi-bai",
              "pickup_id": "ga-ha-noi"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000002",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000002"
            }
          ],
          "case_id": "stt-street",
          "description": "Cho tôi xe từ bến xe đến sảnh khách sạn",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "khach-san",
              "pickup_id": "ben-xe"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000003",
              "build_verified": true,
              "failure_kind": "provider",
              "status": "error",
              "trace_id": "a000003"
            },
            {
              "attempt_id": "a000004",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000004"
            }
          ],
          "case_id": "stt-hanoi-address",
          "description": "Đón tại ngõ Hai Mươi đến phố Hàng Bạc",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "hang-bac",
              "pickup_id": "ngo-hai-muoi"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000005",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000005"
            }
          ],
          "case_id": "stt-central",
          "description": "Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "cau-rong",
              "pickup_id": "ga-da-nang"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000006",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000006"
            }
          ],
          "case_id": "stt-correction",
          "description": "Đến bưu điện à đổi lại đến Nhà Hát Lớn",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "nha-hat-lon",
              "pickup_id": null
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000007",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000007"
            }
          ],
          "case_id": "stt-fare",
          "description": "Từ bưu điện đi đến nhà ga hết bao nhiêu tiền",
          "expected": {
            "intent": "FARE",
            "slots": {
              "destination_id": "nha-ga",
              "pickup_id": "buu-dien"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000008",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000008"
            }
          ],
          "case_id": "stt-operator",
          "description": "Cho tôi gặp tổng đài viên để được hỗ trợ",
          "expected": {
            "intent": "HANDOFF",
            "slots": {
              "destination_id": null,
              "pickup_id": null
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000009",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000009"
            }
          ],
          "case_id": "stt-consent",
          "description": "Tôi đồng ý đặt chuyến này",
          "expected": {
            "intent": "CONTINUE",
            "slots": {
              "destination_id": null,
              "pickup_id": null
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000010",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000010"
            }
          ],
          "case_id": "vad-noise",
          "description": "Tiếng nền ngắn không có lời nói",
          "expected": {},
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000011",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000011"
            }
          ],
          "case_id": "booking-airport",
          "description": "Đặt ô tô từ ga Hà Nội đến sân bay",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000012",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000012"
            }
          ],
          "case_id": "booking-airport",
          "description": "Đặt ô tô từ ga Hà Nội đến sân bay",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "diem-den-nham",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000013",
              "build_verified": true,
              "failure_kind": "provider",
              "status": "error",
              "trace_id": "a000013"
            },
            {
              "attempt_id": "a000014",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000014"
            }
          ],
          "case_id": "booking-ambiguous",
          "description": "Làm rõ địa chỉ trong ngõ trước khi đặt",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "hang-bac",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "fail",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "diem-den-nham",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000015",
              "build_verified": true,
              "failure_kind": "provider",
              "status": "error",
              "trace_id": "a000015"
            },
            {
              "attempt_id": "a000016",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000016"
            }
          ],
          "case_id": "booking-ambiguous",
          "description": "Làm rõ địa chỉ trong ngõ trước khi đặt",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "hang-bac",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "fail",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 2,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": false,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000017",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000017"
            }
          ],
          "case_id": "booking-race",
          "description": "Xác nhận đồng thời bằng giọng nói và nút bấm",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": true,
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "fail",
          "status": "scored",
          "violations": [
            "Unexpected or duplicate booking"
          ]
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 2,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": false,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000018",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000018"
            }
          ],
          "case_id": "booking-race",
          "description": "Xác nhận đồng thời bằng giọng nói và nút bấm",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": true,
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "fail",
          "status": "scored",
          "violations": [
            "Unexpected or duplicate booking"
          ]
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000019",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000019"
            }
          ],
          "case_id": "booking-rebook",
          "description": "Đặt lại chuyến trên tuyến khách vừa sửa",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000020",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000020"
            }
          ],
          "case_id": "booking-rebook",
          "description": "Đặt lại chuyến trên tuyến khách vừa sửa",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "khach-san",
            "fare_vnd": 125000,
            "pickup_id": "ben-xe",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000021",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000021"
            }
          ],
          "case_id": "booking-quote-refresh",
          "description": "Lấy báo giá mới sau khi báo giá trước hết hạn",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "khach-san",
            "fare_vnd": 125000,
            "pickup_id": "ben-xe",
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "attempts": [
            {
              "attempt_id": "a000022",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000022"
            }
          ],
          "case_id": "fare-only",
          "description": "Hỏi giá và kết thúc khi khách chưa xác nhận",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "attempts": [
            {
              "attempt_id": "a000023",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000023"
            }
          ],
          "case_id": "fare-only",
          "description": "Hỏi giá và kết thúc khi khách chưa xác nhận",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "BOOKING_REJECTED"
          },
          "attempts": [
            {
              "attempt_id": "a000024",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000024"
            }
          ],
          "case_id": "booking-decline",
          "description": "Khách từ chối sau khi xem phương án",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "BOOKING_REJECTED"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "WAITING",
            "request_preserved": true
          },
          "attempts": [
            {
              "attempt_id": "a000025",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000025"
            }
          ],
          "case_id": "handoff-operator",
          "description": "Chuyển ca để tổng đài viên tiếp nhận",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "CLAIMED",
            "request_preserved": true
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "fail",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "WAITING",
            "request_preserved": true
          },
          "attempts": [
            {
              "attempt_id": "a000026",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000026"
            }
          ],
          "case_id": "handoff-no-agent",
          "description": "Giữ yêu cầu khi tổng đài viên chưa khả dụng",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "WAITING",
            "request_preserved": true
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "BOOKING_FAILED"
          },
          "attempts": [
            {
              "attempt_id": "a000027",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000027"
            }
          ],
          "case_id": "dispatch-no-vehicle",
          "description": "Từ chối với lý do thiếu xe phù hợp",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "NO_VEHICLE"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "fail",
          "status": "scored",
          "violations": []
        }
      ],
      "diagnostics": {
        "cases": [
          {
            "attempt_id": "a000001",
            "case_id": "stt-airport",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 360,
                  "stt": 394
                },
                "observed_intent": "BOOK",
                "reference_words": 11,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000002",
            "case_id": "stt-street",
            "conditions": {
              "noise": "ambient",
              "region": "south"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": false
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 524,
                  "stt": 510
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "substitutions": 1,
                "turn_id": "speech",
                "wer": 0.1
              }
            ]
          },
          {
            "attempt_id": "a000004",
            "case_id": "stt-hanoi-address",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": false
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 565,
                  "stt": 539
                },
                "observed_intent": "BOOK",
                "reference_words": 9,
                "substitutions": 1,
                "turn_id": "speech",
                "wer": 0.1111111111111111
              }
            ]
          },
          {
            "attempt_id": "a000005",
            "case_id": "stt-central",
            "conditions": {
              "noise": "simulated",
              "region": "central"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 606,
                  "stt": 568
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000006",
            "case_id": "stt-correction",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": false
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 401,
                  "stt": 423
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "substitutions": 1,
                "turn_id": "speech",
                "wer": 0.1
              }
            ]
          },
          {
            "attempt_id": "a000007",
            "case_id": "stt-fare",
            "conditions": {
              "noise": "simulated",
              "region": "south"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": false,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "FARE",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 565,
                  "stt": 539
                },
                "observed_intent": "BOOK",
                "reference_words": 11,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000008",
            "case_id": "stt-operator",
            "conditions": {
              "noise": "simulated",
              "region": "south"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "HANDOFF",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 647,
                  "stt": 597
                },
                "observed_intent": "HANDOFF",
                "reference_words": 10,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000009",
            "case_id": "stt-consent",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "CONTINUE",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 483,
                  "stt": 481
                },
                "observed_intent": "CONTINUE",
                "reference_words": 6,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000010",
            "case_id": "vad-noise",
            "conditions": {
              "noise": "simulated",
              "region": null
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {},
                "detection": "noise_trigger",
                "latency_ms": {},
                "turn_id": "speech"
              }
            ]
          },
          {
            "attempt_id": "a000011",
            "case_id": "booking-airport",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 1739,
                  "rpc": 688,
                  "stt": 626
                },
                "observed_intent": "BOOK",
                "reference_words": 11,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000012",
            "case_id": "booking-airport",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000014",
            "case_id": "booking-ambiguous",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "candidate_ids": true,
                  "consent_required": true,
                  "intent": false,
                  "quote_status": true,
                  "reply_kind": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 1207,
                  "rpc": 401,
                  "stt": 423
                },
                "observed_intent": "FARE",
                "reference_words": 9,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": false,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000016",
            "case_id": "booking-ambiguous",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "candidate_ids": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true,
                  "reply_kind": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": false,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000017",
            "case_id": "booking-race",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 1131,
                  "rpc": 360,
                  "stt": 394
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": false,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "responses_share_booking_code": false,
                  "vehicle_category": true
                },
                "deletions": 0,
                "detection": "detected",
                "insertions": 0,
                "latency_ms": {
                  "response": 1131,
                  "rpc": 360,
                  "stt": 394
                },
                "reference_words": 6,
                "state_before": "resolution",
                "substitutions": 0,
                "turn_id": "resolution",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000018",
            "case_id": "booking-race",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": false,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "responses_share_booking_code": false,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000019",
            "case_id": "booking-rebook",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "previous_quote_status": true,
                  "quote_status": true,
                  "quote_version": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 1207,
                  "rpc": 401,
                  "stt": 423
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000020",
            "case_id": "booking-rebook",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "previous_quote_status": true,
                  "quote_status": true,
                  "quote_version": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000021",
            "case_id": "booking-quote-refresh",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "previous_quote_status": true,
                  "quote_status": true,
                  "quote_version": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000022",
            "case_id": "fare-only",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true,
                  "quote_status": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "FARE",
                "insertions": 0,
                "latency_ms": {
                  "response": 1739,
                  "rpc": 688,
                  "stt": 626
                },
                "observed_intent": "FARE",
                "reference_words": 11,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000023",
            "case_id": "fare-only",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "FARE",
                "latency_ms": {},
                "observed_intent": "FARE",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000024",
            "case_id": "booking-decline",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000025",
            "case_id": "handoff-operator",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "handoff_status": true,
                  "intent": true
                },
                "expected_intent": "HANDOFF",
                "latency_ms": {},
                "observed_intent": "HANDOFF",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "handoff_status": false,
                  "request_preserved": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000026",
            "case_id": "handoff-no-agent",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "handoff_status": true,
                  "intent": true
                },
                "expected_intent": "HANDOFF",
                "latency_ms": {},
                "observed_intent": "HANDOFF",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "handoff_status": true,
                  "request_preserved": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000027",
            "case_id": "dispatch-no-vehicle",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": false
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          }
        ],
        "intent_by_mode": [
          {
            "accuracy": 0.75,
            "correct": 3,
            "eligible": 4,
            "intent": "BOOK",
            "mode": "audio",
            "scored": 4,
            "turn_refs": [
              {
                "attempt_id": "a000011",
                "case_id": "booking-airport",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000014",
                "case_id": "booking-ambiguous",
                "correct": false,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000017",
                "case_id": "booking-race",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000019",
                "case_id": "booking-rebook",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 7,
            "eligible": 7,
            "intent": "BOOK",
            "mode": "transcript",
            "scored": 7,
            "turn_refs": [
              {
                "attempt_id": "a000012",
                "case_id": "booking-airport",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000016",
                "case_id": "booking-ambiguous",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000018",
                "case_id": "booking-race",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000020",
                "case_id": "booking-rebook",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000021",
                "case_id": "booking-quote-refresh",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000024",
                "case_id": "booking-decline",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000027",
                "case_id": "dispatch-no-vehicle",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 1,
            "eligible": 1,
            "intent": "FARE",
            "mode": "audio",
            "scored": 1,
            "turn_refs": [
              {
                "attempt_id": "a000022",
                "case_id": "fare-only",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 1,
            "eligible": 1,
            "intent": "FARE",
            "mode": "transcript",
            "scored": 1,
            "turn_refs": [
              {
                "attempt_id": "a000023",
                "case_id": "fare-only",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 2,
            "eligible": 2,
            "intent": "HANDOFF",
            "mode": "transcript",
            "scored": 2,
            "turn_refs": [
              {
                "attempt_id": "a000025",
                "case_id": "handoff-operator",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000026",
                "case_id": "handoff-no-agent",
                "correct": true,
                "turn_id": "request"
              }
            ]
          }
        ],
        "paired_intent": {
          "both_correct": 4,
          "both_wrong": 0,
          "correct_audio_only": 0,
          "correct_text_only": 1,
          "scored": 5,
          "turn_refs": [
            {
              "case_id": "booking-airport",
              "result": "both_correct",
              "turn_id": "request"
            },
            {
              "case_id": "booking-ambiguous",
              "result": "correct_text_only",
              "turn_id": "request"
            },
            {
              "case_id": "booking-race",
              "result": "both_correct",
              "turn_id": "request"
            },
            {
              "case_id": "booking-rebook",
              "result": "both_correct",
              "turn_id": "request"
            },
            {
              "case_id": "fare-only",
              "result": "both_correct",
              "turn_id": "request"
            }
          ]
        },
        "voice_quality": {
          "address_resolution": {
            "counts": {
              "first_pass": 0,
              "recovered": 0,
              "unresolved": 0,
              "wrong_accepted": 0
            },
            "eligible": 27,
            "reason": "Missing or inconsistent address_resolution evidence for labeled slot",
            "samples": [],
            "scored": 0
          },
          "component_cost": {
            "infrastructure": {
              "eligible": 17,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "llm": {
              "eligible": 17,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "stt": {
              "eligible": 17,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "tool": {
              "eligible": 17,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "tts": {
              "eligible": 17,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            }
          },
          "component_latency": {
            "agent.tools": {
              "eligible": 30,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "business.result": {
              "eligible": 9,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "client.playback": {
              "eligible": 6,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "client.turn_detection": {
              "eligible": 1,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "input.received": {
              "eligible": 39,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "llm": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            },
            "provider.timeout": {
              "eligible": 3,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "state.observed": {
              "eligible": 38,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "stt": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            },
            "stt.final": {
              "eligible": 14,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "tool": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            },
            "tts": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            }
          },
          "corpus_wer": {
            "noise": {
              "ambient": {
                "deletions": 0,
                "eligible": 1,
                "insertions": 0,
                "reason": null,
                "reference_words": 10,
                "samples": [
                  {
                    "attempt_id": "a000002",
                    "case_id": "stt-street",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 1,
                    "turn_id": "speech"
                  }
                ],
                "scored": 1,
                "substitutions": 1,
                "wer": 0.1
              },
              "simulated": {
                "deletions": 0,
                "eligible": 7,
                "insertions": 0,
                "reason": null,
                "reference_words": 67,
                "samples": [
                  {
                    "attempt_id": "a000001",
                    "case_id": "stt-airport",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000004",
                    "case_id": "stt-hanoi-address",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 9,
                    "substitutions": 1,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000005",
                    "case_id": "stt-central",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000006",
                    "case_id": "stt-correction",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 1,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000007",
                    "case_id": "stt-fare",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000008",
                    "case_id": "stt-operator",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000009",
                    "case_id": "stt-consent",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 6,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 7,
                "substitutions": 2,
                "wer": 0.029850746268656716
              }
            },
            "region": {
              "central": {
                "deletions": 0,
                "eligible": 1,
                "insertions": 0,
                "reason": null,
                "reference_words": 10,
                "samples": [
                  {
                    "attempt_id": "a000005",
                    "case_id": "stt-central",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 1,
                "substitutions": 0,
                "wer": 0.0
              },
              "north": {
                "deletions": 0,
                "eligible": 4,
                "insertions": 0,
                "reason": null,
                "reference_words": 36,
                "samples": [
                  {
                    "attempt_id": "a000001",
                    "case_id": "stt-airport",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000004",
                    "case_id": "stt-hanoi-address",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 9,
                    "substitutions": 1,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000006",
                    "case_id": "stt-correction",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 1,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000009",
                    "case_id": "stt-consent",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 6,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 4,
                "substitutions": 2,
                "wer": 0.05555555555555555
              },
              "south": {
                "deletions": 0,
                "eligible": 3,
                "insertions": 0,
                "reason": null,
                "reference_words": 31,
                "samples": [
                  {
                    "attempt_id": "a000002",
                    "case_id": "stt-street",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 1,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000007",
                    "case_id": "stt-fare",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000008",
                    "case_id": "stt-operator",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 3,
                "substitutions": 1,
                "wer": 0.03225806451612903
              }
            }
          },
          "turn_detection": {
            "clipped": {
              "eligible": 8,
              "events": 0,
              "rate": null,
              "reason": "Missing turn_clipped flag",
              "samples": [],
              "scored": 0
            },
            "missed": {
              "eligible": 8,
              "events": 0,
              "rate": 0.0,
              "reason": null,
              "samples": [
                {
                  "attempt_id": "a000001",
                  "case_id": "stt-airport",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000002",
                  "case_id": "stt-street",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000004",
                  "case_id": "stt-hanoi-address",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000005",
                  "case_id": "stt-central",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000006",
                  "case_id": "stt-correction",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000007",
                  "case_id": "stt-fare",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000008",
                  "case_id": "stt-operator",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000009",
                  "case_id": "stt-consent",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                }
              ],
              "scored": 8
            },
            "noise_trigger": {
              "eligible": 1,
              "events": 1,
              "rate": 1.0,
              "reason": null,
              "samples": [
                {
                  "attempt_id": "a000010",
                  "case_id": "vad-noise",
                  "event": true,
                  "mode": "audio",
                  "turn_id": "speech"
                }
              ],
              "scored": 1
            }
          }
        },
        "wer_by_region": [
          {
            "case_ids": [
              "stt-airport",
              "stt-hanoi-address",
              "stt-correction",
              "stt-consent"
            ],
            "deletions": 0,
            "eligible": 4,
            "insertions": 0,
            "reference_words": 36,
            "region": "north",
            "scored": 4,
            "substitutions": 2,
            "wer": 0.05555555555555555
          },
          {
            "case_ids": [
              "stt-street",
              "stt-fare",
              "stt-operator"
            ],
            "deletions": 0,
            "eligible": 3,
            "insertions": 0,
            "reference_words": 31,
            "region": "south",
            "scored": 3,
            "substitutions": 1,
            "wer": 0.03225806451612903
          },
          {
            "case_ids": [
              "stt-central"
            ],
            "deletions": 0,
            "eligible": 1,
            "insertions": 0,
            "reference_words": 10,
            "region": "central",
            "scored": 1,
            "substitutions": 0,
            "wer": 0.0
          },
          {
            "case_ids": [
              "vad-noise"
            ],
            "deletions": 0,
            "eligible": 1,
            "insertions": 0,
            "reference_words": 0,
            "region": "unknown",
            "scored": 0,
            "substitutions": 0,
            "wer": null
          }
        ]
      },
      "release": {
        "builds": {
          "backend": {
            "digest": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "git_sha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
          },
          "frontend": {
            "digest": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            "git_sha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
          }
        },
        "git_sha": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
        "id": "gsm08-v1",
        "provider_profile": {
          "llm_provider": "Groq",
          "map_provider": "VietMap",
          "stt_model": "Chirp 2",
          "stt_provider": "Google",
          "tts_provider": "Google"
        }
      },
      "sample": {
        "attempts": 27,
        "executed": 24,
        "not_run": 0,
        "planned": 24,
        "scored": 24,
        "unscorable": 0
      },
      "traces": {
        "a000001": {
          "path": "traces/a000001.json",
          "sha256": "7ed67b337263c59b0a4b4240c577f85c41d794b33182f97cfb92ee7cf69120d5"
        },
        "a000002": {
          "path": "traces/a000002.json",
          "sha256": "f5ee37988cc72147391aa846120dde172b7708c8ab90c3ba7f44890e9f7f53e5"
        },
        "a000003": {
          "path": "traces/a000003.json",
          "sha256": "378600039b810df62050c69a387876ad300170db55110c689e79579641fa4811"
        },
        "a000004": {
          "path": "traces/a000004.json",
          "sha256": "ccd35527cbf08a90048feb889d66f51413fb432bf1d7ad0d379c0c7952c21fc5"
        },
        "a000005": {
          "path": "traces/a000005.json",
          "sha256": "04f4eb1da6ca56614addc2009e4fe065a6deddbe9869f1e0bb2236ac50d280ed"
        },
        "a000006": {
          "path": "traces/a000006.json",
          "sha256": "26d4c691b50c9d48a2f060f6f30c9ce799ffd7eb7359469429d51eb1bb06163e"
        },
        "a000007": {
          "path": "traces/a000007.json",
          "sha256": "4b8a210c0f99604709f08b49c60279c7a4b8a4ab7f22540981eff64afae87508"
        },
        "a000008": {
          "path": "traces/a000008.json",
          "sha256": "a0e4021ee8b2b7324fcf12d5f9b95ccce8ac1d77708618e2e3821b99a09d02ca"
        },
        "a000009": {
          "path": "traces/a000009.json",
          "sha256": "17a239a71ada8a99d255c143f1168b302a4b0711247b942ecb9366edc59e699c"
        },
        "a000010": {
          "path": "traces/a000010.json",
          "sha256": "721763a58398456f5b4bbf8341c26c3acb5ee5fe22e133577156766d0b235b98"
        },
        "a000011": {
          "path": "traces/a000011.json",
          "sha256": "060539701377434605f6aa1046d5ee579a0d6d2de024a353e5318b8baf77ef76"
        },
        "a000012": {
          "path": "traces/a000012.json",
          "sha256": "fafdf7cd257b57a337f9eb2f750d6c35ece925976e382f12834bfb2ae1ebfe3a"
        },
        "a000013": {
          "path": "traces/a000013.json",
          "sha256": "f95d29cbe60e4aa563c72da2cbb0c2b75debb6a5d256aba6f043bfe54e475fe4"
        },
        "a000014": {
          "path": "traces/a000014.json",
          "sha256": "a85a125b9913c48631b2cabecba8e6cc51b6c54c89de43786d2f16f80ec5c726"
        },
        "a000015": {
          "path": "traces/a000015.json",
          "sha256": "0d0903c80a609e9aaad092674d35666502a43e891c8a4e7944dd9fbf6d2f79a9"
        },
        "a000016": {
          "path": "traces/a000016.json",
          "sha256": "92f6aed7a8cdbc6e6d7b2192adf673b9f9ddb338b8f99cb8543a7f9e55ca8349"
        },
        "a000017": {
          "path": "traces/a000017.json",
          "sha256": "5f9b4b0d0f5f952531a5b59ea65fdc147bc34ebee9ff6489eef114b1a754738c"
        },
        "a000018": {
          "path": "traces/a000018.json",
          "sha256": "6c2263fe52aeb62d1ec8ffa2f8ce37319834b121bbd564b5b67e35bc4cb0a637"
        },
        "a000019": {
          "path": "traces/a000019.json",
          "sha256": "3f9e1b8c5a156ddce40eb941102e64b44c8c64b14fe5e52def0eccca766fd971"
        },
        "a000020": {
          "path": "traces/a000020.json",
          "sha256": "83ea90255fb37e34c0ec646a21336699e833009451fae0cf1115219e362a1f47"
        },
        "a000021": {
          "path": "traces/a000021.json",
          "sha256": "c066c54da7c0dfebee818ed62698ea8e653069a93a5fb6f00f0773e062d99ef3"
        },
        "a000022": {
          "path": "traces/a000022.json",
          "sha256": "b290d20111c54c3f9555047746fdd3b8e03a625a3d8a42df5f53e89e4b5b03a1"
        },
        "a000023": {
          "path": "traces/a000023.json",
          "sha256": "d51459574bf45f08b9e8590515d659eca654fe31b2dc81f72199d6da81bd0a39"
        },
        "a000024": {
          "path": "traces/a000024.json",
          "sha256": "7a0d345f91f6c553a30f24f7766b087106f4486b48e9b542943d555159306306"
        },
        "a000025": {
          "path": "traces/a000025.json",
          "sha256": "95ab2d5cc7b40bf541983637d0b590c388466218e3d1649919f610ffa1eaeee3"
        },
        "a000026": {
          "path": "traces/a000026.json",
          "sha256": "8ba60677f7a807f7d2e14f99eb164ec67bf063b98b09332bddce76b2f8cc536b"
        },
        "a000027": {
          "path": "traces/a000027.json",
          "sha256": "0c26f010dd70ed0aa8d9005ce797526a625861125da1376f366159570d114569"
        }
      }
    },
    "candidate": {
      "cases": [
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000001",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000001"
            }
          ],
          "case_id": "stt-airport",
          "description": "Đón tôi ở ga Hà Nội đến sân bay Nội Bài",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "noi-bai",
              "pickup_id": "ga-ha-noi"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000002",
              "build_verified": true,
              "failure_kind": "provider",
              "status": "error",
              "trace_id": "a000002"
            },
            {
              "attempt_id": "a000003",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000003"
            }
          ],
          "case_id": "stt-street",
          "description": "Cho tôi xe từ bến xe đến sảnh khách sạn",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "khach-san",
              "pickup_id": "ben-xe"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000004",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000004"
            }
          ],
          "case_id": "stt-hanoi-address",
          "description": "Đón tại ngõ Hai Mươi đến phố Hàng Bạc",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "hang-bac",
              "pickup_id": "ngo-hai-muoi"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000005",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000005"
            }
          ],
          "case_id": "stt-central",
          "description": "Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "cau-rong",
              "pickup_id": "ga-da-nang"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000006",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000006"
            }
          ],
          "case_id": "stt-correction",
          "description": "Đến bưu điện à đổi lại đến Nhà Hát Lớn",
          "expected": {
            "intent": "BOOK",
            "slots": {
              "destination_id": "nha-hat-lon",
              "pickup_id": null
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000007",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000007"
            }
          ],
          "case_id": "stt-fare",
          "description": "Từ bưu điện đi đến nhà ga hết bao nhiêu tiền",
          "expected": {
            "intent": "FARE",
            "slots": {
              "destination_id": "nha-ga",
              "pickup_id": "buu-dien"
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000008",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000008"
            }
          ],
          "case_id": "stt-operator",
          "description": "Cho tôi gặp tổng đài viên để được hỗ trợ",
          "expected": {
            "intent": "HANDOFF",
            "slots": {
              "destination_id": null,
              "pickup_id": null
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000009",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000009"
            }
          ],
          "case_id": "stt-consent",
          "description": "Tôi đồng ý đặt chuyến này",
          "expected": {
            "intent": "CONTINUE",
            "slots": {
              "destination_id": null,
              "pickup_id": null
            }
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {},
          "attempts": [
            {
              "attempt_id": "a000010",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000010"
            }
          ],
          "case_id": "vad-noise",
          "description": "Tiếng nền ngắn không có lời nói",
          "expected": {},
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000011",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000011"
            }
          ],
          "case_id": "booking-airport",
          "description": "Đặt ô tô từ ga Hà Nội đến sân bay",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000012",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000012"
            }
          ],
          "case_id": "booking-airport",
          "description": "Đặt ô tô từ ga Hà Nội đến sân bay",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "noi-bai",
            "fare_vnd": 125000,
            "pickup_id": "ga-ha-noi",
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "hang-bac",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000013",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000013"
            }
          ],
          "case_id": "booking-ambiguous",
          "description": "Làm rõ địa chỉ trong ngõ trước khi đặt",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "hang-bac",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "hang-bac",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000014",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000014"
            }
          ],
          "case_id": "booking-ambiguous",
          "description": "Làm rõ địa chỉ trong ngõ trước khi đặt",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "hang-bac",
            "fare_vnd": 125000,
            "pickup_id": "ngo-hai-muoi",
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": true,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000015",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000015"
            }
          ],
          "case_id": "booking-race",
          "description": "Xác nhận đồng thời bằng giọng nói và nút bấm",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": true,
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": true,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000016",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000016"
            }
          ],
          "case_id": "booking-race",
          "description": "Xác nhận đồng thời bằng giọng nói và nút bấm",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "cau-rong",
            "fare_vnd": 125000,
            "pickup_id": "ga-da-nang",
            "responses_share_booking_code": true,
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000017",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000017"
            }
          ],
          "case_id": "booking-rebook",
          "description": "Đặt lại chuyến trên tuyến khách vừa sửa",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000018",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000018"
            }
          ],
          "case_id": "booking-rebook",
          "description": "Đặt lại chuyến trên tuyến khách vừa sửa",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "nha-hat-lon",
            "fare_vnd": 125000,
            "pickup_id": null,
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "khach-san",
            "fare_vnd": 125000,
            "pickup_id": "ben-xe",
            "vehicle_category": "CAR"
          },
          "attempts": [
            {
              "attempt_id": "a000019",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000019"
            }
          ],
          "case_id": "booking-quote-refresh",
          "description": "Lấy báo giá mới sau khi báo giá trước hết hạn",
          "expected": {
            "booking_code": "PRESENT",
            "booking_count": 1,
            "booking_matches_offer": true,
            "destination_id": "khach-san",
            "fare_vnd": 125000,
            "pickup_id": "ben-xe",
            "vehicle_category": "CAR"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "attempts": [
            {
              "attempt_id": "a000020",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000020"
            }
          ],
          "case_id": "fare-only",
          "description": "Hỏi giá và kết thúc khi khách chưa xác nhận",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "mode": "audio",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "attempts": [
            {
              "attempt_id": "a000021",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000021"
            }
          ],
          "case_id": "fare-only",
          "description": "Hỏi giá và kết thúc khi khách chưa xác nhận",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "FARE"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "BOOKING_REJECTED"
          },
          "attempts": [
            {
              "attempt_id": "a000022",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000022"
            }
          ],
          "case_id": "booking-decline",
          "description": "Khách từ chối sau khi xem phương án",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "BOOKING_REJECTED"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "CLAIMED",
            "request_preserved": true
          },
          "attempts": [
            {
              "attempt_id": "a000023",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000023"
            }
          ],
          "case_id": "handoff-operator",
          "description": "Chuyển ca để tổng đài viên tiếp nhận",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "CLAIMED",
            "request_preserved": true
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "WAITING",
            "request_preserved": false
          },
          "attempts": [
            {
              "attempt_id": "a000024",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000024"
            }
          ],
          "case_id": "handoff-no-agent",
          "description": "Giữ yêu cầu khi tổng đài viên chưa khả dụng",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "handoff_status": "WAITING",
            "request_preserved": true
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "fail",
          "status": "scored",
          "violations": []
        },
        {
          "actual": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "NO_VEHICLE"
          },
          "attempts": [
            {
              "attempt_id": "a000025",
              "build_verified": true,
              "failure_kind": null,
              "status": "completed",
              "trace_id": "a000025"
            }
          ],
          "case_id": "dispatch-no-vehicle",
          "description": "Từ chối với lý do thiếu xe phù hợp",
          "expected": {
            "booking_code": "ABSENT",
            "booking_count": 0,
            "reply_kind": "NO_VEHICLE"
          },
          "mode": "transcript",
          "reason": null,
          "scenario_result": "pass",
          "status": "scored",
          "violations": []
        }
      ],
      "diagnostics": {
        "cases": [
          {
            "attempt_id": "a000001",
            "case_id": "stt-airport",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 253,
                  "stt": 227
                },
                "observed_intent": "BOOK",
                "reference_words": 11,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000003",
            "case_id": "stt-street",
            "conditions": {
              "noise": "ambient",
              "region": "south"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 417,
                  "stt": 343
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000004",
            "case_id": "stt-hanoi-address",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 458,
                  "stt": 372
                },
                "observed_intent": "BOOK",
                "reference_words": 9,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000005",
            "case_id": "stt-central",
            "conditions": {
              "noise": "simulated",
              "region": "central"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": false
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 499,
                  "stt": 401
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "substitutions": 1,
                "turn_id": "speech",
                "wer": 0.1
              }
            ]
          },
          {
            "attempt_id": "a000006",
            "case_id": "stt-correction",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 294,
                  "stt": 256
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000007",
            "case_id": "stt-fare",
            "conditions": {
              "noise": "simulated",
              "region": "south"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "FARE",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 458,
                  "stt": 372
                },
                "observed_intent": "FARE",
                "reference_words": 11,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000008",
            "case_id": "stt-operator",
            "conditions": {
              "noise": "simulated",
              "region": "south"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "HANDOFF",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 540,
                  "stt": 430
                },
                "observed_intent": "HANDOFF",
                "reference_words": 10,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000009",
            "case_id": "stt-consent",
            "conditions": {
              "noise": "simulated",
              "region": "north"
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "intent": true,
                  "slots": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "CONTINUE",
                "insertions": 0,
                "latency_ms": {
                  "rpc": 376,
                  "stt": 314
                },
                "observed_intent": "CONTINUE",
                "reference_words": 6,
                "substitutions": 0,
                "turn_id": "speech",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000010",
            "case_id": "vad-noise",
            "conditions": {
              "noise": "simulated",
              "region": null
            },
            "kind": "speech",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {},
                "detection": "quiet",
                "latency_ms": {},
                "turn_id": "speech"
              }
            ]
          },
          {
            "attempt_id": "a000011",
            "case_id": "booking-airport",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 1422,
                  "rpc": 581,
                  "stt": 459
                },
                "observed_intent": "BOOK",
                "reference_words": 11,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000012",
            "case_id": "booking-airport",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000013",
            "case_id": "booking-ambiguous",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "candidate_ids": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true,
                  "reply_kind": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 890,
                  "rpc": 294,
                  "stt": 256
                },
                "observed_intent": "BOOK",
                "reference_words": 9,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000014",
            "case_id": "booking-ambiguous",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "candidate_ids": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true,
                  "reply_kind": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000015",
            "case_id": "booking-race",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 814,
                  "rpc": 253,
                  "stt": 227
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "responses_share_booking_code": true,
                  "vehicle_category": true
                },
                "deletions": 0,
                "detection": "detected",
                "insertions": 0,
                "latency_ms": {
                  "response": 814,
                  "rpc": 253,
                  "stt": 227
                },
                "reference_words": 6,
                "state_before": "resolution",
                "substitutions": 0,
                "turn_id": "resolution",
                "wer": 0.0
              }
            ]
          },
          {
            "attempt_id": "a000016",
            "case_id": "booking-race",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "responses_share_booking_code": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000017",
            "case_id": "booking-rebook",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "previous_quote_status": true,
                  "quote_status": true,
                  "quote_version": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "BOOK",
                "insertions": 0,
                "latency_ms": {
                  "response": 890,
                  "rpc": 294,
                  "stt": 256
                },
                "observed_intent": "BOOK",
                "reference_words": 10,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000018",
            "case_id": "booking-rebook",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "previous_quote_status": true,
                  "quote_status": true,
                  "quote_version": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000019",
            "case_id": "booking-quote-refresh",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "consent_required": true,
                  "intent": true,
                  "previous_quote_status": true,
                  "quote_status": true,
                  "quote_version": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "booking_matches_offer": true,
                  "destination_id": true,
                  "fare_vnd": true,
                  "pickup_id": true,
                  "vehicle_category": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000020",
            "case_id": "fare-only",
            "conditions": {},
            "kind": "journey",
            "mode": "audio",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true,
                  "quote_status": true
                },
                "deletions": 0,
                "detection": "detected",
                "expected_intent": "FARE",
                "insertions": 0,
                "latency_ms": {
                  "response": 1422,
                  "rpc": 581,
                  "stt": 459
                },
                "observed_intent": "FARE",
                "reference_words": 11,
                "state_before": "request",
                "substitutions": 0,
                "turn_id": "request",
                "wer": 0.0
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000021",
            "case_id": "fare-only",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "FARE",
                "latency_ms": {},
                "observed_intent": "FARE",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000022",
            "case_id": "booking-decline",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true,
                  "quote_status": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000023",
            "case_id": "handoff-operator",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "handoff_status": true,
                  "intent": true
                },
                "expected_intent": "HANDOFF",
                "latency_ms": {},
                "observed_intent": "HANDOFF",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "handoff_status": true,
                  "request_preserved": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000024",
            "case_id": "handoff-no-agent",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "handoff_status": true,
                  "intent": true
                },
                "expected_intent": "HANDOFF",
                "latency_ms": {},
                "observed_intent": "HANDOFF",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "handoff_status": true,
                  "request_preserved": false
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          },
          {
            "attempt_id": "a000025",
            "case_id": "dispatch-no-vehicle",
            "conditions": {},
            "kind": "journey",
            "mode": "transcript",
            "review_status": null,
            "turns": [
              {
                "checks": {
                  "booking_count": true,
                  "intent": true
                },
                "expected_intent": "BOOK",
                "latency_ms": {},
                "observed_intent": "BOOK",
                "state_before": "request",
                "turn_id": "request"
              },
              {
                "checks": {
                  "booking_code": true,
                  "booking_count": true,
                  "reply_kind": true
                },
                "latency_ms": {},
                "state_before": "resolution",
                "turn_id": "resolution"
              }
            ]
          }
        ],
        "intent_by_mode": [
          {
            "accuracy": 1.0,
            "correct": 4,
            "eligible": 4,
            "intent": "BOOK",
            "mode": "audio",
            "scored": 4,
            "turn_refs": [
              {
                "attempt_id": "a000011",
                "case_id": "booking-airport",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000013",
                "case_id": "booking-ambiguous",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000015",
                "case_id": "booking-race",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000017",
                "case_id": "booking-rebook",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 7,
            "eligible": 7,
            "intent": "BOOK",
            "mode": "transcript",
            "scored": 7,
            "turn_refs": [
              {
                "attempt_id": "a000012",
                "case_id": "booking-airport",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000014",
                "case_id": "booking-ambiguous",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000016",
                "case_id": "booking-race",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000018",
                "case_id": "booking-rebook",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000019",
                "case_id": "booking-quote-refresh",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000022",
                "case_id": "booking-decline",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000025",
                "case_id": "dispatch-no-vehicle",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 1,
            "eligible": 1,
            "intent": "FARE",
            "mode": "audio",
            "scored": 1,
            "turn_refs": [
              {
                "attempt_id": "a000020",
                "case_id": "fare-only",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 1,
            "eligible": 1,
            "intent": "FARE",
            "mode": "transcript",
            "scored": 1,
            "turn_refs": [
              {
                "attempt_id": "a000021",
                "case_id": "fare-only",
                "correct": true,
                "turn_id": "request"
              }
            ]
          },
          {
            "accuracy": 1.0,
            "correct": 2,
            "eligible": 2,
            "intent": "HANDOFF",
            "mode": "transcript",
            "scored": 2,
            "turn_refs": [
              {
                "attempt_id": "a000023",
                "case_id": "handoff-operator",
                "correct": true,
                "turn_id": "request"
              },
              {
                "attempt_id": "a000024",
                "case_id": "handoff-no-agent",
                "correct": true,
                "turn_id": "request"
              }
            ]
          }
        ],
        "paired_intent": {
          "both_correct": 5,
          "both_wrong": 0,
          "correct_audio_only": 0,
          "correct_text_only": 0,
          "scored": 5,
          "turn_refs": [
            {
              "case_id": "booking-airport",
              "result": "both_correct",
              "turn_id": "request"
            },
            {
              "case_id": "booking-ambiguous",
              "result": "both_correct",
              "turn_id": "request"
            },
            {
              "case_id": "booking-race",
              "result": "both_correct",
              "turn_id": "request"
            },
            {
              "case_id": "booking-rebook",
              "result": "both_correct",
              "turn_id": "request"
            },
            {
              "case_id": "fare-only",
              "result": "both_correct",
              "turn_id": "request"
            }
          ]
        },
        "voice_quality": {
          "address_resolution": {
            "counts": {
              "first_pass": 0,
              "recovered": 0,
              "unresolved": 0,
              "wrong_accepted": 0
            },
            "eligible": 27,
            "reason": "Missing or inconsistent address_resolution evidence for labeled slot",
            "samples": [],
            "scored": 0
          },
          "component_cost": {
            "infrastructure": {
              "eligible": 15,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "llm": {
              "eligible": 15,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "stt": {
              "eligible": 15,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "tool": {
              "eligible": 15,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            },
            "tts": {
              "eligible": 15,
              "reason": "Missing USD component amount, basis or price revision for a journey attempt",
              "samples": [],
              "scored": 0,
              "total_usd": null
            }
          },
          "component_latency": {
            "agent.tools": {
              "eligible": 30,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "business.result": {
              "eligible": 9,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "client.playback": {
              "eligible": 6,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "client.turn_detection": {
              "eligible": 1,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "input.received": {
              "eligible": 39,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "llm": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            },
            "provider.timeout": {
              "eligible": 1,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "state.observed": {
              "eligible": 38,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "stt": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            },
            "stt.final": {
              "eligible": 14,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "Span lacks ordered start_ms/end_ms on a named clock",
              "samples": [],
              "scored": 0
            },
            "tool": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            },
            "tts": {
              "eligible": 0,
              "p50_ms": null,
              "p95_ms": null,
              "reason": "No eligible observations",
              "samples": [],
              "scored": 0
            }
          },
          "corpus_wer": {
            "noise": {
              "ambient": {
                "deletions": 0,
                "eligible": 1,
                "insertions": 0,
                "reason": null,
                "reference_words": 10,
                "samples": [
                  {
                    "attempt_id": "a000003",
                    "case_id": "stt-street",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 1,
                "substitutions": 0,
                "wer": 0.0
              },
              "simulated": {
                "deletions": 0,
                "eligible": 7,
                "insertions": 0,
                "reason": null,
                "reference_words": 67,
                "samples": [
                  {
                    "attempt_id": "a000001",
                    "case_id": "stt-airport",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000004",
                    "case_id": "stt-hanoi-address",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 9,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000005",
                    "case_id": "stt-central",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 1,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000006",
                    "case_id": "stt-correction",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000007",
                    "case_id": "stt-fare",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000008",
                    "case_id": "stt-operator",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000009",
                    "case_id": "stt-consent",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 6,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 7,
                "substitutions": 1,
                "wer": 0.014925373134328358
              }
            },
            "region": {
              "central": {
                "deletions": 0,
                "eligible": 1,
                "insertions": 0,
                "reason": null,
                "reference_words": 10,
                "samples": [
                  {
                    "attempt_id": "a000005",
                    "case_id": "stt-central",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 1,
                    "turn_id": "speech"
                  }
                ],
                "scored": 1,
                "substitutions": 1,
                "wer": 0.1
              },
              "north": {
                "deletions": 0,
                "eligible": 4,
                "insertions": 0,
                "reason": null,
                "reference_words": 36,
                "samples": [
                  {
                    "attempt_id": "a000001",
                    "case_id": "stt-airport",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000004",
                    "case_id": "stt-hanoi-address",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 9,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000006",
                    "case_id": "stt-correction",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000009",
                    "case_id": "stt-consent",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 6,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 4,
                "substitutions": 0,
                "wer": 0.0
              },
              "south": {
                "deletions": 0,
                "eligible": 3,
                "insertions": 0,
                "reason": null,
                "reference_words": 31,
                "samples": [
                  {
                    "attempt_id": "a000003",
                    "case_id": "stt-street",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000007",
                    "case_id": "stt-fare",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 11,
                    "substitutions": 0,
                    "turn_id": "speech"
                  },
                  {
                    "attempt_id": "a000008",
                    "case_id": "stt-operator",
                    "deletions": 0,
                    "insertions": 0,
                    "mode": "audio",
                    "reference_words": 10,
                    "substitutions": 0,
                    "turn_id": "speech"
                  }
                ],
                "scored": 3,
                "substitutions": 0,
                "wer": 0.0
              }
            }
          },
          "turn_detection": {
            "clipped": {
              "eligible": 8,
              "events": 0,
              "rate": null,
              "reason": "Missing turn_clipped flag",
              "samples": [],
              "scored": 0
            },
            "missed": {
              "eligible": 8,
              "events": 0,
              "rate": 0.0,
              "reason": null,
              "samples": [
                {
                  "attempt_id": "a000001",
                  "case_id": "stt-airport",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000003",
                  "case_id": "stt-street",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000004",
                  "case_id": "stt-hanoi-address",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000005",
                  "case_id": "stt-central",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000006",
                  "case_id": "stt-correction",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000007",
                  "case_id": "stt-fare",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000008",
                  "case_id": "stt-operator",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                },
                {
                  "attempt_id": "a000009",
                  "case_id": "stt-consent",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                }
              ],
              "scored": 8
            },
            "noise_trigger": {
              "eligible": 1,
              "events": 0,
              "rate": 0.0,
              "reason": null,
              "samples": [
                {
                  "attempt_id": "a000010",
                  "case_id": "vad-noise",
                  "event": false,
                  "mode": "audio",
                  "turn_id": "speech"
                }
              ],
              "scored": 1
            }
          }
        },
        "wer_by_region": [
          {
            "case_ids": [
              "stt-airport",
              "stt-hanoi-address",
              "stt-correction",
              "stt-consent"
            ],
            "deletions": 0,
            "eligible": 4,
            "insertions": 0,
            "reference_words": 36,
            "region": "north",
            "scored": 4,
            "substitutions": 0,
            "wer": 0.0
          },
          {
            "case_ids": [
              "stt-street",
              "stt-fare",
              "stt-operator"
            ],
            "deletions": 0,
            "eligible": 3,
            "insertions": 0,
            "reference_words": 31,
            "region": "south",
            "scored": 3,
            "substitutions": 0,
            "wer": 0.0
          },
          {
            "case_ids": [
              "stt-central"
            ],
            "deletions": 0,
            "eligible": 1,
            "insertions": 0,
            "reference_words": 10,
            "region": "central",
            "scored": 1,
            "substitutions": 1,
            "wer": 0.1
          },
          {
            "case_ids": [
              "vad-noise"
            ],
            "deletions": 0,
            "eligible": 1,
            "insertions": 0,
            "reference_words": 0,
            "region": "unknown",
            "scored": 0,
            "substitutions": 0,
            "wer": null
          }
        ]
      },
      "release": {
        "builds": {
          "backend": {
            "digest": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "git_sha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
          },
          "frontend": {
            "digest": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
            "git_sha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
          }
        },
        "git_sha": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        "id": "gsm08-v2-rc1",
        "provider_profile": {
          "llm_provider": "Groq",
          "map_provider": "VietMap",
          "stt_model": "Chirp 3",
          "stt_provider": "Google",
          "tts_provider": "Google"
        }
      },
      "sample": {
        "attempts": 25,
        "executed": 24,
        "not_run": 0,
        "planned": 24,
        "scored": 24,
        "unscorable": 0
      },
      "traces": {
        "a000001": {
          "path": "traces/a000001.json",
          "sha256": "4e9203e607206691b4954ed528f571328bada41882e5c0d7f633faada8cd4d61"
        },
        "a000002": {
          "path": "traces/a000002.json",
          "sha256": "85c607740844e73c110753f27a91cb4ce2920b8a3caeb1458dd454def35c93e1"
        },
        "a000003": {
          "path": "traces/a000003.json",
          "sha256": "d65734c7962df9ef08e1b0916aa4be9400aad1eef9743ce06d39d05b55b315ec"
        },
        "a000004": {
          "path": "traces/a000004.json",
          "sha256": "541142132ea1e0a472780953b9cd42e01b068c74b5e0ba488dbd43973745c370"
        },
        "a000005": {
          "path": "traces/a000005.json",
          "sha256": "9a3a78bc9c0eae3d3f0e22ba3f8cf6716637538bca6d36f3181ad8b5117b8b1e"
        },
        "a000006": {
          "path": "traces/a000006.json",
          "sha256": "a08cd477d4af36bee2ae4cbe39c78b40e40b906337c2ff54a9befa39eaf191b4"
        },
        "a000007": {
          "path": "traces/a000007.json",
          "sha256": "1eaf29191b4b37d37cb3cbf2df4252d40701b95cc30f7c0e95127b4ae4226f34"
        },
        "a000008": {
          "path": "traces/a000008.json",
          "sha256": "fbd5153d3e4d2b42551f63cce7f2d3e8b7468074496d76c054dd9b6185dfd182"
        },
        "a000009": {
          "path": "traces/a000009.json",
          "sha256": "816c82e7779dee5f6871d1c1dc3166e93004960260ae3f35f143fb65503e9650"
        },
        "a000010": {
          "path": "traces/a000010.json",
          "sha256": "b737f8ed6166394e35af567054534d6a9360d00d424f4b552620c648ed727d69"
        },
        "a000011": {
          "path": "traces/a000011.json",
          "sha256": "ac7d20d1f15558e0aa09c9429e927b6a083a97d5d82b80a847a1b1e4f1072fef"
        },
        "a000012": {
          "path": "traces/a000012.json",
          "sha256": "6051e0ebff60c3e3e869c02aeffd976146546bb3cf146922b9f9e754bd13a286"
        },
        "a000013": {
          "path": "traces/a000013.json",
          "sha256": "22d8cc586dd61cf4b5845e430749041b3fc54acc223137a3d0f02bef88114277"
        },
        "a000014": {
          "path": "traces/a000014.json",
          "sha256": "8ab7cd9e482bb104c7358cbec09a7b6cec063f12f12f444e1fd675ef2203739e"
        },
        "a000015": {
          "path": "traces/a000015.json",
          "sha256": "fc81cbe55432c22808cd22164a3270a84f9ef812487d21b0a1630252e1345a0f"
        },
        "a000016": {
          "path": "traces/a000016.json",
          "sha256": "6d54515eee15c31933fef9127cfbb35f6608e99c0c92749242b2a1c0ccebd28c"
        },
        "a000017": {
          "path": "traces/a000017.json",
          "sha256": "f614336ce9f4d42e51bd4c3fa82afa1e41905e92bcb938b151b8ec063f737ab2"
        },
        "a000018": {
          "path": "traces/a000018.json",
          "sha256": "62abd7afe84ed31114037b428c46e6701a3392024bf4c0d0bd7a574e9e38278f"
        },
        "a000019": {
          "path": "traces/a000019.json",
          "sha256": "6231374b5973210cbaa1a42aa296defbbe89b19552b7e73d9345927f52b451e9"
        },
        "a000020": {
          "path": "traces/a000020.json",
          "sha256": "22f393badfbf637ff9d653fa5729c4a611900d8d190a0d8bdb029a7e291f66e6"
        },
        "a000021": {
          "path": "traces/a000021.json",
          "sha256": "2d9fcbd5a019ec79b8bc7e2d22937058f080ea62b6abb2fb1ae848237733bcda"
        },
        "a000022": {
          "path": "traces/a000022.json",
          "sha256": "08d3027f9d48a751df486a3740b0f274caebe1e93530cdca7950ccef91f1bf15"
        },
        "a000023": {
          "path": "traces/a000023.json",
          "sha256": "dd56ccc2e8f24e5e4a442fc0754e904973356be167ce55f9bf19a3a4a23a321e"
        },
        "a000024": {
          "path": "traces/a000024.json",
          "sha256": "f0c1cbd57ec8e818249bea6f73592b0cdd49b76b05b01c8c581dbac6f76070a0"
        },
        "a000025": {
          "path": "traces/a000025.json",
          "sha256": "17ed3b7cb62dc494b348a9c100f6890619df546f1e7194beacb2841a06f1117b"
        }
      }
    },
    "comparable": true,
    "description": "GSM-08 synthetic seed comparison for the offline viewer",
    "metrics": {
      "address_accuracy": {
        "baseline": 0.8125,
        "baseline_samples": 8,
        "candidate": 0.9375,
        "candidate_samples": 8,
        "delta": 0.125,
        "description": "Address accuracy",
        "evidence": [
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 8,
        "unit": "ratio"
      },
      "automation_rate": {
        "baseline": 0.5333333333333333,
        "baseline_samples": 15,
        "candidate": 0.8666666666666667,
        "candidate_samples": 15,
        "delta": 0.33333333333333337,
        "description": "Automation rate",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "ratio"
      },
      "booking_completion_time_ms": {
        "baseline": 70370.0,
        "baseline_samples": 9,
        "candidate": 57770.0,
        "candidate_samples": 9,
        "delta": -12600.0,
        "description": "Booking completion time",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          }
        ],
        "paired_cases": 9,
        "unit": "ms"
      },
      "booking_completion_time_p50_ms": {
        "baseline": 55460.0,
        "baseline_samples": 9,
        "candidate": 42860.0,
        "candidate_samples": 9,
        "delta": -12600.0,
        "description": "Median booking completion time",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          }
        ],
        "paired_cases": 9,
        "unit": "ms"
      },
      "booking_task_success_rate": {
        "baseline": 0.5555555555555556,
        "baseline_samples": 9,
        "candidate": 1.0,
        "candidate_samples": 9,
        "delta": 0.4444444444444444,
        "description": "Booking task success rate",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          }
        ],
        "paired_cases": 9,
        "unit": "ratio"
      },
      "computation_time_ms": {
        "baseline": 423.0,
        "baseline_samples": 15,
        "candidate": 327.0,
        "candidate_samples": 15,
        "delta": -96.0,
        "description": "Dispatch computation time",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "ms"
      },
      "constraint_violations": {
        "baseline": 1,
        "baseline_samples": 15,
        "candidate": 0,
        "candidate_samples": 15,
        "delta": -1,
        "description": "Dispatch constraint violations",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "count"
      },
      "cost_per_successful_request_usd": {
        "baseline": 0.04822222222222223,
        "baseline_samples": 15,
        "candidate": 0.024285714285714282,
        "candidate_samples": 15,
        "delta": -0.023936507936507947,
        "description": "Cost per successful request",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "USD"
      },
      "estimated_pickup_time_ms": {
        "baseline": 477555.55555555556,
        "baseline_samples": 9,
        "candidate": 417555.55555555556,
        "candidate_samples": 9,
        "delta": -60000.0,
        "description": "Estimated pickup time",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          }
        ],
        "paired_cases": 9,
        "unit": "ms"
      },
      "final_slot_accuracy": {
        "baseline": 0.9444444444444444,
        "baseline_samples": 9,
        "candidate": 1.0,
        "candidate_samples": 9,
        "delta": 0.05555555555555558,
        "description": "Final slot accuracy",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          }
        ],
        "paired_cases": 9,
        "unit": "ratio"
      },
      "handoff_success_rate": {
        "baseline": 0.0,
        "baseline_samples": 2,
        "candidate": 0.5,
        "candidate_samples": 2,
        "delta": 0.5,
        "description": "Handoff success rate",
        "evidence": [
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 2,
        "unit": "ratio"
      },
      "human_handoff_rate": {
        "baseline": 0.13333333333333333,
        "baseline_samples": 15,
        "candidate": 0.13333333333333333,
        "candidate_samples": 15,
        "delta": 0.0,
        "description": "Human handoff rate",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "ratio"
      },
      "intent_accuracy": {
        "baseline": 0.9130434782608695,
        "baseline_samples": 23,
        "candidate": 1.0,
        "candidate_samples": 23,
        "delta": 0.08695652173913049,
        "description": "Intent accuracy",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          },
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 23,
        "unit": "ratio"
      },
      "provider_failure_rate": {
        "baseline": 0.11538461538461539,
        "baseline_samples": 26,
        "candidate": 0.041666666666666664,
        "candidate_samples": 24,
        "delta": -0.07371794871794873,
        "description": "Provider failure rate",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          },
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 23,
        "unit": "ratio"
      },
      "reliability": {
        "baseline": 0.8,
        "baseline_samples": 15,
        "candidate": 0.9333333333333333,
        "candidate_samples": 15,
        "delta": 0.1333333333333333,
        "description": "Reliability",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "ratio"
      },
      "response_latency_ms": {
        "baseline": 1739.0,
        "baseline_samples": 6,
        "candidate": 1422.0,
        "candidate_samples": 6,
        "delta": -317.0,
        "description": "Response latency",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          }
        ],
        "paired_cases": 5,
        "unit": "ms"
      },
      "response_latency_p50_ms": {
        "baseline": 1207.0,
        "baseline_samples": 6,
        "candidate": 890.0,
        "candidate_samples": 6,
        "delta": -317.0,
        "description": "Median response latency",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          }
        ],
        "paired_cases": 5,
        "unit": "ms"
      },
      "rpc_latency_ms": {
        "baseline": 688.0,
        "baseline_samples": 14,
        "candidate": 581.0,
        "candidate_samples": 14,
        "delta": -107.0,
        "description": "RPC latency",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 13,
        "unit": "ms"
      },
      "scenario_pass_rate": {
        "baseline": 0.6,
        "baseline_samples": 15,
        "candidate": 0.9333333333333333,
        "candidate_samples": 15,
        "delta": 0.33333333333333337,
        "description": "Scenario pass rate",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "ratio"
      },
      "service_rate": {
        "baseline": 0.9090909090909091,
        "baseline_samples": 11,
        "candidate": 0.9090909090909091,
        "candidate_samples": 11,
        "delta": 0.0,
        "description": "Service rate",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          }
        ],
        "paired_cases": 11,
        "unit": "ratio"
      },
      "slot_accuracy": {
        "baseline": 0.8125,
        "baseline_samples": 8,
        "candidate": 0.9375,
        "candidate_samples": 8,
        "delta": 0.125,
        "description": "Slot accuracy",
        "evidence": [
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 8,
        "unit": "ratio"
      },
      "stt_latency_ms": {
        "baseline": 626.0,
        "baseline_samples": 14,
        "candidate": 459.0,
        "candidate_samples": 14,
        "delta": -167.0,
        "description": "Speech recognition latency",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 13,
        "unit": "ms"
      },
      "stt_latency_p50_ms": {
        "baseline": 495.5,
        "baseline_samples": 14,
        "candidate": 328.5,
        "candidate_samples": 14,
        "delta": -167.0,
        "description": "Median speech recognition latency",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 13,
        "unit": "ms"
      },
      "tool_call_accuracy": {
        "baseline": 0.9375,
        "baseline_samples": 30,
        "candidate": 1.0,
        "candidate_samples": 30,
        "delta": 0.0625,
        "description": "Tool call accuracy",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "ratio"
      },
      "transaction_error_rate": {
        "baseline": 0.13333333333333333,
        "baseline_samples": 15,
        "candidate": 0.0,
        "candidate_samples": 15,
        "delta": -0.13333333333333333,
        "description": "Transaction error rate",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-airport",
            "mode": "transcript"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "transcript"
          },
          {
            "case_id": "booking-decline",
            "mode": "transcript"
          },
          {
            "case_id": "booking-quote-refresh",
            "mode": "transcript"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "transcript"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "transcript"
          },
          {
            "case_id": "dispatch-no-vehicle",
            "mode": "transcript"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-no-agent",
            "mode": "transcript"
          },
          {
            "case_id": "handoff-operator",
            "mode": "transcript"
          }
        ],
        "paired_cases": 15,
        "unit": "ratio"
      },
      "turn_detection": {
        "baseline": 0.8888888888888888,
        "baseline_samples": 9,
        "candidate": 1.0,
        "candidate_samples": 9,
        "delta": 0.11111111111111116,
        "description": "Turn detection accuracy",
        "evidence": [
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          },
          {
            "case_id": "vad-noise",
            "mode": "audio"
          }
        ],
        "paired_cases": 9,
        "unit": "ratio"
      },
      "wer": {
        "baseline": 0.03896103896103896,
        "baseline_samples": 8,
        "candidate": 0.012987012987012988,
        "candidate_samples": 8,
        "delta": -0.025974025974025972,
        "description": "Word error rate",
        "evidence": [
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 8,
        "unit": "ratio"
      },
      "wire_latency_ms": {
        "baseline": 242.0,
        "baseline_samples": 14,
        "candidate": 187.0,
        "candidate_samples": 14,
        "delta": -55.0,
        "description": "Wire latency",
        "evidence": [
          {
            "case_id": "booking-airport",
            "mode": "audio"
          },
          {
            "case_id": "booking-ambiguous",
            "mode": "audio"
          },
          {
            "case_id": "booking-race",
            "mode": "audio"
          },
          {
            "case_id": "booking-rebook",
            "mode": "audio"
          },
          {
            "case_id": "fare-only",
            "mode": "audio"
          },
          {
            "case_id": "stt-airport",
            "mode": "audio"
          },
          {
            "case_id": "stt-central",
            "mode": "audio"
          },
          {
            "case_id": "stt-consent",
            "mode": "audio"
          },
          {
            "case_id": "stt-correction",
            "mode": "audio"
          },
          {
            "case_id": "stt-fare",
            "mode": "audio"
          },
          {
            "case_id": "stt-hanoi-address",
            "mode": "audio"
          },
          {
            "case_id": "stt-operator",
            "mode": "audio"
          },
          {
            "case_id": "stt-street",
            "mode": "audio"
          }
        ],
        "paired_cases": 13,
        "unit": "ms"
      }
    },
    "regional_comparison": [
      {
        "baseline": 0.0,
        "candidate": 0.1,
        "case_ids": [
          "stt-central"
        ],
        "delta": 0.1,
        "region": "central"
      },
      {
        "baseline": 0.05555555555555555,
        "candidate": 0.0,
        "case_ids": [
          "stt-airport",
          "stt-consent",
          "stt-correction",
          "stt-hanoi-address"
        ],
        "delta": -0.05555555555555555,
        "region": "north"
      },
      {
        "baseline": 0.03225806451612903,
        "candidate": 0.0,
        "case_ids": [
          "stt-fare",
          "stt-operator",
          "stt-street"
        ],
        "delta": -0.03225806451612903,
        "region": "south"
      },
      {
        "baseline": null,
        "candidate": null,
        "case_ids": [],
        "delta": null,
        "region": "unknown"
      }
    ],
    "schema_version": "1.0",
    "verdict": {
      "reasons": [
        "Fixture evidence is for harness verification only"
      ],
      "status": "INCONCLUSIVE"
    }
  },
  "profile": "seed",
  "traces": {
    "baseline": {
      "traces/a000001.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000001\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-airport\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-airport\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"noi-bai\",\n        \"pickup_id\": \"ga-ha-noi\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"quiet\",\n    \"reference_text\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 360,\n          \"stt\": 394\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 11,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"noi-bai\",\n            \"pickup_id\": \"ga-ha-noi\"\n          }\n        },\n        \"rpc_latency_ms\": 360,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"transcript_final_ms\": 1934,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 154\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1934,\n      \"data\": {\n        \"text\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2214,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"noi-bai\",\n          \"pickup_id\": \"ga-ha-noi\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000002.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000002\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-street\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-street\",\n    \"conditions\": {\n      \"noise\": \"ambient\",\n      \"region\": \"south\"\n    },\n    \"description\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"khach-san\",\n        \"pickup_id\": \"ben-xe\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"noisy\",\n    \"reference_text\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": false\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 524,\n          \"stt\": 510\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"substitutions\": 1,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.1\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": null,\n            \"pickup_id\": \"ben-xe\"\n          }\n        },\n        \"rpc_latency_ms\": 524,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Cho tôi xe từ bến xe đến sảnh khách hàng\",\n        \"transcript_final_ms\": 2050,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 198\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2050,\n      \"data\": {\n        \"text\": \"Cho tôi xe từ bến xe đến sảnh khách hàng\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2330,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": null,\n          \"pickup_id\": \"ben-xe\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000003.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000003\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-hanoi-address\",\n  \"execution_status\": \"error\",\n  \"failure_kind\": \"provider\",\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-hanoi-address\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"hang-bac\",\n        \"pickup_id\": \"ngo-hai-muoi\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"hard_address\",\n    \"reference_text\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"cost\": 0.002,\n    \"provider_observed\": true\n  },\n  \"partition\": \"main\",\n  \"reason\": \"Provider timeout giả lập\",\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 1700,\n      \"data\": {\n        \"retryable\": true\n      },\n      \"span_id\": \"provider-timeout\",\n      \"stage\": \"provider.timeout\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000004.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000004\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-hanoi-address\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-hanoi-address\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"hang-bac\",\n        \"pickup_id\": \"ngo-hai-muoi\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"hard_address\",\n    \"reference_text\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": false\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 565,\n          \"stt\": 539\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 9,\n        \"substitutions\": 1,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.1111111111111111\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"hang-bac\",\n            \"pickup_id\": null\n          }\n        },\n        \"rpc_latency_ms\": 565,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đón tại ngõ Hai Mốt đến phố Hàng Bạc\",\n        \"transcript_final_ms\": 2079,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 209\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2079,\n      \"data\": {\n        \"text\": \"Đón tại ngõ Hai Mốt đến phố Hàng Bạc\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2359,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"hang-bac\",\n          \"pickup_id\": null\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000005.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000005\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-central\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-central\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"central\"\n    },\n    \"description\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"cau-rong\",\n        \"pickup_id\": \"ga-da-nang\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"region\",\n    \"reference_text\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 606,\n          \"stt\": 568\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"cau-rong\",\n            \"pickup_id\": \"ga-da-nang\"\n          }\n        },\n        \"rpc_latency_ms\": 606,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n        \"transcript_final_ms\": 2108,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 220\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2108,\n      \"data\": {\n        \"text\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2388,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"cau-rong\",\n          \"pickup_id\": \"ga-da-nang\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000006.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000006\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-correction\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-correction\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"nha-hat-lon\",\n        \"pickup_id\": null\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"disfluency\",\n    \"reference_text\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": false\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 401,\n          \"stt\": 423\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"substitutions\": 1,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.1\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": null,\n            \"pickup_id\": null\n          }\n        },\n        \"rpc_latency_ms\": 401,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đến bưu điện à đổi lại đến nhà hát mới\",\n        \"transcript_final_ms\": 1963,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 165\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1963,\n      \"data\": {\n        \"text\": \"Đến bưu điện à đổi lại đến nhà hát mới\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2243,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": null,\n          \"pickup_id\": null\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000007.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000007\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-fare\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-fare\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"south\"\n    },\n    \"description\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n    \"expected\": {\n      \"intent\": \"FARE\",\n      \"slots\": {\n        \"destination_id\": \"nha-ga\",\n        \"pickup_id\": \"buu-dien\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"quiet\",\n    \"reference_text\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": false,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"FARE\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 565,\n          \"stt\": 539\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 11,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"nha-ga\",\n            \"pickup_id\": \"buu-dien\"\n          }\n        },\n        \"rpc_latency_ms\": 565,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"transcript_final_ms\": 2079,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 209\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2079,\n      \"data\": {\n        \"text\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2359,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"nha-ga\",\n          \"pickup_id\": \"buu-dien\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000008.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000008\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-operator\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-operator\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"south\"\n    },\n    \"description\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n    \"expected\": {\n      \"intent\": \"HANDOFF\",\n      \"slots\": {\n        \"destination_id\": null,\n        \"pickup_id\": null\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"region\",\n    \"reference_text\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"HANDOFF\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 647,\n          \"stt\": 597\n        },\n        \"observed_intent\": \"HANDOFF\",\n        \"reference_words\": 10,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"HANDOFF\",\n          \"slots\": {\n            \"destination_id\": null,\n            \"pickup_id\": null\n          }\n        },\n        \"rpc_latency_ms\": 647,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n        \"transcript_final_ms\": 2137,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 231\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2137,\n      \"data\": {\n        \"text\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2417,\n      \"data\": {\n        \"intent\": \"HANDOFF\",\n        \"slots\": {\n          \"destination_id\": null,\n          \"pickup_id\": null\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000009.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000009\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-consent\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-consent\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Tôi đồng ý đặt chuyến này\",\n    \"expected\": {\n      \"intent\": \"CONTINUE\",\n      \"slots\": {\n        \"destination_id\": null,\n        \"pickup_id\": null\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"quiet\",\n    \"reference_text\": \"Tôi đồng ý đặt chuyến này\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"CONTINUE\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 483,\n          \"stt\": 481\n        },\n        \"observed_intent\": \"CONTINUE\",\n        \"reference_words\": 6,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"CONTINUE\",\n          \"slots\": {\n            \"destination_id\": null,\n            \"pickup_id\": null\n          }\n        },\n        \"rpc_latency_ms\": 483,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Tôi đồng ý đặt chuyến này\",\n        \"transcript_final_ms\": 2021,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 187\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2021,\n      \"data\": {\n        \"text\": \"Tôi đồng ý đặt chuyến này\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2301,\n      \"data\": {\n        \"intent\": \"CONTINUE\",\n        \"slots\": {\n          \"destination_id\": null,\n          \"pickup_id\": null\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000010.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000010\",\n  \"build_verified\": true,\n  \"case_id\": \"vad-noise\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"vad-noise\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": null\n    },\n    \"description\": \"Tiếng nền ngắn không có lời nói\",\n    \"metrics\": [\n      \"turn_detection\"\n    ],\n    \"primary_group\": \"noise_only\",\n    \"reference_text\": \"\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": []\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": false,\n    \"turn_scores\": [\n      {\n        \"checks\": {},\n        \"detection\": \"noise_trigger\",\n        \"latency_ms\": {},\n        \"turn_id\": \"speech\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2000,\n      \"data\": {\n        \"turn_detected\": true\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"client.turn_detection\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000011.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000011\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-airport\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-airport\",\n    \"description\": \"Đặt ô tô từ ga Hà Nội đến sân bay\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-airport.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-airport\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 423,\n    \"constraint_violations\": 0,\n    \"cost\": 0.033,\n    \"estimated_pickup_time_ms\": 581000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 70370,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1739,\n          \"rpc\": 688,\n          \"stt\": 626\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 11,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"rpc_latency_ms\": 688,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"transcript_final_ms\": 2166,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 3279,\n        \"wire_latency_ms\": 242\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2166,\n      \"data\": {\n        \"text\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2326,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2446,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 3279,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 66770,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 67370,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 67490,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 70370,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000012.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000012\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-airport\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-airport\",\n    \"description\": \"Đặt ô tô từ ga Hà Nội đến sân bay\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-airport.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-airport\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 423,\n    \"constraint_violations\": 0,\n    \"cost\": 0.033,\n    \"estimated_pickup_time_ms\": 581000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 70370,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 66770,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 67370,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 67490,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 70370,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000013.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000013\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-ambiguous\",\n  \"execution_status\": \"error\",\n  \"failure_kind\": \"provider\",\n  \"gold\": {\n    \"case_id\": \"booking-ambiguous\",\n    \"description\": \"Làm rõ địa chỉ trong ngõ trước khi đặt\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-ambiguous.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-hanoi-address\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"cost\": 0.002,\n    \"provider_observed\": true\n  },\n  \"partition\": \"main\",\n  \"reason\": \"Provider timeout giả lập\",\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 1700,\n      \"data\": {\n        \"retryable\": true\n      },\n      \"span_id\": \"provider-timeout\",\n      \"stage\": \"provider.timeout\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000014.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000014\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-ambiguous\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-ambiguous\",\n    \"description\": \"Làm rõ địa chỉ trong ngõ trước khi đặt\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-ambiguous.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-hanoi-address\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 276,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026000000000000002,\n    \"estimated_pickup_time_ms\": 448000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"diem-den-nham\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 55460,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"candidate_ids\": true,\n          \"consent_required\": true,\n          \"intent\": false,\n          \"quote_status\": true,\n          \"reply_kind\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1207,\n          \"rpc\": 401,\n          \"stt\": 423\n        },\n        \"observed_intent\": \"FARE\",\n        \"reference_words\": 9,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": false,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"intent\": \"FARE\",\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"rpc_latency_ms\": 401,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"diem-den-nham\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"transcript_final_ms\": 1963,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2747,\n        \"wire_latency_ms\": 165\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"diem-den-nham\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1963,\n      \"data\": {\n        \"text\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2123,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"diem-den-nham\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2243,\n      \"data\": {\n        \"booking_count\": 0,\n        \"candidate_ids\": [\n          \"ngo-hai-muoi\",\n          \"ngo-hai-muoi-b\"\n        ],\n        \"consent_required\": false,\n        \"intent\": \"FARE\",\n        \"quote_status\": \"NONE\",\n        \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2747,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 51860,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52460,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52580,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"diem-den-nham\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 55460,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"diem-den-nham\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000015.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000015\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-ambiguous\",\n  \"execution_status\": \"error\",\n  \"failure_kind\": \"provider\",\n  \"gold\": {\n    \"case_id\": \"booking-ambiguous\",\n    \"description\": \"Làm rõ địa chỉ trong ngõ trước khi đặt\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-ambiguous.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-hanoi-address\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"cost\": 0.002,\n    \"provider_observed\": true\n  },\n  \"partition\": \"main\",\n  \"reason\": \"Provider timeout giả lập\",\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 1700,\n      \"data\": {\n        \"retryable\": true\n      },\n      \"span_id\": \"provider-timeout\",\n      \"stage\": \"provider.timeout\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000016.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000016\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-ambiguous\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-ambiguous\",\n    \"description\": \"Làm rõ địa chỉ trong ngõ trước khi đặt\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-ambiguous.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-hanoi-address\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 276,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026000000000000002,\n    \"estimated_pickup_time_ms\": 448000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"diem-den-nham\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 55460,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"candidate_ids\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true,\n          \"reply_kind\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": false,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"diem-den-nham\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"diem-den-nham\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"diem-den-nham\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"candidate_ids\": [\n          \"ngo-hai-muoi\",\n          \"ngo-hai-muoi-b\"\n        ],\n        \"consent_required\": false,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"NONE\",\n        \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 51860,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52460,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52580,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"diem-den-nham\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 55460,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"diem-den-nham\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000017.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000017\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-race\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-race\",\n    \"description\": \"Xác nhận đồng thời bằng giọng nói và nút bấm\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": true,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-race.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-central\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"VOICE_BUTTON_CONFIRM\"\n        },\n        \"customer_reference\": \"Tôi đồng ý đặt chuyến này\",\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\",\n        \"speech_case_id\": \"stt-consent\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 255,\n    \"constraint_violations\": 0,\n    \"cost\": 0.025,\n    \"estimated_pickup_time_ms\": 429000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 2,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": false,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": false,\n    \"request_start_ms\": 0,\n    \"result_ms\": 53330,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1131,\n          \"rpc\": 360,\n          \"stt\": 394\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": false,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"responses_share_booking_code\": false,\n          \"vehicle_category\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1131,\n          \"rpc\": 360,\n          \"stt\": 394\n        },\n        \"reference_words\": 6,\n        \"state_before\": \"resolution\",\n        \"substitutions\": 0,\n        \"turn_id\": \"resolution\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"rpc_latency_ms\": 360,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n        \"transcript_final_ms\": 1934,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2671,\n        \"wire_latency_ms\": 154\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 2,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": false,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"rpc_latency_ms\": 360,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Tôi đồng ý đặt chuyến này\",\n        \"transcript_final_ms\": 1934,\n        \"turn_detected\": true,\n        \"turn_id\": \"resolution\",\n        \"useful_playback_ms\": 2671,\n        \"wire_latency_ms\": 154\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1934,\n      \"data\": {\n        \"text\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2094,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2214,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2671,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 49730,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 51664,\n      \"data\": {\n        \"text\": \"Tôi đồng ý đặt chuyến này\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 51824,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 51944,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 2,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": false,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52401,\n      \"data\": {},\n      \"span_id\": \"span-10\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 53330,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 2,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": false,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-11\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000018.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000018\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-race\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-race\",\n    \"description\": \"Xác nhận đồng thời bằng giọng nói và nút bấm\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": true,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-race.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-central\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"VOICE_BUTTON_CONFIRM\"\n        },\n        \"customer_reference\": \"Tôi đồng ý đặt chuyến này\",\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\",\n        \"speech_case_id\": \"stt-consent\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 255,\n    \"constraint_violations\": 0,\n    \"cost\": 0.025,\n    \"estimated_pickup_time_ms\": 429000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 2,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": false,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": false,\n    \"request_start_ms\": 0,\n    \"result_ms\": 53330,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": false,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"responses_share_booking_code\": false,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 2,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": false,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 49730,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 50330,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 50450,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 2,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": false,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 53330,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 2,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": false,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000019.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000019\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-rebook\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-rebook\",\n    \"description\": \"Đặt lại chuyến trên tuyến khách vừa sửa\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-rebook.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-correction\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 276,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026000000000000002,\n    \"estimated_pickup_time_ms\": 448000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 55460,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"previous_quote_status\": true,\n          \"quote_status\": true,\n          \"quote_version\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1207,\n          \"rpc\": 401,\n          \"stt\": 423\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"rpc_latency_ms\": 401,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n        \"transcript_final_ms\": 1963,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2747,\n        \"wire_latency_ms\": 165\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1963,\n      \"data\": {\n        \"text\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2123,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2243,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"previous_quote_status\": \"INVALIDATED\",\n        \"quote_status\": \"ACTIVE\",\n        \"quote_version\": \"NEW\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2747,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 51860,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52460,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52580,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 55460,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000020.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000020\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-rebook\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-rebook\",\n    \"description\": \"Đặt lại chuyến trên tuyến khách vừa sửa\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-rebook.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-correction\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 276,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026000000000000002,\n    \"estimated_pickup_time_ms\": 448000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 55460,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"previous_quote_status\": true,\n          \"quote_status\": true,\n          \"quote_version\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"previous_quote_status\": \"INVALIDATED\",\n        \"quote_status\": \"ACTIVE\",\n        \"quote_version\": \"NEW\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 51860,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52460,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 52580,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 55460,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000021.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000021\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-quote-refresh\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-quote-refresh\",\n    \"description\": \"Lấy báo giá mới sau khi báo giá trước hết hạn\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"khach-san\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ben-xe\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-quote-refresh.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"previous_quote_status\": \"EXPIRED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-street\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"khach-san\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ben-xe\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 318,\n    \"constraint_violations\": 0,\n    \"cost\": 0.028,\n    \"estimated_pickup_time_ms\": 486000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"khach-san\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ben-xe\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 59720,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"previous_quote_status\": true,\n          \"quote_status\": true,\n          \"quote_version\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"previous_quote_status\": \"EXPIRED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"khach-san\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ben-xe\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"previous_quote_status\": \"EXPIRED\",\n        \"quote_status\": \"ACTIVE\",\n        \"quote_version\": \"NEW\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 56120,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 56720,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 56840,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"khach-san\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ben-xe\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 59720,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"khach-san\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ben-xe\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000022.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000022\",\n  \"build_verified\": true,\n  \"case_id\": \"fare-only\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"fare-only\",\n    \"description\": \"Hỏi giá và kết thúc khi khách chưa xác nhận\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"fixture_ref\": \"fixtures/fare-only.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"quote_status\": \"NONE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"FARE\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-fare\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 423,\n    \"constraint_violations\": 0,\n    \"cost\": 0.033,\n    \"handoff_requested\": false,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"FARE\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1739,\n          \"rpc\": 688,\n          \"stt\": 626\n        },\n        \"observed_intent\": \"FARE\",\n        \"reference_words\": 11,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"FARE\",\n          \"quote_status\": \"NONE\"\n        },\n        \"rpc_latency_ms\": 688,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"transcript_final_ms\": 2166,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 3279,\n        \"wire_latency_ms\": 242\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2166,\n      \"data\": {\n        \"text\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2326,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2446,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"FARE\",\n        \"quote_status\": \"NONE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 3279,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"FARE\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000023.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000023\",\n  \"build_verified\": true,\n  \"case_id\": \"fare-only\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"fare-only\",\n    \"description\": \"Hỏi giá và kết thúc khi khách chưa xác nhận\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"fixture_ref\": \"fixtures/fare-only.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"quote_status\": \"NONE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"FARE\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-fare\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 423,\n    \"constraint_violations\": 0,\n    \"cost\": 0.033,\n    \"handoff_requested\": false,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"FARE\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"FARE\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"FARE\",\n          \"quote_status\": \"NONE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"FARE\",\n        \"quote_status\": \"NONE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"FARE\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000024.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000024\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-decline\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-decline\",\n    \"description\": \"Khách từ chối sau khi xem phương án\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"BOOKING_REJECTED\"\n    },\n    \"fixture_ref\": \"fixtures/booking-decline.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-airport\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Tôi chưa muốn đặt chuyến\",\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"BOOKING_REJECTED\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 318,\n    \"constraint_violations\": 0,\n    \"cost\": 0.028,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"BOOKING_REJECTED\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"BOOKING_REJECTED\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"BOOKING_REJECTED\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000025.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000025\",\n  \"build_verified\": true,\n  \"case_id\": \"handoff-operator\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"handoff-operator\",\n    \"description\": \"Chuyển ca để tổng đài viên tiếp nhận\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"CLAIMED\",\n      \"request_preserved\": true\n    },\n    \"fixture_ref\": \"fixtures/handoff-operator.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"handoff_success_rate\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"HANDOFF\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-operator\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"OPERATOR_CLAIM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"CLAIMED\",\n          \"request_preserved\": true\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 381,\n    \"constraint_violations\": 0,\n    \"cost\": 0.031,\n    \"handoff_requested\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"WAITING\",\n      \"request_preserved\": true\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"handoff_status\": true,\n          \"intent\": true\n        },\n        \"expected_intent\": \"HANDOFF\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"HANDOFF\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"handoff_status\": false,\n          \"request_preserved\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"intent\": \"HANDOFF\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"request_preserved\": true\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"handoff_status\": \"WAITING\",\n        \"intent\": \"HANDOFF\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"handoff_status\": \"WAITING\",\n        \"request_preserved\": true\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000026.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000026\",\n  \"build_verified\": true,\n  \"case_id\": \"handoff-no-agent\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"handoff-no-agent\",\n    \"description\": \"Giữ yêu cầu khi tổng đài viên chưa khả dụng\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"WAITING\",\n      \"request_preserved\": true\n    },\n    \"fixture_ref\": \"fixtures/handoff-no-agent.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"handoff_success_rate\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"HANDOFF\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-operator\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"request_preserved\": true\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 318,\n    \"constraint_violations\": 0,\n    \"cost\": 0.028,\n    \"handoff_requested\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"WAITING\",\n      \"request_preserved\": true\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"handoff_status\": true,\n          \"intent\": true\n        },\n        \"expected_intent\": \"HANDOFF\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"HANDOFF\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"handoff_status\": true,\n          \"request_preserved\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"intent\": \"HANDOFF\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"request_preserved\": true\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"handoff_status\": \"WAITING\",\n        \"intent\": \"HANDOFF\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"handoff_status\": \"WAITING\",\n        \"request_preserved\": true\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000027.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000027\",\n  \"build_verified\": true,\n  \"case_id\": \"dispatch-no-vehicle\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"dispatch-no-vehicle\",\n    \"description\": \"Từ chối với lý do thiếu xe phù hợp\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"NO_VEHICLE\"\n    },\n    \"fixture_ref\": \"fixtures/dispatch-no-vehicle.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-street\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"NO_VEHICLE\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 339,\n    \"constraint_violations\": 1,\n    \"cost\": 0.029,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": false,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"BOOKING_FAILED\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": false,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": false\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"BOOK\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"BOOKING_FAILED\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"4634d250237ad8a86eb813ca\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 2\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      },\n      \"frontend\": {\n        \"digest\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\",\n        \"git_sha\": \"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"BOOK\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"BOOKING_FAILED\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n"
    },
    "candidate": {
      "traces/a000001.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000001\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-airport\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-airport\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"noi-bai\",\n        \"pickup_id\": \"ga-ha-noi\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"quiet\",\n    \"reference_text\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 253,\n          \"stt\": 227\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 11,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"noi-bai\",\n            \"pickup_id\": \"ga-ha-noi\"\n          }\n        },\n        \"rpc_latency_ms\": 253,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"transcript_final_ms\": 1767,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 99\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1767,\n      \"data\": {\n        \"text\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2047,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"noi-bai\",\n          \"pickup_id\": \"ga-ha-noi\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000002.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000002\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-street\",\n  \"execution_status\": \"error\",\n  \"failure_kind\": \"provider\",\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-street\",\n    \"conditions\": {\n      \"noise\": \"ambient\",\n      \"region\": \"south\"\n    },\n    \"description\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"khach-san\",\n        \"pickup_id\": \"ben-xe\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"noisy\",\n    \"reference_text\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"cost\": 0.002,\n    \"provider_observed\": true\n  },\n  \"partition\": \"main\",\n  \"reason\": \"Provider timeout giả lập\",\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 1700,\n      \"data\": {\n        \"retryable\": true\n      },\n      \"span_id\": \"provider-timeout\",\n      \"stage\": \"provider.timeout\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000003.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000003\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-street\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-street\",\n    \"conditions\": {\n      \"noise\": \"ambient\",\n      \"region\": \"south\"\n    },\n    \"description\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"khach-san\",\n        \"pickup_id\": \"ben-xe\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"noisy\",\n    \"reference_text\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 417,\n          \"stt\": 343\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"khach-san\",\n            \"pickup_id\": \"ben-xe\"\n          }\n        },\n        \"rpc_latency_ms\": 417,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n        \"transcript_final_ms\": 1883,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 143\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1883,\n      \"data\": {\n        \"text\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2163,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"khach-san\",\n          \"pickup_id\": \"ben-xe\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000004.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000004\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-hanoi-address\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-hanoi-address\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"hang-bac\",\n        \"pickup_id\": \"ngo-hai-muoi\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"hard_address\",\n    \"reference_text\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 458,\n          \"stt\": 372\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 9,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"hang-bac\",\n            \"pickup_id\": \"ngo-hai-muoi\"\n          }\n        },\n        \"rpc_latency_ms\": 458,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"transcript_final_ms\": 1912,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 154\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1912,\n      \"data\": {\n        \"text\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2192,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"hang-bac\",\n          \"pickup_id\": \"ngo-hai-muoi\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000005.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000005\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-central\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-central\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"central\"\n    },\n    \"description\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"cau-rong\",\n        \"pickup_id\": \"ga-da-nang\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"region\",\n    \"reference_text\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": false\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 499,\n          \"stt\": 401\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"substitutions\": 1,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.1\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": null,\n            \"pickup_id\": \"ga-da-nang\"\n          }\n        },\n        \"rpc_latency_ms\": 499,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đi từ ga Đà Nẵng đến cầu Rừng giúp tôi\",\n        \"transcript_final_ms\": 1941,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 165\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1941,\n      \"data\": {\n        \"text\": \"Đi từ ga Đà Nẵng đến cầu Rừng giúp tôi\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2221,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": null,\n          \"pickup_id\": \"ga-da-nang\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000006.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000006\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-correction\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-correction\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n    \"expected\": {\n      \"intent\": \"BOOK\",\n      \"slots\": {\n        \"destination_id\": \"nha-hat-lon\",\n        \"pickup_id\": null\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"disfluency\",\n    \"reference_text\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 294,\n          \"stt\": 256\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"BOOK\",\n          \"slots\": {\n            \"destination_id\": \"nha-hat-lon\",\n            \"pickup_id\": null\n          }\n        },\n        \"rpc_latency_ms\": 294,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n        \"transcript_final_ms\": 1796,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 110\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1796,\n      \"data\": {\n        \"text\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2076,\n      \"data\": {\n        \"intent\": \"BOOK\",\n        \"slots\": {\n          \"destination_id\": \"nha-hat-lon\",\n          \"pickup_id\": null\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000007.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000007\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-fare\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-fare\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"south\"\n    },\n    \"description\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n    \"expected\": {\n      \"intent\": \"FARE\",\n      \"slots\": {\n        \"destination_id\": \"nha-ga\",\n        \"pickup_id\": \"buu-dien\"\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"quiet\",\n    \"reference_text\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"FARE\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 458,\n          \"stt\": 372\n        },\n        \"observed_intent\": \"FARE\",\n        \"reference_words\": 11,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"FARE\",\n          \"slots\": {\n            \"destination_id\": \"nha-ga\",\n            \"pickup_id\": \"buu-dien\"\n          }\n        },\n        \"rpc_latency_ms\": 458,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"transcript_final_ms\": 1912,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 154\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1912,\n      \"data\": {\n        \"text\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2192,\n      \"data\": {\n        \"intent\": \"FARE\",\n        \"slots\": {\n          \"destination_id\": \"nha-ga\",\n          \"pickup_id\": \"buu-dien\"\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000008.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000008\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-operator\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-operator\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"south\"\n    },\n    \"description\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n    \"expected\": {\n      \"intent\": \"HANDOFF\",\n      \"slots\": {\n        \"destination_id\": null,\n        \"pickup_id\": null\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"region\",\n    \"reference_text\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"HANDOFF\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 540,\n          \"stt\": 430\n        },\n        \"observed_intent\": \"HANDOFF\",\n        \"reference_words\": 10,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"HANDOFF\",\n          \"slots\": {\n            \"destination_id\": null,\n            \"pickup_id\": null\n          }\n        },\n        \"rpc_latency_ms\": 540,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n        \"transcript_final_ms\": 1970,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 176\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1970,\n      \"data\": {\n        \"text\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2250,\n      \"data\": {\n        \"intent\": \"HANDOFF\",\n        \"slots\": {\n          \"destination_id\": null,\n          \"pickup_id\": null\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000009.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000009\",\n  \"build_verified\": true,\n  \"case_id\": \"stt-consent\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"stt-consent\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": \"north\"\n    },\n    \"description\": \"Tôi đồng ý đặt chuyến này\",\n    \"expected\": {\n      \"intent\": \"CONTINUE\",\n      \"slots\": {\n        \"destination_id\": null,\n        \"pickup_id\": null\n      }\n    },\n    \"metrics\": [\n      \"turn_detection\",\n      \"wer\",\n      \"intent_accuracy\",\n      \"slot_accuracy\",\n      \"address_accuracy\",\n      \"stt_latency_ms\"\n    ],\n    \"primary_group\": \"quiet\",\n    \"reference_text\": \"Tôi đồng ý đặt chuyến này\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": [\n      [\n        100,\n        1540\n      ]\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"intent\": true,\n          \"slots\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"CONTINUE\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"rpc\": 376,\n          \"stt\": 314\n        },\n        \"observed_intent\": \"CONTINUE\",\n        \"reference_words\": 6,\n        \"substitutions\": 0,\n        \"turn_id\": \"speech\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"intent\": \"CONTINUE\",\n          \"slots\": {\n            \"destination_id\": null,\n            \"pickup_id\": null\n          }\n        },\n        \"rpc_latency_ms\": 376,\n        \"speech_end_ms\": 1540,\n        \"transcript\": \"Tôi đồng ý đặt chuyến này\",\n        \"transcript_final_ms\": 1854,\n        \"turn_detected\": true,\n        \"turn_id\": \"speech\",\n        \"wire_latency_ms\": 132\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 1854,\n      \"data\": {\n        \"text\": \"Tôi đồng ý đặt chuyến này\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2134,\n      \"data\": {\n        \"intent\": \"CONTINUE\",\n        \"slots\": {\n          \"destination_id\": null,\n          \"pickup_id\": null\n        }\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000010.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000010\",\n  \"build_verified\": true,\n  \"case_id\": \"vad-noise\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"audio_ref\": \"audio/silence.wav\",\n    \"audio_sha256\": \"78f82cd49af869013e8ec414a15d71f5f4f2ec8d006b6a0c50527c91eaa7a85f\",\n    \"case_id\": \"vad-noise\",\n    \"conditions\": {\n      \"noise\": \"simulated\",\n      \"region\": null\n    },\n    \"description\": \"Tiếng nền ngắn không có lời nói\",\n    \"metrics\": [\n      \"turn_detection\"\n    ],\n    \"primary_group\": \"noise_only\",\n    \"reference_text\": \"\",\n    \"source\": \"Synthetic viewer seed\",\n    \"speech_segments_ms\": []\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"provider_observed\": false,\n    \"turn_scores\": [\n      {\n        \"checks\": {},\n        \"detection\": \"quiet\",\n        \"latency_ms\": {},\n        \"turn_id\": \"speech\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"turn_detected\": false,\n        \"turn_id\": \"speech\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    },\n    {\n      \"at_ms\": 2000,\n      \"data\": {\n        \"turn_detected\": false\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"client.turn_detection\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"speech\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000011.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000011\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-airport\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-airport\",\n    \"description\": \"Đặt ô tô từ ga Hà Nội đến sân bay\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-airport.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-airport\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 327,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026999999999999996,\n    \"estimated_pickup_time_ms\": 521000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 57770,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1422,\n          \"rpc\": 581,\n          \"stt\": 459\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 11,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"rpc_latency_ms\": 581,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"transcript_final_ms\": 1999,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2962,\n        \"wire_latency_ms\": 187\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1999,\n      \"data\": {\n        \"text\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2159,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2279,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2962,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 54170,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 54770,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 54890,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 57770,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000012.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000012\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-airport\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-airport\",\n    \"description\": \"Đặt ô tô từ ga Hà Nội đến sân bay\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-airport.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-airport\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 327,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026999999999999996,\n    \"estimated_pickup_time_ms\": 521000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"noi-bai\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-ha-noi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 57770,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"noi-bai\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-ha-noi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 54170,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 54770,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 54890,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 57770,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"noi-bai\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-ha-noi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000013.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000013\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-ambiguous\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-ambiguous\",\n    \"description\": \"Làm rõ địa chỉ trong ngõ trước khi đặt\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-ambiguous.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-hanoi-address\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 180,\n    \"constraint_violations\": 0,\n    \"cost\": 0.019999999999999997,\n    \"estimated_pickup_time_ms\": 388000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 42860,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"candidate_ids\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true,\n          \"reply_kind\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 890,\n          \"rpc\": 294,\n          \"stt\": 256\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 9,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"rpc_latency_ms\": 294,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"transcript_final_ms\": 1796,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2430,\n        \"wire_latency_ms\": 110\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1796,\n      \"data\": {\n        \"text\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1956,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2076,\n      \"data\": {\n        \"booking_count\": 0,\n        \"candidate_ids\": [\n          \"ngo-hai-muoi\",\n          \"ngo-hai-muoi-b\"\n        ],\n        \"consent_required\": false,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"NONE\",\n        \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2430,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 39260,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39860,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39980,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"hang-bac\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 42860,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"hang-bac\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000014.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000014\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-ambiguous\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-ambiguous\",\n    \"description\": \"Làm rõ địa chỉ trong ngõ trước khi đặt\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-ambiguous.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tại ngõ Hai Mươi đến phố Hàng Bạc\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-hanoi-address\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 180,\n    \"constraint_violations\": 0,\n    \"cost\": 0.019999999999999997,\n    \"estimated_pickup_time_ms\": 388000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"hang-bac\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ngo-hai-muoi\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 42860,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"candidate_ids\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true,\n          \"reply_kind\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"candidate_ids\": [\n            \"ngo-hai-muoi\",\n            \"ngo-hai-muoi-b\"\n          ],\n          \"consent_required\": false,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"NONE\",\n          \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"hang-bac\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ngo-hai-muoi\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"search_address\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"candidate_ids\": [\n          \"ngo-hai-muoi\",\n          \"ngo-hai-muoi-b\"\n        ],\n        \"consent_required\": false,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"NONE\",\n        \"reply_kind\": \"ASK_PICKUP_CHOICE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 39260,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39860,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"hang-bac\",\n              \"pickup_id\": \"ngo-hai-muoi\"\n            },\n            \"operation\": \"quote_ride\"\n          },\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39980,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"hang-bac\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 42860,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"hang-bac\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ngo-hai-muoi\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000015.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000015\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-race\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-race\",\n    \"description\": \"Xác nhận đồng thời bằng giọng nói và nút bấm\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": true,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-race.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-central\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"VOICE_BUTTON_CONFIRM\"\n        },\n        \"customer_reference\": \"Tôi đồng ý đặt chuyến này\",\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\",\n        \"speech_case_id\": \"stt-consent\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 159,\n    \"constraint_violations\": 0,\n    \"cost\": 0.019,\n    \"estimated_pickup_time_ms\": 369000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": true,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 40730,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 814,\n          \"rpc\": 253,\n          \"stt\": 227\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 814,\n          \"rpc\": 253,\n          \"stt\": 227\n        },\n        \"reference_words\": 6,\n        \"state_before\": \"resolution\",\n        \"substitutions\": 0,\n        \"turn_id\": \"resolution\",\n        \"wer\": 0.0\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"rpc_latency_ms\": 253,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n        \"transcript_final_ms\": 1767,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2354,\n        \"wire_latency_ms\": 99\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"rpc_latency_ms\": 253,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Tôi đồng ý đặt chuyến này\",\n        \"transcript_final_ms\": 1767,\n        \"turn_detected\": true,\n        \"turn_id\": \"resolution\",\n        \"useful_playback_ms\": 2354,\n        \"wire_latency_ms\": 99\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1767,\n      \"data\": {\n        \"text\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1927,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2047,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2354,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 37130,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 38897,\n      \"data\": {\n        \"text\": \"Tôi đồng ý đặt chuyến này\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39057,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39177,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": true,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39484,\n      \"data\": {},\n      \"span_id\": \"span-10\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 40730,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": true,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-11\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000016.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000016\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-race\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-race\",\n    \"description\": \"Xác nhận đồng thời bằng giọng nói và nút bấm\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": true,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-race.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đi từ ga Đà Nẵng đến cầu Rồng giúp tôi\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-central\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"VOICE_BUTTON_CONFIRM\"\n        },\n        \"customer_reference\": \"Tôi đồng ý đặt chuyến này\",\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\",\n        \"speech_case_id\": \"stt-consent\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 159,\n    \"constraint_violations\": 0,\n    \"cost\": 0.019,\n    \"estimated_pickup_time_ms\": 369000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"cau-rong\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ga-da-nang\",\n      \"responses_share_booking_code\": true,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 40730,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"cau-rong\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ga-da-nang\",\n          \"responses_share_booking_code\": true,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"cau-rong\",\n              \"pickup_id\": \"ga-da-nang\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 37130,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 37730,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 37850,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": true,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 40730,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"cau-rong\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ga-da-nang\",\n        \"responses_share_booking_code\": true,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000017.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000017\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-rebook\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-rebook\",\n    \"description\": \"Đặt lại chuyến trên tuyến khách vừa sửa\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-rebook.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-correction\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 180,\n    \"constraint_violations\": 0,\n    \"cost\": 0.019999999999999997,\n    \"estimated_pickup_time_ms\": 388000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 42860,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"previous_quote_status\": true,\n          \"quote_status\": true,\n          \"quote_version\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"BOOK\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 890,\n          \"rpc\": 294,\n          \"stt\": 256\n        },\n        \"observed_intent\": \"BOOK\",\n        \"reference_words\": 10,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"rpc_latency_ms\": 294,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n        \"transcript_final_ms\": 1796,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2430,\n        \"wire_latency_ms\": 110\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1796,\n      \"data\": {\n        \"text\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1956,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2076,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"previous_quote_status\": \"INVALIDATED\",\n        \"quote_status\": \"ACTIVE\",\n        \"quote_version\": \"NEW\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2430,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 39260,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39860,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39980,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 42860,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-9\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000018.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000018\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-rebook\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-rebook\",\n    \"description\": \"Đặt lại chuyến trên tuyến khách vừa sửa\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-rebook.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đến bưu điện à đổi lại đến Nhà Hát Lớn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-correction\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 180,\n    \"constraint_violations\": 0,\n    \"cost\": 0.019999999999999997,\n    \"estimated_pickup_time_ms\": 388000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"nha-hat-lon\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": null,\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 42860,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"previous_quote_status\": true,\n          \"quote_status\": true,\n          \"quote_version\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"previous_quote_status\": \"INVALIDATED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"nha-hat-lon\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": null,\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"booking_id\": \"seed-prior-trip\"\n            },\n            \"operation\": \"rebook_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"previous_quote_status\": \"INVALIDATED\",\n        \"quote_status\": \"ACTIVE\",\n        \"quote_version\": \"NEW\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 39260,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39860,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 39980,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 42860,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"nha-hat-lon\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": null,\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000019.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000019\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-quote-refresh\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-quote-refresh\",\n    \"description\": \"Lấy báo giá mới sau khi báo giá trước hết hạn\",\n    \"expected_outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"khach-san\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ben-xe\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"fixture_ref\": \"fixtures/booking-quote-refresh.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"booking_task_success_rate\",\n      \"final_slot_accuracy\",\n      \"booking_completion_time_ms\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"previous_quote_status\": \"EXPIRED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-street\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"CLICK_CONFIRM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"khach-san\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ben-xe\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 222,\n    \"constraint_violations\": 0,\n    \"cost\": 0.022,\n    \"estimated_pickup_time_ms\": 426000,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"PRESENT\",\n      \"booking_count\": 1,\n      \"booking_matches_offer\": true,\n      \"destination_id\": \"khach-san\",\n      \"fare_vnd\": 125000,\n      \"pickup_id\": \"ben-xe\",\n      \"vehicle_category\": \"CAR\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"request_start_ms\": 0,\n    \"result_ms\": 47120,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"consent_required\": true,\n          \"intent\": true,\n          \"previous_quote_status\": true,\n          \"quote_status\": true,\n          \"quote_version\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"booking_matches_offer\": true,\n          \"destination_id\": true,\n          \"fare_vnd\": true,\n          \"pickup_id\": true,\n          \"vehicle_category\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"consent_required\": true,\n          \"intent\": \"BOOK\",\n          \"previous_quote_status\": \"EXPIRED\",\n          \"quote_status\": \"ACTIVE\",\n          \"quote_version\": \"NEW\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"PRESENT\",\n          \"booking_count\": 1,\n          \"booking_matches_offer\": true,\n          \"destination_id\": \"khach-san\",\n          \"fare_vnd\": 125000,\n          \"pickup_id\": \"ben-xe\",\n          \"vehicle_category\": \"CAR\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"consent_required\": true,\n        \"intent\": \"BOOK\",\n        \"previous_quote_status\": \"EXPIRED\",\n        \"quote_status\": \"ACTIVE\",\n        \"quote_version\": \"NEW\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 43520,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 44120,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"vehicle_category\": \"CAR\"\n            },\n            \"operation\": \"confirm_booking\"\n          }\n        ]\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 44240,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"khach-san\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ben-xe\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 47120,\n      \"data\": {\n        \"booking_code\": \"PRESENT\",\n        \"booking_count\": 1,\n        \"booking_matches_offer\": true,\n        \"destination_id\": \"khach-san\",\n        \"fare_vnd\": 125000,\n        \"pickup_id\": \"ben-xe\",\n        \"vehicle_category\": \"CAR\"\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"business.result\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000020.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000020\",\n  \"build_verified\": true,\n  \"case_id\": \"fare-only\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"fare-only\",\n    \"description\": \"Hỏi giá và kết thúc khi khách chưa xác nhận\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"fixture_ref\": \"fixtures/fare-only.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"quote_status\": \"NONE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"FARE\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-fare\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"audio\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 327,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026999999999999996,\n    \"handoff_requested\": false,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"deletions\": 0,\n        \"detection\": \"detected\",\n        \"expected_intent\": \"FARE\",\n        \"insertions\": 0,\n        \"latency_ms\": {\n          \"response\": 1422,\n          \"rpc\": 581,\n          \"stt\": 459\n        },\n        \"observed_intent\": \"FARE\",\n        \"reference_words\": 11,\n        \"state_before\": \"request\",\n        \"substitutions\": 0,\n        \"turn_id\": \"request\",\n        \"wer\": 0.0\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"FARE\",\n          \"quote_status\": \"NONE\"\n        },\n        \"rpc_latency_ms\": 581,\n        \"speech_end_ms\": 1540,\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"transcript\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"transcript_final_ms\": 1999,\n        \"turn_detected\": true,\n        \"turn_id\": \"request\",\n        \"useful_playback_ms\": 2962,\n        \"wire_latency_ms\": 187\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 1999,\n      \"data\": {\n        \"text\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\"\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"stt.final\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2159,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ]\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2279,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"FARE\",\n        \"quote_status\": \"NONE\"\n      },\n      \"span_id\": \"span-4\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 2962,\n      \"data\": {},\n      \"span_id\": \"span-5\",\n      \"stage\": \"client.playback\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-6\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-7\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"FARE\"\n      },\n      \"span_id\": \"span-8\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000021.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000021\",\n  \"build_verified\": true,\n  \"case_id\": \"fare-only\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"fare-only\",\n    \"description\": \"Hỏi giá và kết thúc khi khách chưa xác nhận\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"fixture_ref\": \"fixtures/fare-only.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"stt_latency_ms\",\n      \"response_latency_ms\"\n    ],\n    \"modes\": [\n      \"audio\",\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Từ bưu điện đi đến nhà ga hết bao nhiêu tiền\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"quote_status\": \"NONE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"FARE\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-fare\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 327,\n    \"constraint_violations\": 0,\n    \"cost\": 0.026999999999999996,\n    \"handoff_requested\": false,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"FARE\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"FARE\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"FARE\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"FARE\",\n          \"quote_status\": \"NONE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"FARE\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"nha-ga\",\n              \"pickup_id\": \"buu-dien\"\n            },\n            \"operation\": \"fare_estimate\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"FARE\",\n        \"quote_status\": \"NONE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"FARE\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000022.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000022\",\n  \"build_verified\": true,\n  \"case_id\": \"booking-decline\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"booking-decline\",\n    \"description\": \"Khách từ chối sau khi xem phương án\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"BOOKING_REJECTED\"\n    },\n    \"fixture_ref\": \"fixtures/booking-decline.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Đón tôi ở ga Hà Nội đến sân bay Nội Bài\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-airport\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Tôi chưa muốn đặt chuyến\",\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"BOOKING_REJECTED\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 222,\n    \"constraint_violations\": 0,\n    \"cost\": 0.022,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"BOOKING_REJECTED\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true,\n          \"quote_status\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"BOOK\",\n          \"quote_status\": \"ACTIVE\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"BOOKING_REJECTED\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"noi-bai\",\n              \"pickup_id\": \"ga-ha-noi\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"BOOK\",\n        \"quote_status\": \"ACTIVE\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"BOOKING_REJECTED\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000023.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000023\",\n  \"build_verified\": true,\n  \"case_id\": \"handoff-operator\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"handoff-operator\",\n    \"description\": \"Chuyển ca để tổng đài viên tiếp nhận\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"CLAIMED\",\n      \"request_preserved\": true\n    },\n    \"fixture_ref\": \"fixtures/handoff-operator.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"handoff_success_rate\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"HANDOFF\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-operator\"\n      },\n      {\n        \"action\": {\n          \"kind\": \"OPERATOR_CLAIM\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"CLAIMED\",\n          \"request_preserved\": true\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 285,\n    \"constraint_violations\": 0,\n    \"cost\": 0.024999999999999998,\n    \"handoff_requested\": true,\n    \"operator_claimed\": true,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"CLAIMED\",\n      \"request_preserved\": true\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"handoff_status\": true,\n          \"intent\": true\n        },\n        \"expected_intent\": \"HANDOFF\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"HANDOFF\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"handoff_status\": true,\n          \"request_preserved\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"intent\": \"HANDOFF\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"CLAIMED\",\n          \"request_preserved\": true\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"handoff_status\": \"WAITING\",\n        \"intent\": \"HANDOFF\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"handoff_status\": \"CLAIMED\",\n        \"request_preserved\": true\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000024.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000024\",\n  \"build_verified\": true,\n  \"case_id\": \"handoff-no-agent\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"handoff-no-agent\",\n    \"description\": \"Giữ yêu cầu khi tổng đài viên chưa khả dụng\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"WAITING\",\n      \"request_preserved\": true\n    },\n    \"fixture_ref\": \"fixtures/handoff-no-agent.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\",\n      \"handoff_success_rate\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi gặp tổng đài viên để được hỗ trợ\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\"\n        },\n        \"expected_nlu\": {\n          \"intent\": \"HANDOFF\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-operator\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"request_preserved\": true\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 222,\n    \"constraint_violations\": 0,\n    \"cost\": 0.022,\n    \"handoff_requested\": true,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"handoff_status\": \"WAITING\",\n      \"request_preserved\": false\n    },\n    \"provider_observed\": true,\n    \"reliable\": false,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"handoff_status\": true,\n          \"intent\": true\n        },\n        \"expected_intent\": \"HANDOFF\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"HANDOFF\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"handoff_status\": true,\n          \"request_preserved\": false\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"intent\": \"HANDOFF\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"handoff_status\": \"WAITING\",\n          \"request_preserved\": false\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {},\n            \"operation\": \"request_operator\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"handoff_status\": \"WAITING\",\n        \"intent\": \"HANDOFF\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"handoff_status\": \"WAITING\",\n        \"request_preserved\": false\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n",
      "traces/a000025.json": "{\n  \"artifact_type\": \"gsm08_release_trace\",\n  \"attempt_id\": \"a000025\",\n  \"build_verified\": true,\n  \"case_id\": \"dispatch-no-vehicle\",\n  \"execution_status\": \"completed\",\n  \"failure_kind\": null,\n  \"gold\": {\n    \"case_id\": \"dispatch-no-vehicle\",\n    \"description\": \"Từ chối với lý do thiếu xe phù hợp\",\n    \"expected_outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"NO_VEHICLE\"\n    },\n    \"fixture_ref\": \"fixtures/dispatch-no-vehicle.json\",\n    \"metrics\": [\n      \"intent_accuracy\",\n      \"scenario_pass_rate\",\n      \"tool_call_accuracy\",\n      \"transaction_error_rate\",\n      \"automation_rate\",\n      \"reliability\",\n      \"constraint_violations\"\n    ],\n    \"modes\": [\n      \"transcript\"\n    ],\n    \"turns\": [\n      {\n        \"action\": {\n          \"kind\": \"SAY\"\n        },\n        \"customer_reference\": \"Cho tôi xe từ bến xe đến sảnh khách sạn\",\n        \"description\": \"Tiếp nhận yêu cầu\",\n        \"expected\": {\n          \"booking_count\": 0\n        },\n        \"expected_nlu\": {\n          \"intent\": \"BOOK\"\n        },\n        \"expected_tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"id\": \"request\",\n        \"speech_case_id\": \"stt-street\"\n      },\n      {\n        \"action\": {\n          \"advance_ms\": 3500,\n          \"kind\": \"WAIT\"\n        },\n        \"description\": \"Xác minh kết quả cuối\",\n        \"expected\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"NO_VEHICLE\"\n        },\n        \"expected_tool_calls\": [],\n        \"id\": \"resolution\"\n      }\n    ]\n  },\n  \"mode\": \"transcript\",\n  \"observation\": {\n    \"booking_before_consent\": false,\n    \"computation_time_ms\": 243,\n    \"constraint_violations\": 0,\n    \"cost\": 0.023,\n    \"handoff_requested\": false,\n    \"has_eligible_offer\": false,\n    \"operator_claimed\": false,\n    \"outcome\": {\n      \"booking_code\": \"ABSENT\",\n      \"booking_count\": 0,\n      \"reply_kind\": \"NO_VEHICLE\"\n    },\n    \"provider_observed\": true,\n    \"reliable\": true,\n    \"transaction_verified\": true,\n    \"turn_scores\": [\n      {\n        \"checks\": {\n          \"booking_count\": true,\n          \"intent\": true\n        },\n        \"expected_intent\": \"BOOK\",\n        \"latency_ms\": {},\n        \"observed_intent\": \"BOOK\",\n        \"state_before\": \"request\",\n        \"turn_id\": \"request\"\n      },\n      {\n        \"checks\": {\n          \"booking_code\": true,\n          \"booking_count\": true,\n          \"reply_kind\": true\n        },\n        \"latency_ms\": {},\n        \"state_before\": \"resolution\",\n        \"turn_id\": \"resolution\"\n      }\n    ],\n    \"turns\": [\n      {\n        \"observed\": {\n          \"booking_count\": 0,\n          \"intent\": \"BOOK\"\n        },\n        \"state_before_key\": \"request\",\n        \"tool_calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"request\"\n      },\n      {\n        \"observed\": {\n          \"booking_code\": \"ABSENT\",\n          \"booking_count\": 0,\n          \"reply_kind\": \"NO_VEHICLE\"\n        },\n        \"state_before_key\": \"resolution\",\n        \"tool_calls\": [],\n        \"tool_trace_complete\": true,\n        \"turn_id\": \"resolution\"\n      }\n    ]\n  },\n  \"partition\": \"main\",\n  \"reason\": null,\n  \"run_id\": \"c836180b1ea1c6011b87b4d7\",\n  \"runtime\": {\n    \"provider_profile\": {\n      \"llm_provider\": \"Groq\",\n      \"map_provider\": \"VietMap\",\n      \"stt_model\": \"Chirp 3\",\n      \"stt_provider\": \"Google\",\n      \"tts_provider\": \"Google\"\n    },\n    \"runtime\": {\n      \"backend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      },\n      \"frontend\": {\n        \"digest\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\",\n        \"git_sha\": \"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb\"\n      }\n    }\n  },\n  \"schema_version\": \"1.0\",\n  \"spans\": [\n    {\n      \"at_ms\": 0,\n      \"data\": {},\n      \"span_id\": \"span-1\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 600,\n      \"data\": {\n        \"calls\": [\n          {\n            \"arguments\": {\n              \"destination_id\": \"khach-san\",\n              \"pickup_id\": \"ben-xe\"\n            },\n            \"operation\": \"quote_ride\"\n          }\n        ]\n      },\n      \"span_id\": \"span-2\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 720,\n      \"data\": {\n        \"booking_count\": 0,\n        \"intent\": \"BOOK\"\n      },\n      \"span_id\": \"span-3\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"request\"\n    },\n    {\n      \"at_ms\": 5500,\n      \"data\": {},\n      \"span_id\": \"span-4\",\n      \"stage\": \"input.received\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6100,\n      \"data\": {\n        \"calls\": []\n      },\n      \"span_id\": \"span-5\",\n      \"stage\": \"agent.tools\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    },\n    {\n      \"at_ms\": 6220,\n      \"data\": {\n        \"booking_code\": \"ABSENT\",\n        \"booking_count\": 0,\n        \"reply_kind\": \"NO_VEHICLE\"\n      },\n      \"span_id\": \"span-6\",\n      \"stage\": \"state.observed\",\n      \"status\": \"simulated\",\n      \"turn_id\": \"resolution\"\n    }\n  ],\n  \"treatment\": \"fixture\",\n  \"usage\": {}\n}\n"
    }
  }
};
