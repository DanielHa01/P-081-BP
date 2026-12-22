"""GSM interpretation uses the shared Groq model and reports safe failures."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from types import SimpleNamespace
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch

import requests

from src.agents.gsm_voice_understanding import GsmVoiceUnderstanding
from src.agents.voice_turn_semantics import decode_booking_meaning
from src.gsm.auth import GsmError
from src.services.voice_booking.deepseek import DeepSeekBookingClient

_BOOKING_CONTEXT = {
    "booking_for": "SELF",
    "presented_question": "Bác có muốn đặt chuyến này không?",
    "presented_offer": "Chuyến ô tô từ Ga Hà Nội đến Nội Bài.",
}


def _address(operation="KEEP", **payload):
    return {"operation": operation, "query": None, "number": None, "name": None, "evidence": None, **payload}


def _turn_output(intent="CONTINUE", action="CONTINUE", evidence=None, *, consent=None, vehicle_update=None, **request):
    return {
        **dict.fromkeys(("booking_code", "booking_for", "offer_context_edit")),
        "intent": intent, "action": action, "utterance_evidence": evidence,
        "route_updates": {"pickup": _address(), "dropoff": _address()},
        "booking_consent": {"act": "NONE", "target": None, "evidence": None, **(consent or {})},
        "vehicle_update": {"operation": "KEEP", "category": None, "option_id": None,
                           "evidence": None, **(vehicle_update or {})},
        **request,
    }


class GsmVoiceUnderstandingTests(TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.ledger = Path(directory.name) / "ledger.jsonl"
        self.session = Mock()
        client = SimpleNamespace(
            key="test-key", model="openai/gpt-oss-20b", ledger=self.ledger, session=self.session,
        )
        self.understand = GsmVoiceUnderstanding(client)

    def test_groq_transport_preserves_the_demo_client_import_and_session(self):
        from src.agents.booking_understanding import GroqBookingClient as DemoClient
        from src.services.voice_booking.groq import GroqBookingClient

        self.assertIs(DemoClient, GroqBookingClient)
        with patch.dict(os.environ, {"GROQ_API_KEY": "test-key"}):
            client = GroqBookingClient(session=self.session, ledger=self.ledger, free_tier_confirmed=True)
        self.assertIs(client.session, self.session)
        self.assertEqual(client.ledger, self.ledger)
        client.close()
        self.session.close.assert_called_once_with()

    def test_structured_request_uses_one_attempt_in_existing_ledger(self):
        decision = _turn_output(
            evidence="chọn số hai",
            route_updates={"pickup": _address("SELECT", number=2, evidence="chọn số hai"), "dropoff": _address()},
        )
        response = self.session.post.return_value
        response.status_code = 200
        response.json.return_value = {
            "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(decision)}}],
        }
        stages = []

        @contextmanager
        def span(stage):
            stages.append(stage)
            yield

        with patch("src.agents.gsm_voice_understanding.span", span, create=True):
            observed = self.understand("chọn số hai", {"clarification": "pickup"})
        expected = decision.copy()
        expected["evidence"] = expected.pop("utterance_evidence")
        self.assertEqual(observed, expected)
        self.assertEqual(stages, ["groq.ledger", "groq.request", "groq.parse"])
        payload = self.session.post.call_args.kwargs["json"]
        self.session.post.assert_called_once_with(
            "https://api.groq.com/openai/v1/chat/completions", headers={"Authorization": "Bearer test-key"},
            json=payload, timeout=(2, 3), allow_redirects=False,
        )
        self.assertEqual(payload["model"], "openai/gpt-oss-20b")
        self.assertEqual((payload["temperature"], payload["reasoning_effort"], payload["max_completion_tokens"]), (0, "low", 768))
        self.assertIn("chọn số hai", payload["messages"][1]["content"])
        json_schema = payload["response_format"]["json_schema"]
        self.assertEqual(json_schema["name"], "gsm_voice_turn")
        self.assertTrue(json_schema["strict"])
        self.assertEqual(set(json_schema["schema"]["required"]), set(decision))
        self.assertEqual(json_schema["schema"]["properties"]["utterance_evidence"]["type"], "string")
        self.assertFalse({"pickup", "dropoff", "candidate_number", "vehicle"} & json_schema["schema"]["properties"].keys())
        self.assertEqual(json.loads(self.ledger.read_text())["reserved_requests"], 1)

    def test_deepseek_transport_serves_turn_judge_and_booking_verification(self):
        from src.agents.voice_address_judge import _judge

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}):
            client = DeepSeekBookingClient(session=self.session, ledger=self.ledger)
        understand = GsmVoiceUnderstanding(client)
        response = self.session.post.return_value
        response.status_code = 200

        def completed(result):
            return {"status": "completed", "output": [{"type": "message", "role": "assistant",
                    "content": [{"type": "output_text", "text": json.dumps(result)}]}]}

        response.json.side_effect = [completed(_turn_output(evidence="Ga Hà Nội")),
                                     completed({"pickup": {"status": "ASSESS", "matches": {"pickup-1": "MATCH"}}}),
                                     completed({"decision": "AUTHORIZE"})]
        self.assertEqual(understand("Ga Hà Nội", {})["evidence"], "Ga Hà Nội")
        self.assertEqual(_judge(client, {"endpoints": {"pickup": {"candidates": [{"id": "pickup-1"}]},
                                                      "dropoff": {"candidates": []}}})["pickup"]["ids"], ["pickup-1"])
        self.assertEqual(understand.verify_booking_consent("Đồng ý đặt chuyến", _BOOKING_CONTEXT), "AUTHORIZE")
        self.assertEqual(len(self.ledger.read_text().splitlines()), 3)
        self.assertEqual([call.kwargs["json"].get("max_output_tokens") for call in self.session.post.call_args_list],
                         [None, 768, 320])
        for call, name in zip(self.session.post.call_args_list,
                              ("gsm_voice_turn", "map_candidate_judgment", "gsm_booking_consent_verification"), strict=True):
            self.assertEqual(call.args, ("https://api.deepseek.com/responses",))
            self.assertEqual(call.kwargs["json"]["model"], "deepseek-flash")
            self.assertEqual(call.kwargs["json"]["text"]["format"]["name"], name)

    def test_deepseek_incomplete_output_fails_closed(self):
        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}):
            client = DeepSeekBookingClient(session=self.session, ledger=self.ledger)
        response = self.session.post.return_value
        response.status_code = 200
        response.json.return_value = {"status": "incomplete", "output": [],
                                      "incomplete_details": {"reason": "max_output_tokens"}}
        with patch("src.services.voice_booking.deepseek.timing.instant") as event, self.assertRaises(GsmError) as failed:
            GsmVoiceUnderstanding(client).verify_booking_consent("Đồng ý đặt chuyến", _BOOKING_CONTEXT)
        event.assert_any_call("deepseek.output_token_limit.gsm_booking_consent_verification")
        self.assertEqual(failed.exception.data["code"], "VOICE_BOOKING_VERIFICATION_UNAVAILABLE")

    def test_deepseek_parallel_workers_reuse_distinct_owned_sessions(self):
        workers = (Mock(), Mock())
        for session in (self.session, *workers):
            session.post.return_value.status_code = 503
        ready = Barrier(2, timeout=2)
        payload = {"messages": [], "response_format": {"json_schema": {"name": "test", "schema": {}}}}

        with patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test-key"}):
            client = DeepSeekBookingClient(session=self.session, ledger=self.ledger)

        def perform_worker_requests():
            with client.parallel_address_requests():
                ready.wait()
                client.complete(payload)
            with client.parallel_address_requests():
                client.complete(payload)

        with patch("src.services.voice_booking.deepseek.requests.Session", side_effect=workers) as build_session:
            with ThreadPoolExecutor(max_workers=2) as executor:
                tasks = [executor.submit(perform_worker_requests) for _ in workers]
                for task in tasks:
                    task.result()
        client.complete(payload)
        client.close()
        self.assertEqual(build_session.call_count, 2)
        self.session.post.assert_called_once()
        self.session.close.assert_called_once()
        for session in workers:
            self.assertEqual(session.post.call_count, 2)
            session.close.assert_called_once()

    def test_utterance_evidence_must_be_nonempty_even_when_a_nested_field_has_evidence(self):
        response = self.session.post.return_value
        response.status_code = 200
        for evidence in (None, " ", 42):
            with self.subTest(evidence=evidence):
                reply = _turn_output(
                    evidence=evidence,
                    route_updates={"pickup": _address("SET", query="Ga Hà Nội", evidence="ở Ga Hà Nội"),
                                   "dropoff": _address()},
                )
                response.json.return_value = {
                    "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(reply)}}],
                }
                with self.assertRaises(GsmError) as outcome:
                    self.understand("Đón tôi ở Ga Hà Nội", {})
                self.assertEqual(outcome.exception.data["code"], "VOICE_INTERPRETATION_UNAVAILABLE")

    def test_incomplete_groq_output_fails_once_at_adapter_boundary(self):
        response = self.session.post.return_value
        response.status_code = 200
        for missing in ("vehicle_update", "offer_context_edit", "route_updates"):
            with self.subTest(missing=missing):
                reply = _turn_output(evidence="Có")
                del reply[missing]
                response.json.return_value = {
                    "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(reply)}}],
                }
                self.session.post.reset_mock()
                with self.assertRaises(GsmError) as outcome:
                    self.understand("Có", {})
                self.assertEqual(outcome.exception.data["code"], "VOICE_INTERPRETATION_UNAVAILABLE")
                self.assertEqual(self.session.post.call_count, 1)

    def test_duplicate_primary_json_keys_at_any_depth_are_unavailable(self):
        response = self.session.post.return_value
        response.status_code = 200
        body = json.dumps(_turn_output(evidence="Có"))
        for content in (
            body.replace('"action": "CONTINUE"', '"action": "UNCLEAR", "action": "CONTINUE"'),
            body.replace('"pickup": {"operation": "KEEP"', '"pickup": {"operation": "SET", "operation": "KEEP"', 1),
        ):
            with self.subTest(content=content):
                response.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
                with self.assertRaises(GsmError) as outcome:
                    self.understand("Có", {})
                self.assertEqual(outcome.exception.data["code"], "VOICE_INTERPRETATION_UNAVAILABLE")

    def test_timeout_does_not_retry_and_error_omits_provider_detail(self):
        self.session.post.side_effect = requests.Timeout("sample provider detail")
        with self.assertRaises(GsmError) as outcome:
            self.understand("tìm chuyến", {})
        self.assertEqual(outcome.exception.data["code"], "VOICE_INTERPRETATION_UNAVAILABLE")
        self.assertNotIn("sample provider detail", str(outcome.exception.data))
        self.assertEqual(self.session.post.call_count, 1)

    def test_booking_verifier_uses_presented_context_without_primary_label(self):
        response = self.session.post.return_value
        response.status_code = 200
        response.json.return_value = {
            "choices": [{"finish_reason": "stop", "message": {"content": '{"decision":"DENY"}'}}],
            "usage": {"prompt_tokens": 150, "completion_tokens": 10},
        }
        final = "Giá đấy thì tôi thấy được, còn chuyến để tính sau."
        with patch("src.agents.gsm_voice_understanding.instant") as trace:
            self.assertEqual(self.understand.verify_booking_consent(final, _BOOKING_CONTEXT), "DENY")
        payload = self.session.post.call_args.kwargs["json"]
        self.assertEqual(json.loads(payload["messages"][1]["content"]), {"utterance": final, **_BOOKING_CONTEXT})
        self.assertEqual(payload["response_format"]["json_schema"]["name"], "gsm_booking_consent_verification")
        self.assertEqual(payload["max_completion_tokens"], 320)
        self.session.post.assert_called_once()
        self.assertEqual(len(self.ledger.read_text().splitlines()), 1)
        trace.assert_any_call("groq.usage.booking_verification", prompt_tokens=150, completion_tokens=10)

    def test_booking_verifier_malformed_output_and_timeout_are_unavailable(self):
        response = self.session.post.return_value
        response.status_code = 200
        for content in ('{"decision":true}', '{"decision":"DENY","decision":"AUTHORIZE"}'):
            response.json.return_value = {"choices": [{"finish_reason": "stop", "message": {"content": content}}]}
            with self.subTest(content=content):
                with self.assertRaises(GsmError) as malformed:
                    self.understand.verify_booking_consent("Có", _BOOKING_CONTEXT)
                self.assertEqual(malformed.exception.data["code"], "VOICE_BOOKING_VERIFICATION_UNAVAILABLE")
        response.json.return_value = {"choices": [
            {"finish_reason": "stop", "message": {"content": json.dumps({"decision": verdict})}}
            for verdict in ("AUTHORIZE", "DENY")
        ]}
        with self.assertRaises(GsmError):
            self.understand.verify_booking_consent("Có", _BOOKING_CONTEXT)
        self.session.post.side_effect = requests.Timeout("secret")
        with self.assertRaises(GsmError) as timeout:
            self.understand.verify_booking_consent("Có", _BOOKING_CONTEXT)
        self.assertEqual(timeout.exception.data["code"], "VOICE_BOOKING_VERIFICATION_UNAVAILABLE")
        self.assertNotIn("secret", str(timeout.exception.data))
        self.assertEqual(self.session.post.call_count, 4)

    def test_played_route_question_reaches_the_actual_groq_request(self):
        from uuid import uuid4

        from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph
        from tests.test_api.test_voice_booking_graph import Replay

        store = Replay()
        graph = VoiceBookingGraph(self.understand, store, bind_tools=lambda _: store.tool)
        actor, call = uuid4(), uuid4()

        def run(text, decision):
            output = _turn_output(evidence=text, **decision)
            response = self.session.post.return_value
            response.status_code = 200
            response.json.return_value = {
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(output)}}],
            }
            turn = FinalTurn(actor, call, store.epoch, uuid4(), text)
            return turn, graph.run(turn)

        first, route = run("Đặt xe từ Hồ Gươm đến Ga Hà Nội", {
            "intent": "BOOK",
            "route_updates": {
                "pickup": _address("SET", query="Hồ Gươm", evidence="từ Hồ Gươm"),
                "dropoff": _address("SET", query="Ga Hà Nội", evidence="đến Ga Hà Nội"),
            },
        })
        self.assertTrue(graph.playback_finished(first, uuid4(), route.presentation))
        run("Chuẩn cả hai chỗ đấy", dict(intent="CONTINUE", action="CONFIRM"))
        messages = self.session.post.call_args.kwargs["json"]["messages"]
        data = json.loads(messages[1]["content"])
        self.assertEqual(data["utterance"], "Chuẩn cả hai chỗ đấy")
        self.assertEqual(data["conversation"]["waiting_for"], "ROUTE")
        self.assertTrue(route.text.endswith(data["conversation"]["question"]))
        prompt = messages[0]["content"]
        self.assertIn("intent CONTINUE with action CONFIRM", prompt)
        self.assertIn('ROUTE: "Hai địa điểm đều đúng"', prompt)
        self.assertIn('BOOKING: "Hai địa điểm đều đúng" | AFFIRM / ROUTE', prompt)

    def test_fare_uses_the_grounded_vehicle_category_from_the_provider_response(self):
        from uuid import uuid4

        from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph
        from tests.test_api.test_voice_booking_graph import Replay

        store = Replay()
        graph = VoiceBookingGraph(self.understand, store, bind_tools=lambda _: store.tool)
        customer, call = uuid4(), uuid4()
        response = self.session.post.return_value
        response.status_code = 200

        def run(text, output):
            response.json.return_value = {
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(output)}}],
            }
            return graph.run(FinalTurn(customer, call, store.epoch, uuid4(), text))

        decision = _turn_output(
            intent="FARE", evidence="hỏi giá",
            vehicle_update={"operation": "SET", "category": "CAR", "evidence": "ô tô"},
            route_updates={
                "pickup": _address("SET", query="Ga Hà Nội", evidence="từ Ga Hà Nội"),
                "dropoff": _address("SET", query="Hồ Gươm", evidence="đến Hồ Gươm"),
            },
        )
        reply = run("Tôi chỉ muốn hỏi giá ô tô từ Ga Hà Nội đến Hồ Gươm.", decision)
        self.assertIn("Giá tham khảo", reply.text)
        self.assertEqual([vehicle for _, _, vehicle in store.fare_estimates], ["CAR"])

        invalid_decision = _turn_output(
            evidence="Model supplied evidence that the customer did not say.",
            vehicle_update={"operation": "SET", "category": "MOTORBIKE", "evidence": "xe máy"},
        )
        run("Còn giá xe máy thì sao?", invalid_decision)

        followup = _turn_output(intent="FARE", evidence="hỏi giá", route_updates=decision["route_updates"])
        reply = run("Tôi chỉ muốn hỏi giá từ Ga Hà Nội đến Hồ Gươm.", followup)
        self.assertIn("Giá tham khảo", reply.text)
        self.assertEqual(store.fare_estimates[-1][2], "CAR")
        self.assertNotIn("MOTORBIKE", [vehicle for _, _, vehicle in store.fare_estimates])

        switch = _turn_output(
            evidence="giá xe máy",
            consent={"act": "AFFIRM", "target": "FARE", "evidence": "Không có trong lời khách."},
            vehicle_update={"operation": "SET", "category": "MOTORBIKE", "evidence": "xe máy"},
        )
        reply = run("Còn giá xe máy thì sao?", switch)
        self.assertIn("Giá tham khảo", reply.text)
        self.assertEqual(store.fare_estimates[-1][2], "MOTORBIKE")
        self.assertEqual(store.bookings, [])

    def test_screen_readback_and_groq_question_match_for_standalone_yes(self):
        from uuid import uuid4

        from src.agents.voice_booking_graph import FinalTurn, VoiceBookingGraph, VoiceScope
        from tests.test_api.test_voice_booking_graph import Replay

        store = Replay()
        store.route_confirmed = store.quote_active = store.confirmation_active = True
        graph = VoiceBookingGraph(self.understand, store, bind_tools=lambda _: store.tool,
                                  verify_booking_consent=self.understand.verify_booking_consent)
        scope = VoiceScope(uuid4(), uuid4(), store.epoch)
        reply = graph.screen_booking_reply(scope, store.revision, store.confirmation_id)
        self.assertTrue(reply.text.endswith("Bác có muốn đặt chuyến này không?"))
        decision = _turn_output(
            evidence="Có",
            consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": "Có"},
        )
        response = self.session.post.return_value
        response.status_code = 200
        response.json.side_effect = [
            {"choices": [{"finish_reason": "stop", "message": {"content": json.dumps(value)}}]}
            for value in (decision, {"decision": "AUTHORIZE"})
        ]
        self.assertTrue(graph.screen_booking_playback_finished(scope, uuid4(), reply.presentation))
        turn = FinalTurn(scope.customer_id, scope.call_id, store.epoch, uuid4(), "Có")
        graph.run(turn)
        first, verification = self.session.post.call_args_list
        payload = json.loads(first.kwargs["json"]["messages"][1]["content"])
        self.assertEqual(payload["conversation"]["question"], "Bác có muốn đặt chuyến này không?")
        self.assertEqual(payload["conversation"]["waiting_for"], "BOOKING")
        self.assertEqual(payload["utterance"], "Có")
        self.assertEqual(json.loads(verification.kwargs["json"]["messages"][1]["content"]), {
            "utterance": "Có", "booking_for": "SELF", "presented_question": reply.presentation.question,
            "presented_offer": store.confirmation(scope, store.confirmation_id)["spoken_summary"],
        })
        self.assertEqual(len(store.bookings), 1)
        self.assertIsNone(graph.run(turn))
        self.assertEqual(len(store.bookings), 1)

    @skipUnless(os.getenv("GSM_LIVE_CONFIRM_EVAL") == "1", "opt-in synthetic Groq inference")
    def test_live_confirmation_decisions_on_held_out_turns(self):
        from src.agents.booking_understanding import GroqBookingClient
        from src.services.voice_booking.support import ROOT, setting

        usage = Path(setting("GSM_VOICE_USAGE_DIR") or ROOT / ".venv")
        client = GroqBookingClient(ledger=usage / "nlu-trial-usage.jsonl", free_tier_confirmed=True)
        self.addCleanup(client.close)
        interpret = GsmVoiceUnderstanding(client)
        questions = {"ROUTE": "Hai điểm đón và đến này đúng không ạ?", "BOOKING": "Bác có muốn đặt chuyến này không?"}
        cases = [
            ("ROUTE", "Đúng cả hai, không cần đổi gì", "AFFIRM", "ROUTE", {"KEEP"}),
            ("BOOKING", "Hai chỗ bác đọc chính xác đấy", "AFFIRM", "ROUTE", {"KEEP"}),
            ("BOOKING", "Vâng, đặt chuyến này luôn bác nhé", "AFFIRM", "BOOKING_OFFER", {"KEEP", "REFERENCE"}),
            ("BOOKING", "Có", "AFFIRM", "BOOKING_OFFER", {"KEEP"}),
            ("BOOKING", "Đừng đặt chuyến đó", "REJECT", "BOOKING_OFFER", {"KEEP", "REFERENCE"}),
            ("BOOKING", "Không cần đổi gì, đặt chuyến này giúp tôi.", "AFFIRM", "BOOKING_OFFER", {"KEEP", "REFERENCE"}),
            ("BOOKING", "Tạm khoan, nếu đổi được qua xe máy thì tôi mới đặt", "CONDITIONAL", "BOOKING_OFFER", {"SET"}),
        ]
        for stage, text, act, target, vehicle_operations in cases:
            context = dict(intent="BOOK", booking_for="SELF", waiting_for=stage, question=questions[stage],
                           clarification=None, options=[], candidate_choices=[], current_offer=None)
            raw = interpret(text, context)
            self.assertEqual(raw.get("intent"), "CONTINUE", stage)
            if stage == "ROUTE":
                self.assertEqual(raw["action"], "CONFIRM")
            result = decode_booking_meaning(raw, text)
            self.assertIsNotNone(result, text)
            self.assertEqual((result.consent.act, result.consent.target), (act, target), text)
            self.assertIn(result.vehicle.operation, vehicle_operations, text)
            self.assertIn(result.consent.evidence.casefold(), text.casefold())
