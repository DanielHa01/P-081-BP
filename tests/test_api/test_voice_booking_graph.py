"""Transcript replay with backend-shaped results and trusted playback doubles."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from itertools import product
from threading import Barrier, Event
from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4

from src.agents.voice_booking_graph import FinalTurn, Presentation, VoiceBookingGraph, VoiceScope
from src.gsm.auth import GsmError
from src.gsm.vietmap import place_ref
from src.services.voice_booking.gsm_backend import GsmVoiceBackend
from src.services.voice_booking.support import NLU_CALL_REF


def booking_meaning(act="NONE", target=None, evidence=None, *, operation="KEEP", category=None,
                    option_id=None, vehicle_evidence=None, context_edit=None):
    return {
        "booking_consent": {"act": act, "target": target, "evidence": evidence},
        "vehicle_update": {"operation": operation, "category": category, "option_id": option_id,
                           "evidence": vehicle_evidence},
        "offer_context_edit": context_edit,
    }


def address_update(operation="KEEP", *, query=None, number=None, name=None, evidence=None):
    return {"operation": operation, "query": query, "number": number, "name": name, "evidence": evidence}


def place_record(display):
    return {"candidate_id": str(uuid4()), "label": "Autocomplete suggestion",
            "address": {"provider": "VIETMAP", "source": "TEXT_SEARCH", "place_ref": place_ref("fixture:" + display),
                        "location": {"lat": 21.03, "lng": 105.85}, "display_address": display}}


class Replay:
    def __init__(self):
        self.revision = 0
        self.epoch = 0
        self.voice_mode = "MOCK"
        self.candidates = {"pickup": None, "dropoff": None}
        self.unmatched_queries = set()
        self.selected_draft = {}
        self.selections = []
        self.route_confirmed = False
        self.booking_for = "SELF"
        self.quote_id, self.option_id, self.confirmation_id = (str(uuid4()) for _ in range(3))
        self.selected_option_id = self.option_id
        self.vehicle_category = "MOTORBIKE"
        self.extra_options = []
        self.quote_active = False
        self.confirmation_active = False
        self.receipts = []
        self.bookings = []
        self.commands = []
        self.manual_grants = []
        self.fare_searches = []
        self.fare_estimates = []
        self.booking_history = [{"booking_id": str(uuid4()), "booking_code": "DEMO-17"}]

    def tool(self, name, args):
        self.commands.append((name, args))
        if name == "read_call":
            return {
                "status": "ACTIVE",
                "voice_mode": self.voice_mode,
                "audio_epoch": self.epoch,
                "context_revision": self.revision,
                "state_snapshot": {
                    "booking_for": self.booking_for,
                    "candidate_sets": self.candidates,
                    "route": {"confirmed": self.route_confirmed, **self.selected_draft},
                    "current_quote_id": self.quote_id if self.quote_active else None,
                    "current_confirmation_request_id": self.confirmation_id if self.confirmation_active else None,
                    "current_booking_id": "existing" if self.bookings else None,
                },
            }
        if name in {"search_address", "quote_ride", "prepare_summary", "request_operator", "rebook_ride",
                    "set_booking_for"}:
            assert args["expected_context_revision"] == self.revision
        if name == "set_booking_for":
            if self.booking_for != args["booking_for"]:
                self.booking_for = args["booking_for"]
                self.revision += 1
                self.candidates = dict.fromkeys(("pickup", "dropoff"))
                self.selected_draft.clear()
                self.route_confirmed = self.quote_active = self.confirmation_active = False
            return {"data": {"context_revision": self.revision}}
        if name == "search_address":
            place = {"candidate_id": str(uuid4()), "label": args["query"]}
            matches = [] if args["query"] in self.unmatched_queries else [place]
            self.candidates[args["slot"].lower()] = {"candidates": matches}
            self.revision += 1
            self.route_confirmed = self.quote_active = self.confirmation_active = False
            return {"data": {"context_revision": self.revision, "candidates": matches}}
        if name == "quote_ride":
            assert self.route_confirmed
            self.quote_active = True
            return {"data": self.quote(None, self.quote_id)}
        if name == "prepare_summary":
            if self.confirmation_active:
                self.confirmation_id = str(uuid4())
            self.confirmation_active = True
            self.selected_option_id = args["selected_option_id"]
            confirmation = self.confirmation(None, self.confirmation_id)
            confirmation.pop("spoken_summary")
            return {"data": confirmation}
        if name == "lookup_bookings":
            return {"items": self.booking_history if args["booking_code"] in (None, "DEMO-17") else []}
        if name == "rebook_ride":
            assert args["booking_id"] == self.booking_history[0]["booking_id"]
            self.revision += 1
            self.candidates = {
                slot: {"candidates": [{"candidate_id": str(uuid4()), "label": place}]}
                for slot, place in (("pickup", "Hồ Gươm"), ("dropoff", "Ga Hà Nội"))
            }
            return {"data": {"context_revision": self.revision}}
        if name == "request_operator":
            return {"data": {"handoff_request_id": str(uuid4())}}
        raise AssertionError(name)

    def reset_draft(self, _turn, revision):
        assert revision == self.revision
        assert not self.bookings
        self.revision += 1
        self.candidates = dict.fromkeys(("pickup", "dropoff"))
        self.selected_draft.clear()
        self.route_confirmed = self.quote_active = self.confirmation_active = False
        return self.revision

    def store_address_candidates(self, _turn, revision, updates, *, booking_for=None, selections=None,
                                 confirmation_id=None, require_no_confirmation=False):
        assert revision == self.revision
        if require_no_confirmation and self.confirmation_active:
            raise GsmError(409, "STALE_CONTEXT", "Fixture offer changed")
        if confirmation_id is not None:
            assert self.confirmation_active and confirmation_id == self.confirmation_id
        if booking_for and booking_for != self.booking_for:
            self.booking_for = booking_for
            self.candidates = dict.fromkeys(("pickup", "dropoff"))
            self.revision += 1
        for slot, addresses in updates.items():
            self.candidates[slot] = {"candidates": [
                {"candidate_id": str(uuid4()), "label": address["display_address"], "address": address}
                for address in addresses
            ]}
            self.revision += 1
        if selections:
            for slot, candidate_id in selections.items():
                candidate = next(item for item in self.candidates[slot]["candidates"] if item["candidate_id"] == candidate_id)
                self.selected_draft[slot] = candidate["address"]
            self.revision += 1
        self.route_confirmed = self.quote_active = self.confirmation_active = False
        return self.revision

    def select_address_candidates(self, _turn, revision, choices):
        assert revision == self.revision
        self.selections.append(dict(choices))
        for slot, candidate_id in choices.items():
            candidate = next(item for item in self.candidates[slot]["candidates"] if item["candidate_id"] == candidate_id)
            self.candidates[slot] = {**self.candidates[slot], "candidates": [candidate]}
            self.selected_draft[slot] = candidate.get("address", candidate["label"])
            self.revision += 1
        self.route_confirmed = self.quote_active = self.confirmation_active = False
        return self.revision

    def quote(self, _turn, quote_id):
        assert quote_id == self.quote_id
        return {"quote_id": quote_id, "status": "READY", "options": [
            {"option_id": self.option_id, "service_name": "Ô tô" if self.vehicle_category == "CAR" else "Xe máy",
             "vehicle_category": self.vehicle_category,
             "fare_vnd": 29000, "eta_s": 240, "fare_basis": "PROJECT_DEMO"},
            *self.extra_options,
        ]}

    def fare_candidates(self, _turn, revision, query):
        assert revision == self.revision
        self.fare_searches.append(query)
        return [] if query in self.unmatched_queries else [
            {"candidate_id": str(uuid4()), "label": query, "address": {"display_address": query}},
        ]

    def fare_estimate(self, _turn, revision, pickup, dropoff, vehicle):
        assert revision == self.revision
        self.fare_estimates.append((pickup, dropoff, vehicle))
        return self.quote(None, self.quote_id)["options"]

    def confirmation(self, _turn, confirmation_id):
        assert confirmation_id == self.confirmation_id
        option = next(item for item in self.quote(None, self.quote_id)["options"]
                      if item["option_id"] == self.selected_option_id)
        return {"confirmation_request_id": confirmation_id, "status": "PENDING", "summary_hash": "hash",
                "quote_id": self.quote_id, "context_revision": self.revision,
                "summary_text": "Hồ Gươm → Ga Hà Nội | Xe máy (MOTORBIKE) | 29,000 VND (PROJECT_DEMO)",
                "spoken_summary": (f"{option['service_name']} đón tại Hồ Gươm và đến Ga Hà Nội. "
                                   "Giá dự kiến hai mươi chín nghìn đồng.")}

    def screen_booking_confirmation(self, scope, revision, confirmation_id):
        if not (self.confirmation_active and self.quote_active and self.revision == revision
                and self.epoch == scope.audio_epoch and self.confirmation_id == confirmation_id):
            raise GsmError(409, "CONSENT_PROOF_REQUIRED", "Stale screen confirmation.")
        return self.confirmation(scope, confirmation_id)

    def present(self, turn, response_id, presentation):
        assert presentation.revision == self.revision and turn.audio_epoch == self.epoch
        if presentation.binding["purpose"] == "BOOKING":
            self.screen_booking_confirmation(
                turn, presentation.revision, presentation.binding["confirmation_request_id"],
            )
        receipt = uuid4()
        self.receipts.append((receipt, response_id, presentation))
        return receipt

    def allow_manual(self, turn, revision):
        assert self.revision == revision
        self.manual_grants.append(turn.call_id)

    def confirm(self, turn, presentation, receipt):
        assert receipt == self.receipts[-1][0]
        assert turn.audio_epoch == self.epoch and presentation.revision == self.revision
        if presentation.binding["purpose"] == "ROUTE":
            for slot in ("pickup", "dropoff"):
                assert any(
                    candidate["candidate_id"] == presentation.binding[f"{slot}_candidate_id"]
                    for candidate in self.candidates[slot]["candidates"]
                )
            self.route_confirmed = True
            self.revision += 1
        else:
            assert presentation.binding["confirmation_request_id"] == self.confirmation_id
            self.bookings.append("REAL-BACKEND-CODE")
            return {"booking_code": self.bookings[-1], "status": "CONFIRMED"}
        return {}

    def decline_booking(self, turn, revision, confirmation_id, summary_hash):
        assert turn.audio_epoch == self.epoch and revision == self.revision
        assert confirmation_id == self.confirmation_id and summary_hash == "hash" and self.confirmation_active
        self.confirmation_active = False
        return None


class VoiceBookingGraphTests(TestCase):
    def setUp(self):
        self.backend = Replay()
        self.call = uuid4()
        self.customer = uuid4()
        self.outputs = {}
        self.nlu_count = 0
        self.graph = self.make_graph()

    def make_graph(self):
        return VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _turn: self.backend.tool,
            verify_booking_consent=lambda _text, _booking_for: "AUTHORIZE",
        )

    def interpret(self, text, context):
        self.nlu_count += 1
        raw = self.outputs[text]
        if "booking_consent" in raw or "vehicle_update" in raw:
            return raw
        # Existing fixture shorthand supplies the structured fields expected of the fake NLU.
        booking_action = {"CONFIRM": "AFFIRM", "REJECT": "REJECT"}.get(raw.get("action"))
        if context["waiting_for"] != "BOOKING":
            booking_action = None
        category = raw.get("vehicle") if raw.get("intent") != "FARE" and context["intent"] != "FARE" else None
        return {
            **raw,
            "booking_consent": {"act": booking_action or "NONE", "target": "BOOKING_OFFER" if booking_action else None,
                                "evidence": text if booking_action else None},
            "vehicle_update": {"operation": "SET" if category else "KEEP", "category": category, "option_id": None,
                               "evidence": text if category else None},
        }

    def send(self, transcript, **decision):
        self.outputs[transcript] = {"evidence": transcript, **decision}
        turn = FinalTurn(self.customer, self.call, self.backend.epoch, uuid4(), transcript)
        return turn, self.graph.run(turn)

    def play(self, turn, reply):
        self.assertTrue(self.graph.playback_finished(turn, uuid4(), reply.presentation))

    def screen_booking(self):
        self.backend.route_confirmed = self.backend.quote_active = self.backend.confirmation_active = True
        scope = VoiceScope(self.customer, self.call, self.backend.epoch)
        reply = self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id)
        return scope, reply

    def _send_parallel_route(self, lookup, *, pickup="Ga Hà Nội", dropoff="Hồ Gươm"):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
            address_lookup=lookup, parallel_address_lookup=lookup,
        )
        return self.send(
            f"Đón ở {pickup}, đến {dropoff}", intent="BOOK", action="CONTINUE",
            route_updates={
                "pickup": address_update("SET", query=pickup, evidence=f"Đón ở {pickup}"),
                "dropoff": address_update("SET", query=dropoff, evidence=f"đến {dropoff}"),
            },
        )

    def test_independent_address_results_join_before_role_bound_state_update(self):
        started = Barrier(2, timeout=2)
        dropoff_finished = Event()
        refs = {}

        def lookup(_text, slot, query):
            refs[slot] = NLU_CALL_REF.get()
            started.wait()
            if slot == "pickup":
                self.assertTrue(dropoff_finished.wait(2))
            else:
                dropoff_finished.set()
            self.assertEqual(self.backend.revision, 0)
            return [place_record(query)["address"]], None

        self._send_parallel_route(lookup)
        self.assertEqual(len(set(refs.values())), 1)
        self.assertIsNotNone(refs["pickup"])
        self.assertEqual(self.backend.candidates["pickup"]["candidates"][0]["label"], "Ga Hà Nội")
        self.assertEqual(self.backend.candidates["dropoff"]["candidates"][0]["label"], "Hồ Gươm")
        self.assertFalse(self.backend.bookings)

    def test_parallel_address_miss_keeps_verified_companion_for_clarification(self):
        started = Barrier(2, timeout=2)

        def lookup(_text, slot, query):
            started.wait()
            return ([place_record(query)["address"]], None) if slot == "pickup" else ([], None)

        turn, reply = self._send_parallel_route(lookup)
        self.assertEqual(reply.clarification, "dropoff")
        self.assertEqual(self.graph._call_for(turn).address_proposal.companion[:2], ("pickup", "Ga Hà Nội"))
        self.assertEqual(self.backend.revision, 0)

    def test_parallel_provider_failure_leaves_batch_uncommitted(self):
        started = Barrier(2, timeout=2)

        def lookup(_text, slot, query):
            started.wait()
            if slot == "dropoff":
                raise GsmError(503, "PROVIDER_TIMEOUT", "Fixture provider timeout.")
            return [place_record(query)["address"]], None

        _, reply = self._send_parallel_route(lookup)
        self.assertIn("chưa tra được bản đồ", reply.text)
        self.assertEqual(self.backend.candidates, dict.fromkeys(("pickup", "dropoff")))
        self.assertFalse(self.backend.bookings)

    def test_parallel_results_discarded_after_screen_revision_or_audio_epoch_change(self):
        for changed in ("epoch", "revision"):
            with self.subTest(changed=changed):
                self.setUp()
                started = Barrier(2, timeout=2)

                def lookup(_text, slot, query):
                    started.wait()
                    if slot == "dropoff":
                        setattr(self.backend, changed, 1)
                        return [], None
                    return [place_record(query)["address"]], None

                turn, reply = self._send_parallel_route(lookup)
                self.assertIsNone(reply.presentation)
                self.assertIsNone(self.graph._call_for(turn).address_proposal)
                self.assertEqual(self.backend.candidates, dict.fromkeys(("pickup", "dropoff")))
                self.assertFalse(self.backend.bookings)

    def test_relative_address_uses_sequential_lookup(self):
        for dropoff, expected in (
            ("quán cà phê gần đó", ["pickup", "dropoff"]),
            ("quán cà phê đối diện", ["pickup", "dropoff"]),
            ("cùng tòa nhà", ["pickup", "dropoff"]),
            ("quán bên cạnh", ["pickup", "dropoff"]),
            ("kế bên", ["pickup", "dropoff"]),
            ("cổng 2 Ga Hà Nội", ["dropoff"]),
        ):
            with self.subTest(dropoff=dropoff):
                self.setUp()
                slots = []

                def lookup(_text, slot, query):
                    slots.append(slot)
                    return [place_record(query)["address"]], None

                with patch("src.agents.voice_booking_graph._ADDRESS_WORKERS.submit", side_effect=AssertionError):
                    self._send_parallel_route(lookup, dropoff=dropoff)
                self.assertEqual(slots, expected)

    def test_vietmap_fallback_waits_for_played_selection_then_applies_both_slots(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _turn: self.backend.tool,
            address_lookup=lambda _text, slot, _query: (
                ([{"display_address": "Điểm đón đã tra"}], None) if slot == "pickup"
                else ([], {"display_address": "Vị trí xuống xe khác"})
            ),
        )
        first, proposed = self.send(
            "Đặt hộ, đón ở Ga Hà Nội, đến cổng 1 Bệnh viện Bạch Mai", intent="BOOK", action="CONTINUE",
            booking_for="OTHER",
            route_updates={
                "pickup": address_update("SET", query="Ga Hà Nội", evidence="đón ở Ga Hà Nội"),
                "dropoff": address_update("SET", query="cổng 1 Bệnh viện Bạch Mai",
                                          evidence="đến cổng 1 Bệnh viện Bạch Mai"),
            },
        )
        self.assertIn("Vị trí xuống xe khác", proposed.text)
        self.assertEqual(self.backend.revision, 0)
        unplayed, repeated = self.send("Chọn điểm này")
        self.assertEqual(repeated.text, proposed.text)
        self.assertEqual(self.backend.revision, 0)
        self.assertFalse(self.graph.playback_finished(first, uuid4(), proposed.presentation))
        self.play(unplayed, repeated)
        played = repeated.presentation
        vague, repeated = self.send("Ok")
        self.assertEqual(repeated.text, proposed.text)
        self.assertIs(repeated.presentation, played)
        self.assertEqual(self.backend.revision, 0)
        self.play(vague, repeated)
        before_recall = self.nlu_count
        turn, recalled = self.send("Đọc lại")
        self.assertEqual(self.nlu_count, before_recall)
        self.assertEqual(recalled.text, proposed.text)
        self.play(turn, recalled)
        turn, recalled = self.send("Em vừa đề xuất địa chỉ nào nhỉ?", intent="CONTINUE", action="RECALL_CHOICES")
        self.assertEqual(recalled.text, proposed.text)
        # A response to a replayed question still needs that playback to finish.
        turn, waiting = self.send("Có ạ")
        self.assertEqual(waiting.text, proposed.text)
        self.assertEqual(self.backend.revision, 0)
        self.play(turn, waiting)
        turn, waiting = self.send("Có?")
        self.assertIn("chọn điểm này", waiting.text)
        self.assertEqual(self.backend.revision, 0)
        self.play(turn, waiting)
        _, route = self.send("Dạ có ạ")
        self.assertIn("Vị trí xuống xe khác", route.text)
        self.assertEqual(self.backend.revision, 3)
        self.assertEqual(self.backend.booking_for, "OTHER")
        self.assertFalse(self.backend.bookings)

    def test_alternative_selection_uses_nlu_and_only_the_played_proposal(self):
        self.backend.voice_mode = "LIVE"
        contexts = []

        def interpret(text, context):
            contexts.append(context)
            return self.interpret(text, context)

        self.graph = VoiceBookingGraph(
            interpret, self.backend, bind_tools=lambda _: self.backend.tool,
            address_lookup=lambda _text, _slot, _query: ([], {"display_address": "Gigamall"}),
        )
        _, proposal = self.send(
            "Đón ở Giga Mall Thủ Đức", intent="BOOK", action="CONTINUE",
            route_updates={"pickup": address_update("SET", query="Giga Mall Thủ Đức",
                                                    evidence="Đón ở Giga Mall Thủ Đức"),
                           "dropoff": address_update()},
        )
        for played, text, action, pickup, accepted in (
            (False, "Đúng rồi, chính nó.", "ACCEPT_ADDRESS_PROPOSAL", address_update(), False),
            (True, "Chỗ nào cơ?", "UNCLEAR", address_update("UNCLEAR", evidence="Chỗ nào cơ?"), False),
            (True, "Có, nhưng đón ở Vincom.", "ACCEPT_ADDRESS_PROPOSAL",
             address_update("SET", query="Vincom", evidence="đón ở Vincom"), False),
            (True, "Có, chọn nó đi.", "ACCEPT_ADDRESS_PROPOSAL", address_update(), True),
        ):
            turn, proposal = self.send(
                text, intent="CONTINUE", action=action,
                route_updates={"pickup": pickup, "dropoff": address_update()},
            )
            self.assertEqual(contexts[-1]["waiting_for"], "ADDRESS_PROPOSAL")
            self.assertEqual(contexts[-1]["address_proposal"],
                             {"role": "pickup", "label": "Gigamall", "played": played})
            self.assertIn("Gigamall", contexts[-1]["question"])
            if not accepted:
                self.assertEqual(self.backend.revision, 0)
                self.play(turn, proposal)

        self.assertGreater(self.backend.revision, 0)
        self.assertIn("Gigamall", self.backend.candidates["pickup"]["candidates"][0]["label"])
        self.assertFalse(self.backend.bookings)

    def test_played_alternative_recall_survives_unclear_or_unavailable_understanding(self):
        for failure in ("unclear", "unavailable"):
            with self.subTest(failure=failure):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                pickup, gate, alternative = "Chợ Bến Thành", "cổng số 3 Ga Sài Gòn", "cổng chính Ga Sài Gòn"
                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                    address_lookup=lambda _, role, query: (([{"display_address": query}], None) if role == "pickup"
                                                           else ([], {"display_address": alternative})))
                text = f"Đón tôi ở {pickup}, đến {gate}"
                turn, offered = self.send(text, intent="BOOK", route_updates={
                    "pickup": address_update("SET", query=pickup, evidence=text),
                    "dropoff": address_update("SET", query=gate, evidence=text),
                })
                self.play(turn, offered)
                text = "Em vừa đề xuất chỗ nào? Đọc lại nhé."
                with self.unreliable_understanding(failure):
                    turn, repeated = self.send(text, intent="CONTINUE", action="UNCLEAR", route_updates={
                        "pickup": address_update(), "dropoff": address_update("UNCLEAR", evidence=text),
                    })
                self.assertIs(repeated.presentation, offered.presentation)
                self.assertIn(alternative, repeated.text)
                self.assertEqual(self.backend.revision, 0)
                self.play(turn, repeated)
                _, route = self.send("Dạ, chọn điểm này.")
                self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
                self.assertIn(f"Đón tại {pickup}, đến {alternative}", route.text)
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def unreliable_understanding(self, failure):
        if failure == "unavailable":
            error = GsmError(503, "VOICE_INTERPRETATION_UNAVAILABLE", "Fixture")
            return patch.object(self.graph, "_interpret", side_effect=error)
        return patch.object(self.graph, "_interpret", wraps=self.interpret)

    def test_explicit_replacement_after_declined_gate_uses_its_own_map_query(self):
        for new_pickup in (None, "Chợ Bến Thành", "Nhà thờ Đức Bà"):
            with self.subTest(new_pickup=new_pickup):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                queries = []
                gate, original, destination = "cổng số 3 Ga Sài Gòn", "Chợ Bến Thành", "Dinh Độc Lập"

                def lookup(_text, role, query):
                    queries.append((role, query))
                    if query == gate:
                        return [], {"display_address": "cổng chính Ga Sài Gòn"}
                    if query in {original, new_pickup, destination}:
                        return [{"display_address": query}], None
                    return [], None

                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               address_lookup=lookup)
                first = f"Đón tôi ở {original}, đưa đến {gate}."
                turn, offer = self.send(first, intent="BOOK", route_updates={
                    "pickup": address_update("SET", query=original, evidence=first),
                    "dropoff": address_update("SET", query=gate, evidence=first),
                })
                self.play(turn, offer)
                _, landmark = self.send("Không chọn điểm này.", action="REJECT")
                self.assertIn("mốc gần điểm đến", landmark.text)
                self.assertEqual(self.backend.revision, 0)
                queries.clear()
                text = f"Đổi điểm đến sang {destination}" + (f", đón tôi tại {new_pickup}." if new_pickup else ".")
                with patch.object(self.backend, "store_address_candidates", wraps=self.backend.store_address_candidates) as store:
                    _, route = self.send(text, intent="BOOK", route_updates={
                        "pickup": address_update("SET", query=new_pickup, evidence=text) if new_pickup else address_update(),
                        "dropoff": address_update("SET", query=destination, evidence=text),
                    })
                self.assertEqual(queries, ([("pickup", new_pickup)] if new_pickup else []) + [("dropoff", destination)])
                store.assert_called_once()
                self.assertIn(f"Đón tại {new_pickup or original}, đến {destination}", route.text)
                self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
                self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_vietmap_failed_edit_preserves_route_and_quote_but_withdraws_offer(self):
        self.backend.voice_mode = "LIVE"
        self.backend.route_confirmed = self.backend.quote_active = True
        self.backend.candidates["pickup"] = {"candidates": [{"candidate_id": str(uuid4()), "label": "Ga Hà Nội"}]}
        self.backend.candidates["dropoff"] = {"candidates": [{"candidate_id": str(uuid4()), "label": "Hồ Gươm"}]}
        original_pickup = self.backend.candidates["pickup"]
        text = "Đổi điểm đến sang cổng 1 Bệnh viện Bạch Mai"

        def lookup(_text, _role, _query):
            self.assertFalse(self.backend.confirmation_active)
            if unavailable:
                raise GsmError(503, "PROVIDER_UNAVAILABLE", "Map unavailable")
            return [], {"display_address": "Điểm xuống xe khác"}

        for unavailable in (True, False):
            self.backend.confirmation_active = True
            self.backend.confirmation_id = str(uuid4())
            self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _turn: self.backend.tool,
                                           address_lookup=lookup)
            turn, reply = self.send(
                text, intent="BOOK", action="CONTINUE", **booking_meaning(context_edit=text),
                route_updates={"pickup": address_update(), "dropoff": address_update(
                    "SET", query="cổng 1 Bệnh viện Bạch Mai", evidence=text,
                )},
            )
            self.assertEqual(self.backend.revision, 0)
            self.assertTrue(self.backend.route_confirmed and self.backend.quote_active)
            self.assertFalse(self.backend.confirmation_active)
            if unavailable:
                self.assertIsNone(reply.presentation)
                continue
            self.play(turn, reply)
            self.graph._call_for(turn).preferred_vehicle = "MOTORBIKE"
            unclear, waiting = self.send(
                "Đồng ý ạ bác tài", intent="CONTINUE", action="CONTINUE", **booking_meaning(),
                route_updates={"pickup": address_update(), "dropoff": address_update()},
            )
            self.assertEqual(waiting.text, reply.text)
            self.assertEqual(self.backend.revision, 0)
            self.assertFalse(self.backend.bookings)
            self.play(unclear, waiting)
            _, refused = self.send("Ok, không chọn điểm này nhé")
            self.assertEqual(refused.text, "Bác cho em xin tên đường hoặc một mốc gần điểm đến được không ạ?")
            self.assertEqual(self.backend.revision, 0)
            self.assertFalse(self.backend.confirmation_active)
            _, repeated = self.send(text, **{key: value for key, value in self.outputs[text].items() if key != "evidence"})
            self.assertIsNone(repeated.presentation)
            self.assertNotIn("Điểm xuống xe khác", repeated.text)
            self.assertEqual(self.backend.revision, 0)
            self.assertIs(self.backend.candidates["pickup"], original_pickup)
            self.assertFalse(self.backend.confirmation_active)
            self.assertFalse(self.backend.bookings)

    def test_failed_dropoff_lookup_can_retry_played_choices_by_number(self):
        self.backend.voice_mode = "LIVE"
        pickup = {"display_address": "Điểm đón GPS", "source": "DEVICE_LOCATION"}
        self.backend.selected_draft["pickup"] = pickup
        self.backend.candidates["pickup"] = {"expires_at": "2099-01-01T00:00:00+00:00", "candidates": [
            {"candidate_id": str(uuid4()), "label": pickup["display_address"], "address": pickup}
        ]}
        choices = [{"display_address": label} for label in ("Địa danh A đường Đông", "Địa danh A đường Tây")]
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _turn: self.backend.tool,
            address_lookup=lambda _text, _slot, query: (choices if query == "Địa danh A" else [], None),
        )

        def search(text, query):
            return self.send(text, intent="BOOK", action="CONTINUE", route_updates={
                "pickup": address_update(), "dropoff": address_update("SET", query=query, evidence=text),
            })

        first, listed = search("Đến Địa danh A", "Địa danh A")
        self.play(first, listed)
        original = self.backend.candidates["dropoff"]["candidates"][0]["candidate_id"]
        turn, repeated = search("Xóm 1", "Xóm 1")
        self.assertEqual(repeated.presentation.binding["purpose"], "CANDIDATE_LIST")
        self.assertIn(choices[0]["display_address"], repeated.text)
        self.assertNotIn("dropoff", self.backend.selected_draft)
        self.play(turn, repeated)
        _, route = self.send("Số 1.", intent="CONTINUE", action="UNCLEAR", route_updates={
            "pickup": address_update(), "dropoff": address_update("SET", query="Số 1", evidence="Số 1."),
        })
        self.assertEqual(route.presentation.binding["dropoff_candidate_id"], original)
        self.assertEqual(self.backend.selected_draft, {"pickup": pickup, "dropoff": choices[0]})
        self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_vietmap_repeated_empty_lookup_offers_manual_without_clearing_route(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _turn: self.backend.tool,
                                       address_lookup=lambda *_: ([], None))
        speech = "Đón ở Ga Hà Nội"
        update = address_update("SET", query="Ga Hà Nội", evidence=speech)
        for attempt in range(3):
            _, reply = self.send(speech, intent="BOOK", action="CONTINUE",
                                 route_updates={"pickup": update, "dropoff": address_update()})
            self.assertEqual("nhập tay" in reply.text, attempt == 2)
            self.assertEqual(self.backend.revision, 0)
        self.assertEqual(self.backend.manual_grants, [self.call])

    def test_vietmap_recovery_preserves_rider_from_played_route_proposal(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _turn: self.backend.tool,
            address_lookup=lambda _text, slot, query: (
                ([{"display_address": query}], None) if slot == "pickup"
                else ([], {"display_address": "Điểm xuống xe khác"})
            ),
        )
        turn, route_proposal = self.send(
            "Đặt hộ, hình như từ Công viên Thống Nhất đến Bưu điện Hà Nội.", intent="BOOK", action="CONTINUE",
            booking_for="OTHER", pickup="Công viên Thống Nhất", dropoff="Bưu điện Hà Nội",
        )
        self.assertEqual(route_proposal.presentation.binding["purpose"], "ROUTE_SLOTS")
        self.play(turn, route_proposal)
        answer, fallback = self.send("Đúng rồi", action="CONFIRM")
        self.assertEqual(fallback.presentation.binding["purpose"], "ADDRESS_RECOVERY")
        self.assertEqual(self.backend.booking_for, "SELF")
        self.play(answer, fallback)
        self.send("Chọn điểm này")
        self.assertEqual(self.backend.booking_for, "OTHER")
        self.assertEqual(self.backend.revision, 3)

    def test_screen_summary_needs_exact_playback_then_a_real_affirmative_turn(self):
        scope, reply = self.screen_booking()
        self.assertEqual(self.nlu_count, 0)
        confirmation = self.backend.confirmation(scope, self.backend.confirmation_id)
        self.assertIn(confirmation["spoken_summary"], reply.text)
        self.assertNotIn(confirmation["summary_text"], reply.text)
        self.assertTrue(reply.text.endswith("Bác có muốn đặt chuyến này không?"))
        self.assertEqual(reply.presentation.binding["summary_hash"], confirmation["summary_hash"])
        self.assertEqual(self.backend.receipts, [])
        self.assertEqual(self.backend.bookings, [])
        self.assertFalse(self.graph.screen_booking_playback_finished(
            scope, uuid4(), Presentation(reply.presentation.revision, reply.presentation.binding),
        ))
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), reply.presentation))
        self.assertFalse(self.graph.screen_booking_playback_finished(scope, uuid4(), reply.presentation))
        self.assertEqual(self.backend.bookings, [])
        self.assertEqual(len(self.backend.receipts), 1)
        _, booked = self.send("Dạ có ạ", action="CONFIRM")
        self.assertIn("Mã chuyến đang hiện trên màn hình", booked.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_v2_vehicle_reference_keeps_the_played_booking_offer(self):
        for use_option_id in (False, True):
            with self.subTest(use_option_id=use_option_id):
                self.backend = Replay()
                self.backend.vehicle_category = "CAR"
                self.graph = self.make_graph()
                scope, readback = self.screen_booking()
                option = self.backend.quote(None, self.backend.quote_id)["options"][0]
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), readback.presentation))
                receipt = self.backend.receipts[-1][0]
                transcript = "Ok, đặt cho tôi chuyến này"
                with patch.object(self.backend, "confirm", wraps=self.backend.confirm) as confirm:
                    turn, reply = self.send(
                        transcript, intent="BOOK", action="REJECT", vehicle="MOTORBIKE",
                        evidence=None if use_option_id else transcript,
                        booking_consent={"act": "AFFIRM", "target": "BOOKING_OFFER", "evidence": transcript},
                        vehicle_update={
                            "operation": "REFERENCE", "evidence": "chuyến này",
                            "category": None if use_option_id else option["vehicle_category"],
                            "option_id": option["option_id"] if use_option_id else None,
                        },
                    )
                    self.assertIn("Mã chuyến đang hiện trên màn hình", reply.text)
                    self.assertIsNone(self.graph.run(turn))
                confirm.assert_called_once_with(turn, readback.presentation, receipt)
                self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])
                self.assertNotIn("prepare_summary", [name for name, _ in self.backend.commands])
                self.assertEqual(self.backend.selected_option_id, option["option_id"])

    def test_booking_meaning_fails_closed_with_current_playback(self):
        wording = "Có, đặt chuyến này."
        wrong_option = str(uuid4())
        cases = {
            "route only": booking_meaning("AFFIRM", "ROUTE", "Có"),
            "fare only": booking_meaning("AFFIRM", "FARE", "Có"),
            "vehicle only": booking_meaning("AFFIRM", "VEHICLE", "Có"),
            "conditional": booking_meaning("CONDITIONAL", "BOOKING_OFFER", wording),
            "missing arm": {"booking_consent": booking_meaning("AFFIRM", "BOOKING_OFFER", wording)["booking_consent"]},
            "invalid evidence": booking_meaning("AFFIRM", "BOOKING_OFFER", "unspoken"),
            "stale option": booking_meaning("AFFIRM", "BOOKING_OFFER", wording, operation="REFERENCE",
                                            option_id=wrong_option, vehicle_evidence="chuyến này"),
        }
        for label, decision in cases.items():
            with self.subTest(case=label):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                with patch.object(self.backend, "confirm", wraps=self.backend.confirm) as confirm:
                    _, reply = self.send(wording, action="CONFIRM", **decision)
                confirm.assert_not_called()
                self.assertEqual(reply.presentation.binding, offer.presentation.binding)
                self.assertEqual(self.backend.bookings, [])
                self.assertNotIn("prepare_summary", [name for name, _ in self.backend.commands])

    def test_booking_affirmation_ignores_unrequested_legacy_context_edits(self):
        scope, readback = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), readback.presentation))
        receipt = self.backend.receipts[-1][0]
        wording = "Ok, đặt cho tôi chuyến này"
        with patch.object(self.backend, "confirm", wraps=self.backend.confirm) as confirm:
            turn, reply = self.send(wording, intent="BOOK", action="REJECT", pickup="invented place", dropoff=[],
                                    booking_for="UNKNOWN", candidate_number="2", **booking_meaning(
                                        "AFFIRM", "BOOKING_OFFER", wording, operation="REFERENCE",
                                        vehicle_evidence="chuyến này",
                                    ))
        confirm.assert_called_once_with(turn, readback.presentation, receipt)
        self.assertIn("Mã chuyến đang hiện trên màn hình", reply.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])
        self.assertEqual([name for name, _ in self.backend.commands], ["read_call", "read_call"])

    def test_booking_scoped_affirmation_cannot_confirm_expired_quote(self):
        scope, offer = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
        quote = self.backend.quote(None, self.backend.quote_id)
        with patch.object(self.backend, "quote", return_value={**quote, "status": "EXPIRED"}):
            with patch.object(self.backend, "confirm", wraps=self.backend.confirm) as confirm:
                _, reply = self.send("Có", intent="CONTINUE", action="CONFIRM",
                                     **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
        confirm.assert_not_called()
        self.assertEqual(self.backend.bookings, [])
        self.assertIn("hết hạn", reply.text)
        self.assertTrue(any(name == "quote_ride" for name, _ in self.backend.commands))

    def test_failed_quote_waits_for_an_explicit_retry_on_the_same_route(self):
        self.backend.route_confirmed = True
        calls = []

        def tool(name, args):
            if name == "quote_ride":
                calls.append(args)
                raise GsmError(503, "PROVIDER_UNAVAILABLE", "Routing unavailable")
            return self.backend.tool(name, args)

        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: tool)
        _, failed = self.send("Đặt chuyến này", intent="BOOK", action="CONTINUE")
        self.assertIn("báo giá", failed.text)
        with patch.object(self.graph, "_interpret", wraps=self.interpret) as interpret:
            _, waiting = self.send("Đúng rồi.", intent="CONTINUE", action="CONFIRM")
        self.assertEqual(interpret.call_args.args[1]["waiting_for"], "QUOTE_RECOVERY")
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(waiting.text, failed.text)
        self.send("Thử kiểm tra lại báo giá giúp tôi", intent="CONTINUE", action="RETRY_QUOTE")
        self.assertEqual(len(calls), 2)
        self.backend.revision += 1
        self.send("Đúng rồi.", intent="CONTINUE", action="CONFIRM")
        self.assertEqual(len(calls), 3)
        self.assertTrue(self.backend.route_confirmed)

    def test_failed_fare_estimate_waits_for_a_new_request(self):
        self.backend.voice_mode = "LIVE"
        with patch.object(self.backend, "fare_estimate", side_effect=GsmError(422, "NO_ROUTE", "No route")) as estimate:
            self.send("Hỏi giá từ ga Hà Nội đến Nội Bài", intent="FARE", pickup="ga Hà Nội", dropoff="Nội Bài")
            self.send("Đúng rồi.", intent="CONTINUE", action="CONFIRM")
            estimate.assert_called_once()
            self.send("Tra lại giá giúp tôi", intent="CONTINUE", action="RETRY_QUOTE")
            self.assertEqual(estimate.call_count, 2)

    def test_requote_after_fleet_failure_never_rereads_or_confirms_the_failed_offer(self):
        scope, original = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), original.presentation))
        expired_confirmation = self.backend.confirmation_id
        old_quote = self.backend.quote_id
        new_quote = str(uuid4())
        original_tool = self.backend.tool
        errors = GsmError(409, "NO_VEHICLE", "No car is available.", "REQUOTE")
        with patch.object(self.backend, "confirm", side_effect=errors) as failed_submission:
            _, no_vehicle = self.send("Có", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
        failed_submission.assert_called_once()
        self.assertIsNone(no_vehicle.presentation)
        self.assertIn("không có xe", no_vehicle.text)
        self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, expired_confirmation))
        self.backend.confirmation_id = str(uuid4())
        self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id))
        with patch.object(self.graph, "_interpret", wraps=self.interpret) as interpret:
            self.send("Để tôi nghĩ.", intent="CONTINUE", action="UNCLEAR")
        context = interpret.call_args.args[1]
        self.assertEqual(context["waiting_for"], "REQUOTE")
        self.assertIn("kiểm tra lại giá", context["question"])
        self.assertIsNone(context["current_offer"])
        self.assertFalse(any(name == "quote_ride" for name, _ in self.backend.commands))
        self.assertEqual(self.backend.bookings, [])

        def tool(name, args):
            if name == "quote_ride":
                self.assertEqual(self.backend.quote_id, old_quote)
                self.backend.quote_id = new_quote
                self.backend.confirmation_id = str(uuid4())
                self.backend.confirmation_active = False
                self.backend.option_id = str(uuid4())
            return original_tool(name, args)

        with patch.object(self.backend, "tool", side_effect=tool):
            with patch.object(self.backend, "confirm", wraps=self.backend.confirm) as confirm:
                self.send("Kiểm tra lại giá nhé.", intent="CONTINUE")
                requested = "Lấy xe máy nhé."
                _, readback = self.send(requested, intent="CONTINUE", **booking_meaning(
                    operation="SET", category="MOTORBIKE", vehicle_evidence=requested,
                ))
                self.assertEqual(self.backend.quote_id, new_quote)
                self.assertNotEqual(readback.presentation.binding["confirmation_request_id"], expired_confirmation)
                repeat, needs_ack = self.send("Có", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
                confirm.assert_not_called()
                self.assertEqual(self.backend.bookings, [])
                self.play(repeat, needs_ack)
                self.send("Có", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
                confirm.assert_called_once()
        self.assertEqual(len(self.backend.bookings), 1)

    def test_requote_leaves_a_newer_same_revision_screen_quote_and_offer_in_place(self):
        _, old_offer = self.screen_booking()
        old_quote = self.backend.quote_id
        new_quote, new_confirmation = str(uuid4()), str(uuid4())
        original_tool, original_quote = self.backend.tool, self.backend.quote
        reads = 0

        def tool(name, args):
            nonlocal reads
            if name == "read_call":
                reads += 1
                if reads == 2:
                    self.backend.quote_id = new_quote
                    self.backend.confirmation_id = new_confirmation
            return original_tool(name, args)

        def quote(turn, quote_id):
            value = original_quote(turn, quote_id)
            return {**value, "status": "EXPIRED"} if quote_id == old_quote else value

        request = "Lấy xe máy nhé."
        with patch.object(self.backend, "tool", side_effect=tool), patch.object(self.backend, "quote", side_effect=quote):
            _, reply = self.send(request, intent="CONTINUE", **booking_meaning(
                operation="SET", category="MOTORBIKE", vehicle_evidence=request,
            ))
        self.assertEqual(self.backend.quote_id, new_quote)
        self.assertEqual(self.backend.revision, old_offer.presentation.revision)
        self.assertEqual(self.backend.confirmation_id, new_confirmation)
        self.assertIn("Xe máy", reply.text)
        self.assertIsNone(reply.presentation)
        self.assertFalse(any(name in {"quote_ride", "prepare_summary"} for name, _ in self.backend.commands))

    def test_requote_requires_a_clear_request_even_if_quote_expires_during_interpretation(self):
        self.backend.route_confirmed = self.backend.quote_active = True
        ready = self.backend.quote(None, self.backend.quote_id)
        expired = {**ready, "status": "EXPIRED"}
        with patch.object(self.backend, "quote", side_effect=[ready, expired, ready]):
            _, reply = self.send("Để tôi nghĩ.", intent="CONTINUE", action="UNCLEAR")
        self.assertIn("hết hạn", reply.text)
        self.assertFalse(any(name == "quote_ride" for name, _ in self.backend.commands))
        self.assertEqual(self.backend.bookings, [])

    def test_requote_recovers_if_interpreted_quote_is_no_longer_current(self):
        _, old_offer = self.screen_booking()
        old_quote = self.backend.quote_id
        fresh_quote, fresh_confirmation = str(uuid4()), str(uuid4())
        original_quote, interpret = self.backend.quote, self.interpret

        def replace_quote(text, context):
            self.backend.quote_id = fresh_quote
            self.backend.confirmation_id = fresh_confirmation
            return interpret(text, context)

        def quote(turn, quote_id):
            if quote_id != self.backend.quote_id:
                raise GsmError(404, "NOT_FOUND", "The quote is no longer current.")
            value = original_quote(turn, quote_id)
            return {**value, "status": "EXPIRED"} if quote_id == old_quote else value

        self.graph = VoiceBookingGraph(replace_quote, self.backend, bind_tools=lambda _: self.backend.tool)
        with patch.object(self.backend, "quote", side_effect=quote):
            _, reply = self.send("Chọn xe nhé.", intent="CONTINUE", action="CONTINUE")
        self.assertIn("Xe máy", reply.text)
        self.assertIsNone(reply.presentation)
        self.assertEqual(self.backend.confirmation_id, fresh_confirmation)
        self.assertNotEqual(self.backend.quote_id, old_quote)
        self.assertEqual(self.backend.revision, old_offer.presentation.revision)
        self.assertFalse(any(name in {"quote_ride", "prepare_summary"} for name, _ in self.backend.commands))

    def test_unresolved_vehicle_edit_leaves_the_existing_confirmation(self):
        self.backend.extra_options = [
            {"option_id": str(uuid4()), "vehicle_category": "CAR", "service_name": name,
             "fare_vnd": 48000, "eta_s": 360, "fare_basis": "PROJECT_DEMO"}
            for name in ("Ô tô bốn chỗ", "Ô tô bảy chỗ")
        ]
        turn, route = self.send("Đặt xe máy từ Hồ Gươm đến Ga Hà Nội", intent="BOOK", pickup="Hồ Gươm",
                                dropoff="Ga Hà Nội", vehicle="MOTORBIKE")
        self.play(turn, route)
        turn, offer = self.send("Đúng tuyến rồi", action="CONFIRM")
        self.play(turn, offer)

        for option_id in (None, str(uuid4())):
            with self.subTest(option_id=option_id):
                wording = "Đồng ý nhưng đổi sang ô tô"
                _, clarify = self.send(wording, **booking_meaning(
                    "CONDITIONAL", "BOOKING_OFFER", wording, operation="SET", category="CAR", option_id=option_id,
                    vehicle_evidence="đổi sang ô tô",
                ))
                self.assertEqual(clarify.clarification, "vehicle")
                self.assertIsNone(clarify.presentation)
                self.assertEqual(self.backend.confirmation_id, offer.presentation.binding["confirmation_request_id"])
                self.assertEqual(self.backend.selected_option_id, self.backend.option_id)
                self.assertEqual([name for name, _ in self.backend.commands].count("prepare_summary"), 1)
                self.assertEqual(self.backend.bookings, [])

    def test_conflicting_legacy_goal_and_scoped_booking_affirmation_clarify(self):
        for intent in ("FARE", "LOOKUP", "REBOOK"):
            with self.subTest(intent=intent):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                wording = "Có, đặt chuyến này."
                _, reply = self.send(wording, intent=intent, **booking_meaning("AFFIRM", "BOOKING_OFFER", wording))
                self.assertIn("Bác có muốn đặt chuyến này ngay không ạ?", reply.text)
                self.assertEqual(reply.presentation.binding, offer.presentation.binding)
                self.assertFalse(reply.handoff)
                self.assertEqual([name for name, _ in self.backend.commands], ["read_call"])
                self.assertEqual(self.backend.fare_estimates, [])
                self.assertEqual(self.backend.bookings, [])

    def test_explicit_independent_goals_route_with_passive_vehicle_reference(self):
        for intent, wording, expected_commands in (
            ("HANDOFF", "Cho tôi gặp tổng đài viên để hỏi về chuyến này.", ["request_operator"]),
            ("LOOKUP", "Tra lịch sử chuyến này, mã DEMO-17.", ["lookup_bookings"]),
            ("REBOOK", "Đặt lại chuyến này, mã DEMO-17.", ["lookup_bookings", "rebook_ride"]),
            ("FARE", "Hỏi giá chuyến này từ Hồ Gươm đến Ga Hà Nội.", []),
        ):
            with self.subTest(intent=intent):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                fields = ({"pickup": "Hồ Gươm", "dropoff": "Ga Hà Nội"} if intent == "FARE"
                          else {"booking_code": "DEMO-17"} if intent in {"LOOKUP", "REBOOK"} else {})

                _, reply = self.send(wording, intent=intent, **fields, **booking_meaning(
                    operation="REFERENCE", vehicle_evidence="chuyến này",
                ))

                self.assertEqual([name for name, _ in self.backend.commands if name != "read_call"], expected_commands)
                if intent == "HANDOFF":
                    self.assertTrue(reply.handoff)
                elif intent == "LOOKUP":
                    self.assertIn("DEMO-17", reply.text)
                elif intent == "REBOOK":
                    self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
                else:
                    self.assertEqual(self.backend.fare_searches, ["Hồ Gươm", "Ga Hà Nội"])
                    self.assertEqual(len(self.backend.fare_estimates), 1)
                self.assertEqual(self.backend.bookings, [])

    def test_explicit_handoff_with_booking_edit_queues_without_applying_edit(self):
        for wording, fields, meaning in (
            ("Đổi sang ô tô và gặp tổng đài viên.", {},
             booking_meaning(operation="SET", category="CAR", vehicle_evidence="Đổi sang ô tô")),
            ("Điểm đón là Tràng Tiền và gặp tổng đài viên.", {"pickup": "Tràng Tiền"},
             booking_meaning(context_edit="Điểm đón là Tràng Tiền")),
        ):
            with self.subTest(wording=wording):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))

                _, reply = self.send(wording, intent="HANDOFF", **fields, **meaning)

                self.assertTrue(reply.handoff)
                self.assertEqual([name for name, _ in self.backend.commands], ["read_call", "request_operator"])
                self.assertEqual(self.backend.bookings, [])

    def test_booking_consent_stays_authoritative_when_legacy_intent_is_other(self):
        scope, readback = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), readback.presentation))
        wording = "À, đặt luôn chuyến này đi."
        _, reply = self.send(wording, intent="OTHER", **booking_meaning("AFFIRM", "BOOKING_OFFER", wording))
        self.assertIn("Mã chuyến đang hiện trên màn hình", reply.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_explicit_same_beneficiary_request_needs_fresh_consent(self):
        scope, readback = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), readback.presentation))
        wording = "Đồng ý, nhưng vẫn đặt cho mình."
        turn, reread = self.send(wording, booking_for="SELF", **booking_meaning(
            "AFFIRM", "BOOKING_OFFER", wording, context_edit="vẫn đặt cho mình",
        ))
        self.assertEqual(self.backend.bookings, [])
        self.assertEqual([name for name, _ in self.backend.commands], ["read_call"])
        self.assertEqual(reread.presentation.binding, readback.presentation.binding)
        self.play(turn, reread)
        _, reply = self.send("Có", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
        self.assertIn("Mã chuyến đang hiện trên màn hình", reply.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_explicit_vehicle_set_same_or_different_needs_later_consent(self):
        car = {"option_id": str(uuid4()), "vehicle_category": "CAR", "service_name": "Ô tô",
               "fare_vnd": 48000, "eta_s": 360, "fare_basis": "PROJECT_DEMO"}
        self.backend.extra_options = [car]
        turn, route = self.send("Đặt xe máy từ Hồ Gươm đến Ga Hà Nội", intent="BOOK", pickup="Hồ Gươm",
                                dropoff="Ga Hà Nội", vehicle="MOTORBIKE")
        self.play(turn, route)
        turn, readback = self.send("Đúng tuyến rồi", action="CONFIRM")
        self.play(turn, readback)

        wording = "Đồng ý nhưng vẫn chọn xe máy"
        with patch.object(self.graph, "_interpret", wraps=self.graph._interpret) as interpret:
            turn, unchanged = self.send(wording, **booking_meaning(
                "CONDITIONAL", "BOOKING_OFFER", wording, operation="SET", category="MOTORBIKE",
                vehicle_evidence="chọn xe máy",
            ))
        self.assertEqual(interpret.call_args.args[1]["current_offer"]["option_id"], self.backend.option_id)
        self.assertEqual(unchanged.presentation.binding, readback.presentation.binding)
        self.assertEqual([name for name, _ in self.backend.commands].count("prepare_summary"), 1)
        self.assertEqual(self.backend.bookings, [])
        self.play(turn, unchanged)

        wording = "Đồng ý nhưng đổi sang ô tô"
        turn, changed = self.send(wording, **booking_meaning(
            "CONDITIONAL", "BOOKING_OFFER", wording, operation="SET", category="CAR", option_id=car["option_id"],
            vehicle_evidence="đổi sang ô tô",
        ))
        self.assertNotEqual(changed.presentation.binding["confirmation_request_id"],
                            readback.presentation.binding["confirmation_request_id"])
        self.assertEqual(self.backend.selected_option_id, car["option_id"])
        self.assertEqual([name for name, _ in self.backend.commands].count("prepare_summary"), 2)
        self.assertEqual(self.backend.bookings, [])

        turn, repeat = self.send("Có", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
        self.assertEqual(self.backend.bookings, [])
        self.assertEqual(repeat.presentation.binding, changed.presentation.binding)
        self.play(turn, repeat)
        wording = "Không cần đổi điểm đón, đặt chuyến này giúp tôi."
        _, reply = self.send(wording, action="REJECT", **booking_meaning(
            "AFFIRM", "BOOKING_OFFER", wording, operation="REFERENCE", vehicle_evidence="chuyến này",
        ))
        self.assertIn("Mã chuyến đang hiện trên màn hình", reply.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_address_edit_during_booking_offer_still_precedes_consent(self):
        turn, route = self.route()
        self.play(turn, route)
        self.send("Đúng tuyến rồi", action="CONFIRM")
        turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
        self.play(turn, offer)
        wording = "Đồng ý, điểm đón là Tràng Tiền."
        _, corrected = self.send(wording, pickup="Tràng Tiền", **booking_meaning(
            "AFFIRM", "BOOKING_OFFER", wording, context_edit="điểm đón là Tràng Tiền",
        ))
        self.assertEqual(corrected.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(self.search_queries()[-1], ("PICKUP", "Tràng Tiền"))
        self.assertFalse(self.backend.confirmation_active)
        self.assertFalse(self.backend.quote_active)
        self.assertEqual(self.backend.bookings, [])

    def test_paused_offer_accepts_grounded_edit_but_requires_fresh_consent(self):
        labels = (
            "Tràng Tiền, Hà Nội, Việt Nam", "đường Không Quân, Hà Nội", "phố Đổi Mới, Hà Nội",
            "12 Tràng Tiền, Hà Nội, Việt Nam", "Bảo tàng Lịch sử, quận Hoàn Kiếm, Hà Nội",
            "số 2, ngõ 3, phố Huế, Hà Nội", "Bến Hạc Trắng, phường An Bình",
        )
        for slot, command, query, ending, shape, place in (
            ("pickup", "đổi điểm đón sang", "Tràng Tiền", "", "legacy", 0),
            ("pickup", "đổi điểm đón sang", "tràng tiền", "", "typed_clause", 0),
            ("pickup", "đổi điểm đón sang", "Tràng Tiền", "", "typed_full", 0),
            ("dropoff", "sửa điểm trả thành", "Tràng Tiền", ", nhé.", "typed_full", 0),
            ("dropoff", "thay điểm đến sang", "Tràng Tiền", " ạ!", "legacy", 0),
            ("pickup", "đổi điểm đón sang", "đường không quân", "", "legacy", 1),
            ("dropoff", "sửa điểm đến thành", "phố Đổi Mới", "", "typed_full", 2),
            ("pickup", "đổi điểm đón sang", "12 Tràng Tiền, Hà Nội", "", "legacy", 3),
            ("pickup", "đổi điểm đón sang", "12 tràng tiền hà nội", "", "typed_clause", 3),
            ("dropoff", "sửa điểm đến thành", "Bảo tàng Lịch sử, quận Hoàn Kiếm, Hà Nội", " nhé.", "typed_full", 4),
            ("pickup", "đổi điểm đón sang", "số 2, ngõ 3, phố Huế, Hà Nội", "", "typed_clause", 5),
            ("dropoff", "sửa điểm trả thành", "bến hạc trắng phường an bình", ".", "legacy", 6),
        ):
            with self.subTest(slot=slot, query=query, shape=shape):
                other = "dropoff" if slot == "pickup" else "pickup"
                clause = f"{command} {query}{ending}"
                text = f"Khoan, {clause}"
                evidence = text if shape == "typed_full" else clause
                self.setUp()
                turn, route = self.route()
                self.play(turn, route)
                self.send("Đúng rồi", action="CONFIRM")
                _, old_offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                self.graph.discard_playback(self.call)
                retained = self.backend.candidates[other]
                self.backend.commands.clear()
                fields = {slot: query}
                if shape.startswith("typed"):
                    fields = dict(intent="CONTINUE", action="CONTINUE", route_updates={
                        slot: address_update("SET", query=query, evidence=evidence),
                        other: address_update(),
                    })
                self.backend.voice_mode = "LIVE"
                record = place_record(labels[place])
                with patch.object(self.backend, "fare_candidates", return_value=[record]) as lookup:
                    turn, edited = self.send(text, **fields, **booking_meaning(context_edit=evidence))
                lookup.assert_called_once_with(turn, old_offer.presentation.revision, query)
                candidate, = self.backend.candidates[slot]["candidates"]
                self.assertEqual(candidate["address"], record["address"])
                self.assertNotEqual(candidate["candidate_id"], record["candidate_id"])
                self.assertEqual(self.search_queries(), [])
                self.assertIs(self.backend.candidates[other], retained)
                self.assertEqual(edited.presentation.binding["purpose"], "ROUTE")
                self.assertFalse(self.backend.confirmation_active or self.backend.quote_active)
                self.assertEqual(self.backend.bookings, [])
                self.play(turn, edited)
                turn, new_offer = self.send("Đúng rồi", action="CONFIRM")
                self.assertNotEqual(new_offer.presentation.revision, old_offer.presentation.revision)
                assent = booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi.")
                turn, repeated = self.send("Có, đặt đi.", action="CONFIRM", **assent)
                self.assertEqual(self.backend.bookings, [])
                self.play(turn, repeated)
                self.send("Có, đặt đi.", action="CONFIRM", **assent)
                self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_interrupted_offer_requires_the_entire_address_to_match_one_place(self):
        place = place_record("Tràng Tiền, Hà Nội, Việt Nam")
        for slot, query, result in (
            ("pickup", "tràng tiền gọi lại cho tôi", [place]),
            ("pickup", "Tràng Tiền Gọi Lại Cho Tôi", [place]),
            ("pickup", "Tràng Tiền, Gọi Lại Cho Tôi", [place]),
            ("dropoff", "tràng tiền, gọi lại cho tôi", [place]),
            ("dropoff", "tràng tiền chuyển hộ bức thư", [place]),
            ("pickup", "Tràng Tiề", [place]),
            ("dropoff", "Bến Hạc", [place_record("Bến Hạc Trắng, An Bình")]),
            ("pickup", "Tràng Tiền, Hải Phòng", [place]),
            ("pickup", "Tràng Tiền", [place, place_record("Tràng Tiền, Hải Phòng")]),
            ("pickup", "Tràng Tiền", [{"address": {"display_address": "Tràng Tiền"}}]),
            ("dropoff", "Tràng Tiền", []),
            ("dropoff", "Tràng Tiền", GsmError(503, "PROVIDER_UNAVAILABLE", "fixture outage")),
        ):
            for form in ("legacy", "typed_clause", "typed_full"):
                with self.subTest(slot=slot, query=query, form=form):
                    self.setUp()
                    self.route()
                    self.screen_booking()
                    self.graph.discard_playback(self.call)
                    self.backend.voice_mode = "LIVE"
                    self.backend.commands.clear()
                    original = self.backend.tool("read_call", {})
                    role = "đón" if slot == "pickup" else "đến"
                    clause = f"đổi điểm {role} sang {query}"
                    text = f"Khoan, {clause}"
                    evidence = text if form == "typed_full" else clause
                    fields = {slot: query} if form == "legacy" else dict(intent="CONTINUE", action="CONTINUE", route_updates={
                        slot: address_update("SET", query=query, evidence=evidence),
                        ("dropoff" if slot == "pickup" else "pickup"): address_update(),
                    })
                    kwargs = {"side_effect": result} if isinstance(result, Exception) else {"return_value": result}
                    with patch.object(self.backend, "fare_candidates", **kwargs) as lookup:
                        _, reply = self.send(text, **fields, **booking_meaning(context_edit=evidence))
                        self.assertEqual(lookup.call_count, 1)
                        self.assertEqual(reply.text, f"Bác cho em xin điểm {role} mới ạ.")
                        self.send("Có, đặt đi.", action="CONFIRM", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi."))
                        self.assertEqual(lookup.call_count, 1)
                    self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
                    original["state_snapshot"]["current_confirmation_request_id"] = None
                    self.assertEqual(self.backend.tool("read_call", {}), original)
                    self.assertEqual(self.backend.bookings, [])

    def test_interrupted_offer_clarification_still_needs_an_independent_place(self):
        self.route()
        self.screen_booking()
        self.graph.discard_playback(self.call)
        self.backend.voice_mode = "LIVE"
        query = "tràng tiền gọi lại cho tôi"
        clause = f"đổi điểm đón sang {query}"
        place = place_record("Tràng Tiền, Hà Nội")
        saved = self.backend.candidates.copy()
        revision = self.backend.revision
        with patch.object(self.backend, "fare_candidates", side_effect=[[], [place], [], [place]]) as lookup:
            self.send(f"Khoan, {clause}", pickup=query, **booking_meaning(context_edit=clause))
            for answer in (query, "Tràng Tiền"):
                _, reply = self.send(answer, intent="CONTINUE", action="CONTINUE", route_updates={
                    "pickup": address_update("SET", query=answer, evidence=answer), "dropoff": address_update(),
                })
                self.assertEqual(reply.clarification, "pickup")
                self.assertEqual(self.backend.candidates, saved)
                self.assertTrue(self.backend.quote_active)
                self.assertFalse(self.backend.confirmation_active)
                self.assertEqual(self.backend.revision, revision)
            answer = "Tràng Tiền"
            _, reply = self.send(answer, intent="CONTINUE", action="CONTINUE", route_updates={
                "pickup": address_update("SET", query=answer, evidence=answer), "dropoff": address_update(),
            })
            self.assertEqual(lookup.call_count, 4)
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.assertIs(self.backend.candidates["dropoff"], saved["dropoff"])
        self.assertFalse(self.backend.quote_active or self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def test_pause_cannot_authorize_an_unverified_address_or_booking(self):
        for text, evidence, pickup in (
            ("Khoan.", "Khoan", None),
            ("Khoan, hủy chuyến.", "hủy chuyến", None),
            ("Khoan đổi điểm đón sang Tràng Tiền.", "đổi điểm đón sang Tràng Tiền", "Tràng Tiền"),
            ("Khoan, đừng đổi điểm đón sang Tràng Tiền", "đừng đổi điểm đón sang Tràng Tiền", "Tràng Tiền"),
            ("Khoan, nếu đổi điểm đón sang Tràng Tiền", "nếu đổi điểm đón sang Tràng Tiền", "Tràng Tiền"),
            ("Khoan, đổi điểm đón sang Tràng Tiền được không?", "đổi điểm đón sang Tràng Tiền", "Tràng Tiền"),
            ("Khoan, không phải Tràng Tiền, cứ Ga Hà Nội", "không phải Tràng Tiền, cứ Ga Hà Nội", "Tràng Tiền"),
        ):
            with self.subTest(text=text):
                self.setUp()
                self.screen_booking()
                self.graph.discard_playback(self.call)
                self.send(text, pickup=pickup, **booking_meaning(context_edit=evidence))
                self.assertEqual(self.search_queries(), [])
                self.assertEqual(self.backend.bookings, [])

    def test_paused_offer_only_changes_route_for_a_whole_instruction(self):
        for clause, query in (
            ("tôi đâu muốn đổi điểm đón sang Tràng Tiền", "Tràng Tiền"),
            ("ví dụ đổi điểm đón sang Tràng Tiền", "Tràng Tiền"),
            ("anh ấy nói đổi điểm đón sang Tràng Tiền", "Tràng Tiền"),
            ("“đổi điểm đón sang Tràng Tiền”", "Tràng Tiền"),
            ("đổi điểm đón sang Tràng Tiền, nếu họ gọi", "Tràng Tiền"),
            ("đổi điểm đón sang Tràng Tiền rồi gọi tôi", "Tràng Tiền"),
            ("đổi điểm đón sang Tràng Tiền nhé?", "Tràng Tiền"),
            ("đổi điểm đón sang Tràng Tiền, đừng gọi tôi", "Tràng Tiền, đừng gọi tôi"),
            ("đổi điểm đón sang Tràng Tiền, gọi lại cho tôi", "Tràng Tiền, gọi lại cho tôi"),
            ("đổi điểm đón sang Tràng Tiền gọi lại cho tôi", "Tràng Tiền gọi lại cho tôi"),
            ("đổi điểm đón sang đường Tràng Tiền đừng gọi tôi", "đường Tràng Tiền đừng gọi tôi"),
            ("đổi điểm đón sang Tràng Tiền đừng gọi tôi", "Tràng Tiền đừng gọi tôi"),
            ("đổi điểm đón sang Tràng Tiền, Hà Nội, đừng gọi tôi", "Tràng Tiền, Hà Nội, đừng gọi tôi"),
        ):
            for typed in (False, True):
                with self.subTest(clause=clause, typed=typed):
                    self.setUp()
                    self.route()
                    self.screen_booking()
                    self.graph.discard_playback(self.call)
                    self.backend.commands.clear()
                    revision = self.backend.revision
                    fields = dict(pickup=query)
                    if typed:
                        fields = dict(intent="CONTINUE", action="CONTINUE", route_updates={
                            "pickup": address_update("SET", query=query, evidence=clause),
                            "dropoff": address_update(),
                        })
                    _, reply = self.send(f"Khoan, {clause}", **fields, **booking_meaning(context_edit=clause))
                    self.assertIsNotNone(reply)
                    self.assertEqual({op for op, args in self.backend.commands}, {"read_call"})
                    self.assertEqual(self.backend.revision, revision)
                    self.assertTrue(self.backend.quote_active and self.backend.confirmation_active)
                    self.assertEqual(self.backend.bookings, [])

    def test_paused_offer_partial_evidence_crossing_the_pause_is_not_the_whole_turn(self):
        self.route()
        self.screen_booking()
        self.graph.discard_playback(self.call)
        self.backend.commands.clear()
        text = "Khoan, đổi điểm đón sang Tràng Tiền nhé."
        self.send(text, intent="CONTINUE", action="CONTINUE", **booking_meaning(context_edit=text),
                  route_updates={"pickup": address_update("SET", query="Tràng Tiền", evidence=text.removesuffix(" nhé.")),
                                 "dropoff": address_update()})
        self.assertEqual({op for op, args in self.backend.commands}, {"read_call"})
        self.assertTrue(self.backend.quote_active and self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def test_paused_offer_edit_rechecks_the_interrupted_confirmation(self):
        self.screen_booking()
        self.graph.discard_playback(self.call)

        def replace_offer(text, context):
            self.backend.confirmation_id = str(uuid4())
            return self.interpret(text, context)

        clause = "đổi điểm đón sang Tràng Tiền"
        with patch.object(self.graph, "_interpret", replace_offer):
            self.send(f"Khoan, {clause}", pickup="Tràng Tiền", **booking_meaning(context_edit=clause))
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.bookings, [])

    def test_explicit_offer_route_correction_without_context_edit_requires_fresh_consent(self):
        for slot, wording, consent in (
            ("pickup", "Đổi điểm đón sang Tràng Tiền nhé.", "NONE"),
            ("dropoff", "Đổi điểm đến sang Tràng Tiền nhé.", "NONE"),
            ("pickup", "Tràng Tiền đón tôi nhé.", "NONE"),
            ("dropoff", "Cho tôi xuống ở Tràng Tiền ạ.", "NONE"),
            ("pickup", "Vâng, nhưng ra Tràng Tiền đón tôi nhé.", "CONDITIONAL"),
            ("dropoff", "Ừ, mà thả tôi tại Tràng Tiền nhé.", "CONDITIONAL"),
        ):
            with self.subTest(slot=slot, wording=wording):
                other = "dropoff" if slot == "pickup" else "pickup"
                self.setUp()
                if slot == "dropoff":
                    self.backend.booking_for = "OTHER"
                turn, route = self.route()
                self.play(turn, route)
                self.send("Đúng rồi", action="CONFIRM")
                turn, old_offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                self.play(turn, old_offer)
                retained = self.backend.candidates[other]
                self.backend.commands.clear()

                semantics = booking_meaning() if consent == "NONE" else booking_meaning(consent, "BOOKING_OFFER", wording)
                semantics.pop("offer_context_edit")
                turn, changed = self.send(
                    wording, intent="CONTINUE" if slot == "pickup" else "BOOK", action="CONTINUE",
                    **semantics,
                    route_updates={slot: address_update("SET", query="Tràng Tiền", evidence=wording),
                                   other: address_update()},
                )
                self.assertEqual(self.search_queries(), [(slot.upper(), "Tràng Tiền")])
                self.assertIs(self.backend.candidates[other], retained)
                self.assertEqual(self.backend.booking_for, "OTHER" if slot == "dropoff" else "SELF")
                self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.confirmation_active)
                self.assertEqual(changed.presentation.binding["purpose"], "ROUTE")
                self.assertIn("Tràng Tiền", changed.text)
                self.assertEqual(self.backend.bookings, [])

                assent = booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi.")
                turn, route = self.send("Có, đặt đi.", action="CONFIRM", **assent)
                self.assertFalse(self.backend.quote_active)
                self.assertEqual(self.backend.bookings, [])
                self.play(turn, route)
                turn, route = self.send("Có, đặt đi.", action="CONFIRM", **assent)
                self.assertFalse(self.backend.quote_active)
                self.assertEqual(self.backend.bookings, [])
                self.play(turn, route)
                turn, new_offer = self.send("Đúng rồi", action="CONFIRM")
                self.assertEqual(new_offer.presentation.binding["purpose"], "BOOKING")
                self.assertNotEqual(new_offer.presentation.revision, old_offer.presentation.revision)
                self.assertEqual(self.backend.bookings, [])
                turn, new_offer = self.send("Có, đặt đi.", action="CONFIRM", **assent)
                self.assertEqual(self.backend.bookings, [])
                self.play(turn, new_offer)
                turn, booked = self.send("Có, đặt đi.", action="CONFIRM", **assent)
                self.assertIn("Mã chuyến đang hiện trên màn hình", booked.text)
                self.assertNotIn("REAL-BACKEND-CODE", booked.text)
                self.assertIsNone(self.graph.run(turn))
                self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_offer_dropoff_correction_uses_grounded_query_with_or_without_context_edit(self):
        for query, wording, consent in (
            ("Bảo tàng Dân tộc học", "Chỗ xuống sửa lại thành Bảo tàng Dân tộc học nha.", "NONE"),
            ("Chợ Đà Lạt", "Được, mà đưa tôi tới Chợ Đà Lạt giúp nhé.", "CONDITIONAL"),
        ):
            for context_edit in (None, wording.split("mà ")[-1]):
                with self.subTest(query=query, context_edit=context_edit):
                    self.setUp()
                    turn, route = self.route()
                    self.play(turn, route)
                    self.send("Đúng rồi", action="CONFIRM")
                    turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                    self.play(turn, offer)
                    retained = self.backend.candidates["pickup"]
                    self.backend.commands.clear()
                    target = "BOOKING_OFFER" if consent == "CONDITIONAL" else None
                    _, changed = self.send(
                        wording, intent="CONTINUE", action="CONTINUE",
                        **booking_meaning(consent, target, wording if target else None, context_edit=context_edit),
                        route_updates={"pickup": address_update(), "dropoff": address_update(
                            "SET", query=query, evidence=wording,
                        )},
                    )
                    self.assertEqual(self.search_queries(), [("DROPOFF", query)])
                    self.assertIs(self.backend.candidates["pickup"], retained)
                    self.assertEqual(changed.presentation.binding["purpose"], "ROUTE")
                    self.assertFalse(self.backend.route_confirmed or self.backend.quote_active
                                     or self.backend.confirmation_active)
                    self.assertEqual(self.backend.bookings, [])

    def test_evidence_backed_offer_edit_preserves_supported_changes(self):
        for text, query, fields, played in (
            ("Đổi điểm đến sang Tràng Tiền nhé.", "Tràng Tiền", {}, False),
            ("Đến đường Không Quân nhé.", "đường Không Quân", {}, True),
            ("Không phải Tràng Tiền, cứ Ga Hà Nội.", "Ga Hà Nội", {}, True),
            ("KHÔNG  PHẢI Tràng Tiền;  CỨ Ga Hà Nội.", "Ga Hà Nội", {}, True),
            ("Cho tôi xuống ở Tràng Tiền chứ không phải Ga.", "Tràng Tiền", {}, True),
            ("Đặt cho mẹ tôi, điểm đến là Tràng Tiền.", "Tràng Tiền", {"booking_for": "OTHER"}, True),
            ("Chuyến này mẹ tôi đi, điểm đến là Tràng Tiền.", "Tràng Tiền", {"booking_for": "OTHER"}, True),
            ("Điểm đến là Tràng Tiền, đặt hộ chị Lan.", "Tràng Tiền", {"booking_for": "OTHER"}, True),
            ("Lấy ô tô, điểm đến là Tràng Tiền.", "Tràng Tiền", {"vehicle": "CAR"}, True),
        ):
            with self.subTest(text=text):
                self.setUp()
                car = {**self.backend.quote(None, self.backend.quote_id)["options"][0],
                       "option_id": str(uuid4()), "service_name": "Ô tô", "vehicle_category": "CAR"}
                self.backend.extra_options = [car]
                self.play(*self.route())
                self.send("Đúng rồi", action="CONFIRM")
                turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                if played:
                    self.play(turn, offer)
                self.backend.commands.clear()
                vehicle = (dict(operation="SET", category="CAR", vehicle_evidence="ô tô")
                           if fields.get("vehicle") else {})
                _, reply = self.send(
                    text, intent="CONTINUE", action="CONTINUE", **fields,
                    **booking_meaning(context_edit=text, **vehicle),
                    route_updates={"pickup": address_update(),
                                   "dropoff": address_update("SET", query=query, evidence=text)},
                )
                self.assertEqual(self.search_queries(), [("DROPOFF", query)])
                self.assertEqual(self.backend.booking_for, fields.get("booking_for", "SELF"))
                self.assertFalse(self.backend.confirmation_active or self.backend.quote_active)
                self.assertEqual(self.backend.bookings, [])
                if fields.get("booking_for"):
                    self.assertEqual(reply.clarification, "pickup")  # Rider changes clear the previous rider's pins.
                    continue
                self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
                if fields.get("vehicle"):
                    route_turn, route = self.send("Có, đặt đi.", action="CONFIRM",
                                         **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi."))
                    self.assertEqual(self.backend.bookings, [])
                    self.play(route_turn, route)
                    _, fresh = self.send("Đúng tuyến rồi", action="CONFIRM", **booking_meaning())
                    self.assertEqual(fresh.presentation.binding["purpose"], "BOOKING")
                    self.assertEqual(self.backend.selected_option_id, car["option_id"])

    def test_scoped_offer_edit_allows_new_roles_rider_and_keep_request(self):
        for text, pickup, dropoff, fields, expected in (
            ("Đổi điểm đón sang Tràng Tiền.", "Tràng Tiền", None, {}, [("PICKUP", "Tràng Tiền")]),
            ("Đón ở Hồ Gươm, đến Mỹ Đình.", "Hồ Gươm", "Mỹ Đình", {},
             [("PICKUP", "Hồ Gươm"), ("DROPOFF", "Mỹ Đình")]),
            ("Đặt cho mẹ tôi, đến Mỹ Đình.", None, "Mỹ Đình", {"booking_for": "OTHER"}, [("DROPOFF", "Mỹ Đình")]),
            ("Thôi giữ nguyên điểm đến cũ.", None, None, {}, []),
            ("Đặt cho mẹ tôi.", None, None, {"booking_for": "OTHER"}, []),
            ("Chuyến này mẹ tôi đi nhé.", None, None, {"booking_for": "OTHER"}, []),
            ("Chọn ô tô.", None, None, {"vehicle": "CAR"}, []),
            ("Tôi đi bằng ô tô nhé.", None, None, {"vehicle": "CAR"}, []),
        ):
            with self.subTest(text=text):
                self.setUp()
                self.play(*self.route())
                self.send("Đúng rồi", action="CONFIRM")
                turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                self.play(turn, offer)
                wording = "Vâng, nhưng chuyển điểm đến qua chỗ khác giúp tôi."
                _, question = self.send(
                    wording, intent="CONTINUE", action="UNCLEAR", **booking_meaning("CONDITIONAL", "BOOKING_OFFER", wording),
                    route_updates={"pickup": address_update(), "dropoff": address_update("UNCLEAR", evidence=wording)},
                )
                self.assertEqual(question.clarification, "dropoff")
                self.backend.commands.clear()
                vehicle = (dict(operation="SET", category="CAR", vehicle_evidence="ô tô")
                           if fields.get("vehicle") else {})
                action = "REJECT" if text.startswith("Thôi") else "CONTINUE"
                edit_turn, reply = self.send(
                    text, intent="CONTINUE", action=action, **fields,
                    **booking_meaning(**vehicle), route_updates={
                        slot: address_update("SET", query=query, evidence=text) if query else address_update()
                        for slot, query in (("pickup", pickup), ("dropoff", dropoff))
                    },
                )
                self.assertEqual(self.search_queries(), expected)
                self.assertEqual(self.backend.booking_for, fields.get("booking_for", "SELF"))
                if fields.get("booking_for"):
                    self.assertEqual(reply.clarification, "pickup")
                    self.assertIsNone(self.backend.candidates["pickup"])
                else:
                    self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
                if fields.get("vehicle"):
                    self.assertEqual(self.graph._call_for(edit_turn).preferred_vehicle, "CAR")
                self.assertIsNone(self.graph.screen_booking_reply(
                    turn, self.backend.revision, self.backend.confirmation_id,
                ))
                self.send("Có, đặt đi.", action="CONFIRM",
                          **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi."))
                self.assertEqual(self.backend.bookings, [])

    def test_evidence_backed_offer_edit_rejects_wrong_or_competing_address(self):
        for text, query, context in (
            ("Không phải Tràng Tiền, cứ Ga Hà Nội.", "Tràng Tiền", None),
            ("KHÔNG  PHẢI Tràng Tiền;  CỨ Ga Hà Nội.", "Tràng Tiền", None),
            ("Đổi điểm đến sang Tràng Tiền và đặt luôn.", "Tràng Tiền", None),
            ("Đổi điểm đến sang đường Không Quân được không?", "đường Không Quân", None),
            ("Đổi điểm đến sang Tràng Tiền nhé.", "Tràng Tiền", "Đổi đến Hồ Gươm"),
        ):
            with self.subTest(text=text, query=query, context=context):
                self.setUp()
                self.play(*self.route())
                self.send("Đúng rồi", action="CONFIRM")
                turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                self.play(turn, offer)
                self.backend.commands.clear()
                _, reply = self.send(
                    text, intent="CONTINUE", action="CONTINUE", **booking_meaning(context_edit=context or text),
                    route_updates={"pickup": address_update(),
                                   "dropoff": address_update("SET", query=query, evidence=text)},
                )
                self.assertIsNone(reply.presentation)
                self.assertEqual(self.search_queries(), [])
                self.assertIsNone(self.graph.screen_booking_reply(turn, self.backend.revision, self.backend.confirmation_id))
                self.send("Có, đặt đi.", action="CONFIRM",
                          **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi."))
                self.assertEqual(self.backend.bookings, [])

    def test_offer_route_correction_requires_current_playback_and_grounded_edit(self):
        plain = "Đổi điểm đến sang Tràng Tiền nhé."
        for playback, wording, slot, query, rider in (
            ("unplayed", plain, "dropoff", "Tràng Tiền", None),
            ("stale", plain, "dropoff", "Tràng Tiền", None),
            ("played", plain, "pickup", "Tràng Tiền", None),
            ("played", "Đổi điểm đến sang Tràng Tiền được không?", "dropoff", "Tràng Tiền", None),
            ("played", "Đổi điểm đến sang Tràng Tiền hoặc Mỹ Đình nhé.", "dropoff", "Tràng Tiền", None),
            ("played", "Đổi điểm đến sang chỗ đó nhé.", "dropoff", "chỗ đó", None),
            ("played", "Đổi điểm đến sang số hai nhé.", "dropoff", "số hai", None),
            ("played", "Đổi điểm đến sang Tràng Tiền và đặt luôn.", "dropoff", "Tràng Tiền và đặt luôn", None),
            ("played", "Đổi điểm đến sang Tràng Tiền cho mẹ tôi.", "dropoff", "Tràng Tiền", "OTHER"),
        ):
            with self.subTest(playback=playback, wording=wording, slot=slot, rider=rider):
                self.setUp()
                turn, route = self.route()
                self.play(turn, route)
                self.send("Đúng rồi", action="CONFIRM")
                turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                if playback != "unplayed":
                    self.play(turn, offer)
                if playback == "stale":
                    self.backend.confirmation_id = str(uuid4())
                self.backend.commands.clear()

                _, clarification = self.send(
                    wording, intent="CONTINUE", action="CONTINUE", booking_for=rider, **booking_meaning(),
                    route_updates={role: address_update("SET", query=query, evidence=wording)
                                   if role == slot else address_update() for role in ("pickup", "dropoff")},
                )
                self.assertEqual(clarification.clarification, "route_slots")
                self.assertEqual(self.search_queries(), [])
                self.assertEqual(self.backend.booking_for, "SELF")
                self.assertTrue(self.backend.confirmation_active)
                self.assertIsNone(self.graph.screen_booking_reply(turn, self.backend.revision, self.backend.confirmation_id))
                _, reply = self.send("Có, đặt đi.", action="CONFIRM",
                                     **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi."))
                self.assertEqual(reply.clarification, "route_slots")
                self.assertEqual(self.backend.bookings, [])

    def test_offer_edit_evidence_cannot_turn_an_inquiry_or_unsupported_route_into_a_write(self):
        edits = (
            ("played", "", "Cho tôi xuống ở Tràng Tiền được không", "AFFIRM"),
            ("played", "Được, mà nếu ", "đổi điểm đến sang Tràng Tiền thì tôi mới đặt.", "CONDITIONAL"),
            ("played", "Nếu giá giữ nguyên, ", "đưa tôi tới Tràng Tiền nhé.", "NONE"),
            ("played", "", "Ghé Hồ Gươm rồi cho tôi xuống ở Tràng Tiền.", "NONE"),
            ("played", "", "Cho tôi xuống ở Tràng Tiền hay Mỹ Đình.", "NONE"),
            ("stale", "", "Cho tôi xuống ở Tràng Tiền nhé.", "NONE"),
        )
        for playback, lead, edit, consent in edits:
            for context_edit in (None, edit):
                with self.subTest(playback=playback, edit=edit, consent=consent, context_edit=context_edit):
                    self.setUp()
                    turn, route = self.route()
                    self.play(turn, route)
                    self.send("Đúng rồi", action="CONFIRM")
                    turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                    self.play(turn, offer)
                    if playback == "stale":
                        self.backend.confirmation_id = str(uuid4())
                    before = dict(self.backend.candidates)
                    draft = dict(self.backend.selected_draft)
                    revision = self.backend.revision
                    self.backend.commands.clear()
                    # Live address lookup still needs the dialogue to authorize the change.
                    self.backend.voice_mode = "LIVE"
                    wording = lead + edit
                    scope = "BOOKING_OFFER" if consent != "NONE" else None
                    evidence = wording if scope else None
                    with patch.object(self.graph, "_address_lookup", return_value=([], None)) as lookup:
                        _, reply = self.send(
                            wording, intent="CONTINUE", action="CONTINUE",
                            **booking_meaning(consent, scope, evidence, context_edit=context_edit),
                            route_updates={"pickup": address_update(), "dropoff": address_update(
                                "SET", query="Tràng Tiền", evidence=edit,
                            )},
                        )
                    lookup.assert_not_called()
                    self.assertIsNone(reply.presentation)
                    self.assertEqual(self.search_queries(), [])
                    self.assertEqual(self.backend.revision, revision)
                    self.assertEqual(self.backend.selected_draft, draft)
                    self.assertTrue(self.backend.route_confirmed and self.backend.quote_active
                                    and self.backend.confirmation_active)
                    for slot, candidates in before.items():
                        self.assertIs(self.backend.candidates[slot], candidates)
                    self.assertEqual(self.backend.bookings, [])

    def test_unclear_offer_edit_asks_only_for_the_named_endpoint(self):
        for slot, role, other_role in (("pickup", "đón", "đến"), ("dropoff", "đến", "đón")):
            with self.subTest(slot=slot):
                self.setUp()
                self.backend.candidates = {
                    name: {"candidates": [{"candidate_id": str(uuid4()), "label": place}]}
                    for name, place in (("pickup", "Hồ Gươm"), ("dropoff", "Ga Hà Nội"))
                }
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                wording = f"Vâng, nhưng chuyển điểm {role} qua chỗ khác giúp tôi."
                _, reply = self.send(
                    wording, intent="CONTINUE", action="UNCLEAR",
                    **booking_meaning("CONDITIONAL", "BOOKING_OFFER", wording),
                    route_updates={role_slot: address_update("UNCLEAR", evidence=wording)
                                   if role_slot == slot else address_update() for role_slot in ("pickup", "dropoff")},
                )
                self.assertEqual(reply.clarification, slot)
                self.assertIn(f"điểm {role}", reply.text)
                self.assertNotIn(f"điểm {other_role}", reply.text)
                self.assertIsNone(reply.presentation)
                self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id))
                text = "Vâng, đặt chuyến lúc nãy đi."
                _, repeated = self.send(text, action="CONFIRM", **booking_meaning("AFFIRM", "BOOKING_OFFER", text))
                self.assertEqual(repeated.text, reply.text)
                self.assertIsNone(repeated.presentation)
                self.assertEqual(self.search_queries(), [])
                self.assertEqual(self.backend.revision, 0)
                self.assertTrue(self.backend.route_confirmed and self.backend.quote_active
                                and self.backend.confirmation_active)
                self.assertEqual(self.backend.bookings, [])

                other = "dropoff" if slot == "pickup" else "pickup"
                retained = self.backend.candidates[other]
                _, repeated = self.send(
                    text, action="CONTINUE", **booking_meaning("AFFIRM", "BOOKING_OFFER", text),
                    route_updates={slot: address_update("SET", query="chuyến lúc nãy", evidence=text),
                                   other: address_update()},
                )
                self.assertEqual(repeated.clarification, slot)
                self.assertIsNone(repeated.presentation)
                self.assertEqual(self.search_queries(), [])
                self.assertEqual(self.backend.bookings, [])

                address = "Tràng Tiền"
                _, corrected = self.send(
                    address, action="CONTINUE", **booking_meaning(),
                    route_updates={slot: address_update("SET", query=address, evidence=address),
                                   other: address_update()},
                )
                self.assertEqual(self.search_queries(), [(slot.upper(), address)])
                self.assertIs(self.backend.candidates[other], retained)
                self.assertEqual(corrected.presentation.binding["purpose"], "ROUTE")
                self.assertFalse(self.backend.confirmation_active)
                self.assertEqual(self.backend.bookings, [])

    def test_offer_route_correction_rechecks_offer_after_interpretation(self):
        scope, offer = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
        newer_confirmation = str(uuid4())

        def replace_offer(text, context):
            self.backend.confirmation_id = newer_confirmation
            return self.interpret(text, context)

        wording = "Đổi điểm đến sang Tràng Tiền nhé."
        with patch.object(self.graph, "_interpret", replace_offer):
            _, reply = self.send(
                wording, intent="CONTINUE", action="CONTINUE", **booking_meaning(),
                route_updates={"pickup": address_update(),
                               "dropoff": address_update("SET", query="Tràng Tiền", evidence=wording)},
            )
        self.assertIsNone(reply.presentation)
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.bookings, [])
        latest = self.graph.screen_booking_reply(scope, self.backend.revision, newer_confirmation)
        self.assertEqual(latest.presentation.binding["confirmation_request_id"], newer_confirmation)

    def booking_edit_slot_proposal(self):
        wording = "Đổi tuyến, hình như từ Công viên Thống Nhất đến Bưu điện Hà Nội."
        turn, proposal = self.send(
            wording, intent="BOOK", action="CONTINUE", pickup="Công viên Thống Nhất", dropoff="Bưu điện Hà Nội",
            **booking_meaning(context_edit=wording),
        )
        self.assertEqual(proposal.presentation.binding["purpose"], "ROUTE_SLOTS")
        self.assertEqual(self.search_queries(), [])
        self.assertTrue(self.backend.confirmation_active)
        return turn, proposal

    def test_active_route_slot_confirmation_takes_precedence_over_old_booking_offer(self):
        for target, intent in (("ROUTE_SLOTS", "CONTINUE"), ("BOOKING_OFFER", "OTHER")):
            with self.subTest(target=target, intent=intent):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                turn, proposal = self.booking_edit_slot_proposal()
                self.play(turn, proposal)

                with patch.object(self.graph, "_interpret", wraps=self.graph._interpret) as interpret:
                    _, reply = self.send("Đúng rồi", intent=intent, action="CONFIRM",
                                         **booking_meaning("AFFIRM", target, "Đúng rồi"))

                self.assertEqual(self.search_queries(), [
                    ("PICKUP", "Công viên Thống Nhất"), ("DROPOFF", "Bưu điện Hà Nội"),
                ])
                self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
                self.assertFalse(self.backend.route_confirmed)
                self.assertFalse(self.backend.confirmation_active)
                self.assertEqual(self.backend.bookings, [])
                context = interpret.call_args.args[1]
                self.assertEqual(context["waiting_for"], "ROUTE_SLOTS")
                self.assertEqual(context["question"], proposal.text)
                self.assertIsNone(context["current_offer"])

    def test_scoped_route_assent_consumes_only_the_played_proposal(self):
        for wording, rider, operation, category in (
            ("Đúng rồi.", "SELF", "KEEP", None),
            ("Chính xác.", "OTHER", "KEEP", None),
            ("Tôi đồng ý.", None, "UNCLEAR", None),
            ("Xác nhận tuyến.", "OTHER", "SET", "CAR"),
        ):
            with self.subTest(operation=operation, rider=rider):
                self.backend = Replay()
                self.graph = self.make_graph()
                turn, proposal = self.lookup_proposal()
                self.play(turn, proposal)
                with patch("src.agents.voice_booking_graph.instant") as trace:
                    _, resolved = self.send(wording, action="CONFIRM", booking_for=rider, **booking_meaning(
                        "AFFIRM", "ROUTE_SLOTS", wording, operation=operation, category=category,
                        vehicle_evidence=wording if operation != "KEEP" else None,
                    ))

                self.assertEqual(self.search_queries(), [("PICKUP", "Nhà Hát Lớn Hà Nội"), ("DROPOFF", "Ga Hà Nội")])
                self.assertEqual(resolved.presentation.binding["purpose"], "ROUTE")
                self.assertEqual(self.backend.booking_for, "SELF")
                self.assertIsNone(self.graph._calls[self.call].preferred_vehicle)
                self.assertEqual(self.backend.receipts, [])
                self.assert_lookup_did_not_commit()
                trace.assert_any_call("graph.slot_proposal.answer", proposal_present=True, playback_ack=True,
                                      rider_field_present=rider is not None, vehicle_edit_labeled=operation != "KEEP",
                                      ignored_unrelated_fields=True, scoped_conflict=False, eligible=True)

    def test_route_assent_with_unrelated_fields_still_requires_playback(self):
        turn, proposal = self.lookup_proposal()
        wording = "Đúng rồi."
        meaning = booking_meaning("AFFIRM", "ROUTE_SLOTS", wording, operation="UNCLEAR", vehicle_evidence=wording)
        repeat, reply = self.send(wording, action="CONFIRM", booking_for="OTHER", **meaning)
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE_SLOTS")
        self.assertEqual(self.search_queries(), [])
        self.assertFalse(self.graph.playback_finished(turn, uuid4(), proposal.presentation))
        self.play(repeat, reply)
        self.send(wording, action="CONFIRM", booking_for="OTHER", **meaning)
        self.assertEqual(len(self.search_queries()), 2)
        self.assertEqual(self.backend.booking_for, "SELF")
        self.assert_lookup_did_not_commit()

    def test_route_assent_does_not_apply_old_pair_when_turn_also_requests_an_edit(self):
        for wording, rider, operation, category, evidence in (
            ("Đúng rồi, nhưng chuyến này đặt hộ cho mẹ.", "OTHER", "KEEP", None, None),
            ("Đúng rồi, nhưng đổi sang ô tô.", None, "SET", "CAR", "đổi sang ô tô"),
        ):
            with self.subTest(operation=operation):
                self.backend = Replay()
                self.graph = self.make_graph()
                turn, proposal = self.lookup_proposal()
                self.play(turn, proposal)
                with patch("src.agents.voice_booking_graph.instant") as trace:
                    _, reply = self.send(wording, action="CONFIRM", booking_for=rider, **booking_meaning(
                        "AFFIRM", "ROUTE_SLOTS", wording, operation=operation, category=category,
                        vehicle_evidence=evidence,
                    ))
                self.assertIsNone(reply.presentation)
                trace.assert_any_call("graph.slot_proposal.invalidated.competing_edit")
                self.send("Đúng rồi.", action="CONFIRM")
                self.assertEqual(self.search_queries(), [])
                self.assertEqual(self.backend.booking_for, "SELF")
                self.assert_lookup_did_not_commit()

    def test_conflicting_route_consent_requires_fresh_clarification_regardless_of_other_fields(self):
        for act in ("REJECT", "CONDITIONAL"):
            for rider in (None, "OTHER"):
                with self.subTest(act=act, rider=rider):
                    self.backend = Replay()
                    self.graph = self.make_graph()
                    turn, proposal = self.lookup_proposal()
                    self.play(turn, proposal)
                    wording = "Đúng rồi."
                    with patch("src.agents.voice_booking_graph.instant") as trace:
                        _, reply = self.send(wording, action="CONFIRM", booking_for=rider,
                                             **booking_meaning(act, "ROUTE_SLOTS", wording))

                    self.assertEqual(self.search_queries(), [])
                    self.assertEqual(reply.presentation.binding["purpose"], "ROUTE_SLOTS")
                    trace.assert_any_call("graph.slot_proposal.answer", proposal_present=True, playback_ack=True,
                                          rider_field_present=rider is not None, vehicle_edit_labeled=False,
                                          ignored_unrelated_fields=rider is not None, scoped_conflict=True,
                                          eligible=False)
                    self.assert_lookup_did_not_commit()

    def test_incomplete_route_edit_requires_scoped_playback_and_assent(self):
        wording = "Tôi muốn sửa tuyến. Hình như phải đi từ Nhà Hát Lớn Hà Nội đến Ga Hà Nội."
        for route_fields in (
            {"pickup": "Nhà Hát Lớn Hà Nội", "dropoff": "Ga Hà Nội", **booking_meaning()},
            {"evidence": None, **booking_meaning(context_edit="Tôi muốn sửa tuyến")},
        ):
            with self.subTest(context_edit=route_fields["offer_context_edit"]):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                _, proposal = self.send(wording, intent="BOOK", action="CONTINUE", **route_fields)
                self.assertIsNotNone(proposal.presentation)
                self.assertEqual(proposal.presentation.binding["purpose"], "ROUTE_SLOTS")
                self.assertIn("Bác muốn đổi tuyến", proposal.text)
                self.assertEqual(self.search_queries(), [])
                self.assertTrue(self.backend.confirmation_active)

                assent = booking_meaning("AFFIRM", "ROUTE_SLOTS", "Đúng rồi.")
                turn, repeated = self.send("Đúng rồi.", intent="CONTINUE", action="CONFIRM", **assent)
                self.assertEqual(self.search_queries(), [])
                self.assertEqual(repeated.presentation.binding["purpose"], "ROUTE_SLOTS")
                self.play(turn, repeated)
                _, updated = self.send("Đúng rồi.", intent="CONTINUE", action="CONFIRM", **assent)
                self.assertEqual(self.search_queries(), [("PICKUP", "Nhà Hát Lớn Hà Nội"), ("DROPOFF", "Ga Hà Nội")])
                self.assertEqual(updated.presentation.binding["purpose"], "ROUTE")
                self.assertFalse(self.backend.confirmation_active)
                self.assertEqual(self.backend.bookings, [])

    def test_route_restatement_with_missing_edit_evidence_cannot_invalidate_offer(self):
        scope, offer = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
        wording = "Hồ Gươm là điểm đón và Ga Hà Nội là điểm đến, đúng không?"
        _, reply = self.send(wording, intent="CONTINUE", action="CONTINUE", pickup="Hồ Gươm", dropoff="Ga Hà Nội",
                             **booking_meaning())
        self.assertEqual(reply.clarification, "route_slots")
        self.assertIsNone(reply.presentation)
        _, repeated = self.send("Đúng rồi.", intent="CONTINUE", action="CONFIRM",
                                **booking_meaning("AFFIRM", "ROUTE_SLOTS", "Đúng rồi."))
        self.assertIsNone(repeated.presentation)
        self.assertEqual(self.search_queries(), [])
        self.assertTrue(self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def test_unresolved_booking_edit_keeps_slot_question_active_until_corrected(self):
        scope, offer = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
        wording = "Tôi muốn đổi điểm đón."
        _, question = self.send(wording, intent="BOOK", action="UNCLEAR", **booking_meaning(context_edit=wording))

        self.assertEqual(question.clarification, "route_slots")
        self.assertIsNone(question.presentation)
        with patch.object(self.graph, "_interpret", wraps=self.graph._interpret) as interpret:
            _, repeated = self.send("Đúng rồi", intent="OTHER", action="CONFIRM",
                                    **booking_meaning("AFFIRM", "BOOKING_OFFER", "Đúng rồi"))

        self.assertEqual(repeated.clarification, "route_slots")
        self.assertIsNone(repeated.presentation)
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.bookings, [])
        context = interpret.call_args.args[1]
        self.assertEqual(context["waiting_for"], "ROUTE_SLOTS")
        self.assertEqual(context["question"], question.text)
        self.assertIsNone(context["current_offer"])

        _, corrected = self.send("Điểm đón là Tràng Tiền", pickup="Tràng Tiền")
        self.assertEqual(self.search_queries(), [("PICKUP", "Tràng Tiền")])
        self.assertIsNone(corrected.presentation)
        self.assertEqual(corrected.clarification, "dropoff")
        self.assertFalse(self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def test_automatic_screen_readback_cannot_override_active_route_slot_question(self):
        scope, old = self.screen_booking()
        turn, proposal = self.booking_edit_slot_proposal()

        self.assertFalse(self.graph.screen_booking_playback_finished(scope, uuid4(), old.presentation))
        self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id))
        self.assertEqual(self.backend.receipts, [])
        self.play(turn, proposal)
        _, reply = self.send("Đúng rồi", action="CONFIRM", **booking_meaning("AFFIRM", "ROUTE_SLOTS", "Đúng rồi"))
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(self.backend.bookings, [])

    def test_new_screen_offer_is_not_suppressed_by_an_old_route_slot_question(self):
        for revision_delta in (0, 1):
            with self.subTest(revision_delta=revision_delta):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, old = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), old.presentation))
                wording = "Tôi muốn sửa hành trình, hình như từ Nhà Hát Lớn Hà Nội đến Ga Hà Nội"
                _, question = self.send(wording, pickup="Nhà Hát Lớn Hà Nội", dropoff="Ga Hà Nội",
                                        **booking_meaning(context_edit=wording))
                self.assertEqual(question.presentation.binding["purpose"], "ROUTE_SLOTS")
                self.backend.revision += revision_delta
                self.backend.confirmation_id = str(uuid4())
                fresh = self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id)
                self.assertIsNotNone(fresh)
                self.assertNotEqual(fresh.presentation.binding, old.presentation.binding)
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), fresh.presentation))
                self.assertEqual(self.backend.bookings, [])
                _, booked = self.send("Có", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có"))
                self.assertIn("Mã chuyến đang hiện trên màn hình", booked.text)

    def test_screen_summary_interrupted_before_drain_cannot_authorize_booking(self):
        scope, reply = self.screen_booking()
        self.graph.discard_playback(self.call)
        self.assertFalse(self.graph.screen_booking_playback_finished(scope, uuid4(), reply.presentation))
        self.send("Tôi đồng ý", action="CONFIRM")
        self.assertEqual(self.backend.receipts, [])
        self.assertEqual(self.backend.bookings, [])

    def test_unclear_or_conflicting_intent_reprompts_current_booking_without_reusing_ack(self):
        scope, spoken_summary = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), spoken_summary.presentation))

        turn, retry = self.send("Bác nói lại giúp tôi", intent="OTHER", action="UNCLEAR")
        self.assertEqual(retry.presentation.binding, spoken_summary.presentation.binding)
        self.assertEqual(self.backend.bookings, [])
        self.play(turn, retry)

        turn, retry = self.send("Bác nhắc lại giúp tôi, tôi chưa nghe rõ", intent="OTHER", action="CONTINUE")
        self.assertEqual(retry.presentation.binding, spoken_summary.presentation.binding)
        self.assertEqual(self.backend.bookings, [])
        _, retry = self.send("Dạ, tôi đồng ý", intent="OTHER", action="CONFIRM", **booking_meaning("UNCLEAR", "UNKNOWN"))
        self.assertEqual(retry.presentation.binding, spoken_summary.presentation.binding)
        self.assertEqual(self.backend.bookings, [])

        self.graph.discard_playback(self.call)
        with patch.object(self.graph, "_interpret", wraps=self.graph._interpret) as interpret:
            turn, retry = self.send("Tôi đồng ý", intent="CONTINUE", action="CONFIRM")
            self.assertEqual(interpret.call_args.args[1]["waiting_for"], "BOOKING")
        self.assertEqual(self.backend.bookings, [])
        self.play(turn, retry)
        last, booked = self.send("Tôi đồng ý", intent="CONTINUE", action="CONFIRM")
        self.assertIn("Mã chuyến đang hiện trên màn hình", booked.text)
        self.assertIsNone(self.graph.run(last))
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_unstarted_screen_offer_can_be_discarded_and_retried_with_new_identity(self):
        scope, old = self.screen_booking()
        self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id))
        self.graph.discard_screen_booking_offer(scope, old.presentation)
        _, retry = self.screen_booking()
        self.assertFalse(self.graph.screen_booking_playback_finished(scope, uuid4(), old.presentation))
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), retry.presentation))
        self.assertEqual(len(self.backend.receipts), 1)

    def test_requote_at_same_revision_rejects_stale_screen_summary_ack(self):
        scope, old = self.screen_booking()
        self.backend.confirmation_id = str(uuid4())
        self.assertFalse(self.graph.screen_booking_playback_finished(scope, uuid4(), old.presentation))
        self.assertEqual(self.backend.receipts, [])
        self.send("Tôi đồng ý", action="CONFIRM")
        self.assertEqual(self.backend.bookings, [])

    def test_screen_readback_does_not_duplicate_graph_owned_booking_summary(self):
        turn, route = self.send(
            "Đặt xe máy từ Hồ Gươm đến Ga Hà Nội",
            intent="BOOK", pickup="Hồ Gươm", dropoff="Ga Hà Nội", vehicle="MOTORBIKE",
        )
        self.play(turn, route)
        turn, summary = self.send("Đúng tuyến rồi", action="CONFIRM")
        scope = VoiceScope(self.customer, self.call, self.backend.epoch)
        confirmation = self.backend.confirmation(scope, self.backend.confirmation_id)
        self.assertIn(confirmation["spoken_summary"], summary.text)
        self.assertNotIn(confirmation["summary_text"], summary.text)
        self.assertEqual(summary.presentation.binding["summary_hash"], confirmation["summary_hash"])
        turn, summary = self.send("Đúng tuyến rồi", action="CONFIRM")
        self.assertIn(confirmation["spoken_summary"], summary.text)
        self.assertNotIn(confirmation["summary_text"], summary.text)
        self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id))
        self.play(turn, summary)
        self.send("Tôi đồng ý", action="CONFIRM")
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_graph_trace_has_fixed_outcomes_and_counts_without_dialogue_content(self):
        with patch("src.agents.voice_booking_graph.instant") as metric:
            self.send("Đón ở Nhà Hát Lớn Hà Nội", intent="BOOK", pickup="Nhà Hát Lớn Hà Nội")
            self.send("Giữ riêng", intent="unknown-intent-from-model", pickup="not-in-utterance")
        stages = [(args[0], fields) for args, fields in metric.call_args_list]
        self.assertIn(("graph.decision.BOOK.ABSENT", {
            "accepted": True, "has_pickup": True, "has_dropoff": False, "choice_requested": False,
        }), stages)
        self.assertIn(("graph.slot_check.accept.roles_match", {"has_proposal": False}), stages)
        self.assertIn(("graph.reply.missing_dropoff", {
            "pickup_count": 1, "dropoff_count": 0, "offered_count": 0,
        }), stages)
        self.assertIn(("graph.reply_state", {"has_reply": True, "handoff": False, "repeated": True}), stages)
        self.assertIn(("graph.decision.ABSENT.UNCLEAR", {
            "accepted": False, "has_pickup": False, "has_dropoff": False, "choice_requested": False,
        }), stages)
        self.assertTrue(all(type(value) in (int, float, bool) for _, fields in stages for value in fields.values()))
        self.assertNotIn("Nhà Hát Lớn Hà Nội", repr(stages))
        self.assertNotIn("unknown-intent-from-model", repr(stages))
        self.assertNotIn("not-in-utterance", repr(stages))

    def test_graph_inspector_only_receives_validated_place_fields_and_local_state(self):
        option_id = str(uuid4())
        with patch("src.agents.voice_booking_graph.detail") as inspect:
            self.send("Đón ở Nhà Hát Lớn Hà Nội", intent="BOOK", pickup="Nhà Hát Lớn Hà Nội")
            self.send("Tra chuyến DEMO-17", intent="LOOKUP", booking_code="DEMO-17", **booking_meaning(
                operation="REFERENCE", option_id=option_id, vehicle_evidence="DEMO-17",
            ))
            self.send("Câu riêng", intent="unknown-intent-from-model", pickup="not-in-utterance")
            self.send("Số 9876", action="CONTINUE", candidate_number=9876)
        events = [(args[0], fields) for args, fields in inspect.call_args_list]
        self.assertIn(("graph.decision_detail", {
            "intent": "BOOK", "action": "ABSENT", "accepted": True, "pickup": "Nhà Hát Lớn Hà Nội",
        }), events)
        self.assertIn(("graph.decision_detail", {"intent": "ABSENT", "action": "UNCLEAR", "accepted": False}), events)
        self.assertIn(("graph.slot_detail", {
            "outcome": "accept", "reason": "roles_match", "pickup": "Nhà Hát Lớn Hà Nội",
        }), events)
        self.assertTrue(any(stage == "graph.state_detail" and data["clarification"] == "dropoff" for stage, data in events))
        self.assertTrue(all(type(value) in (str, int, bool) for _, fields in events for value in fields.values()))
        for private in ("Đón ở Nhà Hát Lớn Hà Nội", "DEMO-17", "unknown-intent-from-model", "not-in-utterance", "9876", option_id):
            self.assertNotIn(private, repr(events))

    def test_canonical_adapter_rejects_lookup_only_presentation_without_database_access(self):
        turn = FinalTurn(self.customer, self.call, 0, uuid4(), "Đúng rồi")
        presentation = Presentation(0, {"purpose": "ROUTE_SLOTS"})
        backend = GsmVoiceBackend()
        attempts = ((backend.present, (uuid4(), presentation)), (backend.confirm, (presentation, uuid4())))
        with patch("src.services.voice_booking.gsm_backend.connect") as connect:
            for operation, args in attempts:
                with self.subTest(operation=operation.__name__):
                    with self.assertRaises(GsmError) as rejected:
                        operation(turn, *args)
                    self.assertEqual(rejected.exception.data["code"], "CONSENT_PROOF_REQUIRED")
            connect.assert_not_called()

    def route(self, intent="BOOK"):
        return self.send(
            "Hồ Gươm đến Ga Hà Nội", intent=intent, pickup="Hồ Gươm", dropoff="Ga Hà Nội",
        )

    def test_retained_gps_draft_is_read_back_before_quote_and_requires_audio_proof(self):
        selected_pickup = {"place_ref": "existing-draft"}
        choices = [
            {"candidate_id": str(uuid4()), "label": name, "address": address}
            for name, address in (
                ("Điểm gần thiết bị 1", {"place_ref": "near-first"}),
                ("Điểm gần thiết bị 2", {"place_ref": "near-second"}),
                ("Nhà Hát Lớn Hà Nội", selected_pickup),
            )
        ]
        self.backend.selected_draft["pickup"] = selected_pickup
        self.backend.candidates["pickup"] = {"candidates": choices}
        self.backend.candidates["dropoff"] = {
            "candidates": [{"candidate_id": str(uuid4()), "label": "Ga Hà Nội"}],
        }

        _, first = self.send("Tôi muốn đặt xe", intent="BOOK")
        self.assertEqual(first.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(first.presentation.binding["pickup_candidate_id"], choices[-1]["candidate_id"])
        self.assertIn("Nhà Hát Lớn Hà Nội", first.text)
        self.assertFalse(self.backend.route_confirmed)

        turn, repeated = self.send("Đúng rồi", action="CONFIRM")
        self.assertFalse(self.backend.quote_active)
        self.play(turn, repeated)
        _, fare = self.send("Dạ đúng rồi ạ", action="CONFIRM")
        self.assertTrue(self.backend.route_confirmed)
        self.assertIn("hai mươi chín nghìn,", fare.text)
        self.assertEqual(self.backend.bookings, [])

    def test_played_route_repeats_the_bound_names_on_bare_ordinal_or_explicit_route_recall(self):
        for words, interpretation in (
            ("Số hai.", {"route_updates": {"pickup": address_update("SELECT", number=2, evidence="Số hai"),
                                          "dropoff": address_update()}}),
            ("Lựa chọn thứ hai.", {"route_updates": {"pickup": address_update(),
                                                     "dropoff": address_update("SELECT", number=2, evidence="Lựa chọn thứ hai")}}),
            ("Nhắc lại tuyến đường giúp tôi.", {"action": "RECALL_CHOICES",
                                               "route_updates": {"pickup": address_update(), "dropoff": address_update()}}),
        ):
            with self.subTest(words=words):
                self.setUp()
                turn, route = self.route()
                self.play(turn, route)
                saved = deepcopy(self.backend.tool("read_call", {}))
                start = len(self.backend.commands)
                again, repeated = self.send(words, intent="CONTINUE", **interpretation)
                self.assertEqual(repeated.text, route.text)
                self.assertEqual(repeated.presentation, route.presentation)
                self.assertEqual({name for name, _ in self.backend.commands[start:]}, {"read_call"})
                self.assertEqual(self.backend.tool("read_call", {}), saved)
                self.assertFalse(self.graph.playback_finished(turn, uuid4(), route.presentation))
                turn, unplayed = self.send("Đúng rồi.", action="CONFIRM")
                self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)
                self.assertFalse(self.graph.playback_finished(again, uuid4(), repeated.presentation))
                self.play(turn, unplayed)
                _, prices = self.send("Đúng rồi.", action="CONFIRM")
                self.assertEqual(prices.clarification, "vehicle")
                self.assertTrue(self.backend.route_confirmed and self.backend.quote_active)
                self.assertFalse(self.backend.bookings)

    def test_heard_singleton_and_late_unclear_ordinal_still_require_route_and_booking_consent(self):
        _, old, gps, _ = self.failed_pickup_then_gps_suggestions()
        self.backend.candidates["pickup"]["candidates"] = [gps, old]
        turn, menu = self.send("Tôi muốn đặt xe.", intent="BOOK")
        self.play(turn, menu)
        turn, route = self.send("Số một.", intent="CONTINUE", action="CONFIRM", **booking_meaning(), route_updates={
            "pickup": address_update("SELECT", number=1, evidence="Số một"), "dropoff": address_update()})
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], gps["candidate_id"])
        self.play(turn, route)
        turn, repeated = self.send("Số hai.", intent="CONTINUE", action="UNCLEAR", **booking_meaning(), route_updates={
            "pickup": address_update("UNCLEAR", evidence="Số hai."), "dropoff": address_update()})
        self.assertEqual(repeated.presentation, route.presentation)
        self.assertEqual(repeated.text, route.text)
        self.assertFalse(self.backend.route_confirmed or self.backend.quote_active)
        self.play(turn, repeated)
        _, prices = self.send("Đúng rồi.", action="CONFIRM")
        self.assertEqual(prices.clarification, "vehicle")
        _, offer = self.send("Chọn xe máy.", vehicle="MOTORBIKE")
        self.assertEqual(offer.presentation.binding["purpose"], "BOOKING")
        turn, unplayed = self.send("Có.", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có."))
        self.assertFalse(self.backend.bookings)
        self.play(turn, unplayed)
        with patch.object(self.graph, "_verify_booking_consent", return_value="AUTHORIZE"):
            self.send("Có.", **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có."))
        self.assertEqual(len(self.backend.bookings), 1)

    def test_an_uncertain_or_nonordinal_answer_on_a_played_route_uses_normal_interpretation(self):
        for text in ("Tôi chưa rõ.", "Số hai?", "Bà."):
            with self.subTest(text=text):
                self.setUp()
                turn, route = self.route()
                self.play(turn, route)
                count = self.nlu_count
                _, reply = self.send(text, intent="CONTINUE", action="UNCLEAR", **booking_meaning(), route_updates={
                    "pickup": address_update("UNCLEAR", evidence=text), "dropoff": address_update()})
                self.assertEqual(self.nlu_count, count + 1)
                self.assertEqual(reply.presentation, route.presentation)
                self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_an_ordinal_without_a_current_played_route_uses_normal_interpretation(self):
        for context in ("unplayed", "paused", "changed_revision", "changed_binding"):
            with self.subTest(context=context):
                self.setUp()
                turn, route = self.route()
                if context != "unplayed":
                    self.play(turn, route)
                if context == "paused":
                    self.send("Khoan đã.")
                elif context == "changed_revision":
                    self.backend.revision += 1
                elif context == "changed_binding":
                    self.backend.candidates["pickup"]["candidates"][0]["candidate_id"] = str(uuid4())
                count = self.nlu_count
                _, result = self.send("Số hai.", intent="BOOK", route_updates={
                    "pickup": address_update("SELECT", number=2, evidence="Số hai"), "dropoff": address_update()})
                self.assertGreater(self.nlu_count, count)
                self.assertNotEqual(result.presentation, route.presentation)
                self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_route_readback_reduces_spoken_suffix_without_changing_bound_candidate_ids(self):
        labels = {
            "pickup": "Nhà Hát Lớn, Tràng Tiền, Hoàn Kiếm, Hà Nội, Việt Nam",
            "dropoff": "Hồ Gươm, Hàng Trống, Hoàn Kiếm, Hà Nội, Việt Nam",
        }
        ids = {slot: str(uuid4()) for slot in labels}
        self.backend.candidates = {
            slot: {"candidates": [{"candidate_id": ids[slot], "label": label}]}
            for slot, label in labels.items()
        }
        _, reply = self.send("Tôi muốn đặt xe", intent="BOOK")
        self.assertIn("Đón tại Nhà Hát Lớn, đến Hồ Gươm.", reply.text)
        self.assertNotIn("Việt Nam", reply.text)
        for slot, candidate_id in ids.items():
            self.assertEqual(reply.presentation.binding[f"{slot}_candidate_id"], candidate_id)
            self.assertEqual(self.backend.candidates[slot]["candidates"][0]["label"], labels[slot])

    def test_fare_answers_directly_without_changing_booking_state(self):
        self.backend.quote_active = self.backend.confirmation_active = True
        _, fare = self.send("Hỏi giá xe máy từ Hồ Gươm đến Ga Hà Nội", intent="FARE",
                            pickup="Hồ Gươm", dropoff="Ga Hà Nội", vehicle="MOTORBIKE")
        self.assertIn("hai mươi chín nghìn đồng", fare.text)
        self.assertNotIn("chọn", fare.text.casefold())
        self.assertIsNone(fare.presentation)
        self.assertEqual(self.backend.fare_searches, ["Hồ Gươm", "Ga Hà Nội"])
        self.assertEqual(self.backend.fare_estimates[0][2], "MOTORBIKE")
        self.assertEqual(self.backend.revision, 0)
        self.assertTrue(self.backend.quote_active)
        self.assertTrue(self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])
        self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
        _, followup = self.send("Xe máy", intent="CONTINUE", action="CONTINUE", vehicle="MOTORBIKE")
        self.assertIsNone(followup.presentation)
        self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})

    def test_current_screen_quote_answers_price_then_prepares_spoken_vehicle_selection(self):
        self.backend.route_confirmed = self.backend.quote_active = True
        self.backend.selected_draft = {
            "pickup": {"display_address": "Hồ Gươm"},
            "dropoff": {"display_address": "Ga Hà Nội"},
        }
        _, fare = self.send("Xe máy giá bao nhiêu?", intent="FARE", vehicle="MOTORBIKE")
        self.assertIn("Báo giá hiện tại", fare.text)
        self.assertIn("hai mươi chín nghìn đồng", fare.text)
        self.assertIsNone(fare.presentation)
        self.assertEqual(self.backend.fare_estimates, [])
        self.assertFalse(self.backend.confirmation_active)

        _, offer = self.send("Chọn xe máy giúp tôi", intent="CONTINUE", **booking_meaning(
            operation="SET", category="MOTORBIKE", vehicle_evidence="xe máy",
        ))
        self.assertEqual(offer.presentation.binding["purpose"], "BOOKING")
        self.assertEqual(self.backend.selected_option_id, self.backend.option_id)
        self.assertEqual(self.backend.bookings, [])
        self.assertNotIn("quote_ride", [name for name, _ in self.backend.commands])

    def test_vehicle_fare_question_suspends_played_booking_until_fresh_confirmation(self):
        self.backend.vehicle_category = "CAR"
        turn, route = self.route()
        self.play(turn, route)
        self.send("Đúng rồi", action="CONFIRM")
        turn, booking = self.send("Chọn ô tô", intent="CONTINUE", **booking_meaning(
            operation="SET", category="CAR", vehicle_evidence="ô tô",
        ))
        self.play(turn, booking)
        snapshot = self.backend.tool("read_call", {})
        self.backend.commands.clear()

        with patch.object(self.backend, "fare_estimate", return_value=[{
            "vehicle_category": "MOTORBIKE", "service_name": "Xe máy", "fare_vnd": 18000,
        }]) as estimate:
            _, fare = self.send("Tôi chỉ muốn hỏi giá xe máy từ Hồ Gươm đến Ga Hà Nội.",
                                intent="FARE", pickup="Hồ Gươm", dropoff="Ga Hà Nội", **booking_meaning(
                                    operation="SET", category="MOTORBIKE", vehicle_evidence="xe máy",
                                ))
            self.assertIn("xe máy khoảng mười tám nghìn đồng", fare.text)
            self.assertIsNone(fare.presentation)
            self.assertEqual(estimate.call_args.args[-1], "MOTORBIKE")

            _, followup = self.send("Còn giá ô tô thì sao?", intent="CONTINUE", **booking_meaning(
                operation="SET", category="CAR", vehicle_evidence="ô tô",
            ))
            self.assertIsNone(followup.presentation)
            self.assertEqual(estimate.call_args.args[-1], "CAR")
            _, stray_yes = self.send("Có", intent="CONTINUE", action="CONFIRM", **booking_meaning(
                "AFFIRM", "BOOKING_OFFER", "Có",
            ))
            self.assertIsNone(stray_yes.presentation)
            self.assertEqual(estimate.call_count, 2)
        self.assertEqual(self.backend.tool("read_call", {}), snapshot)
        self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
        self.assertEqual(self.backend.bookings, [])

        turn, resumed = self.send("Quay lại đặt ô tô ban đầu", intent="BOOK", **booking_meaning())
        self.assertEqual(resumed.presentation.binding, booking.presentation.binding)
        self.assertEqual(self.backend.bookings, [])
        self.play(turn, resumed)
        self.send("Có, đặt chuyến này", intent="CONTINUE", action="CONFIRM", **booking_meaning(
            "AFFIRM", "BOOKING_OFFER", "Có, đặt chuyến này",
        ))
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_only_a_clear_decline_disables_the_current_booking_offer(self):
        for text, played, declined in (
            ("Thôi, đừng đặt chuyến này.", True, True),
            ("Thôi, đừng đặt chuyến này.", False, False),
            ("Dừng yêu cầu đặt xe.", False, True),
            ("Khỏi đặt nhé", True, True),
            ("Tôi không đồng ý đặt chuyến này.", True, True),
            ("Không.", True, True),
            ("Không.", False, False),
            ("Không, đặt xe.", True, False),
            ("Không. Đặt chuyến này.", True, False),
            ("Không chọn ô tô.", True, False),
            ("Đừng đặt chuyến này nếu giá tăng.", True, False),
            ("Đừng đặt chuyến này?", True, False),
            ('Cô ấy bảo "đừng đặt chuyến này".', True, False),
        ):
            with self.subTest(text=text, played=played):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                if played:
                    self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                _, reply = self.send(text, intent="CONTINUE", **booking_meaning("REJECT", "BOOKING_OFFER", text))
                self.assertEqual(self.backend.confirmation_active, not declined)
                self.assertTrue(self.backend.quote_active and self.backend.route_confirmed)
                self.assertEqual(self.backend.revision, 0)
                self.assertEqual(self.backend.bookings, [])
                if declined:
                    self.assertIn("đã dừng", reply.text)
                    self.assertIsNone(reply.presentation)
                    self.assertIsNone(self.graph.screen_booking_reply(scope, 0, self.backend.confirmation_id))
                else:
                    self.assertNotIn("đã dừng", reply.text)

    def test_direct_voice_asks_for_house_number_and_area_when_pin_is_unverified(self):
        query = "02 Lê Văn Thêm"
        for intent, transcript in (("BOOK", f"Đặt xe đón tôi ở {query}"),
                                   ("FARE", f"Hỏi giá từ {query} đến Ga Hà Nội")):
            with self.subTest(intent=intent):
                self.backend = Replay()
                original_tool = self.backend.tool
                failure = GsmError(422, "ADDRESS_NUMBER_UNVERIFIED", "Synthetic provider message", "CLARIFY")

                def search(name, arguments):
                    if name == "search_address":
                        raise failure
                    return original_tool(name, arguments)

                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: search)
                with patch.object(self.backend, "fare_candidates", side_effect=failure):
                    _, reply = self.send(transcript, intent=intent, pickup=query,
                                         dropoff="Ga Hà Nội" if intent == "FARE" else None)
                self.assertIn("chưa xác minh được số nhà", reply.text)
                self.assertIn("phường, xã hoặc khu vực", reply.text)
                self.assertIsNone(reply.presentation)
                self.assertEqual(self.backend.revision, 0)
                self.assertEqual(self.backend.fare_estimates, [])

    def test_fare_only_asks_to_disambiguate_the_address_with_multiple_matches(self):
        choices = [
            {"candidate_id": str(uuid4()), "label": f"Hồ Hoàn Kiếm, {ward}", "address": {"ward": ward}}
            for ward in ("Hàng Trống", "Yên Phụ")
        ]
        lookup = self.backend.fare_candidates
        with patch.object(self.backend, "fare_candidates",
                          side_effect=lambda turn, rev, query: choices if query == "Hồ Hoàn Kiếm"
                          else lookup(turn, rev, query)):
            turn, reply = self.send("Hỏi giá từ Hồ Hoàn Kiếm đến Ga Hà Nội", intent="FARE",
                                    pickup="Hồ Hoàn Kiếm", dropoff="Ga Hà Nội")
            self.assertEqual(reply.clarification, "pickup")
            self.assertIn("Số 2, Hồ Hoàn Kiếm, Yên Phụ", reply.text)
            self.assertEqual(self.backend.fare_estimates, [])
            self.play(turn, reply)

            _, fare = self.send("Số 2", action="UNCLEAR")
        self.assertIn("hai mươi chín nghìn đồng", fare.text)
        self.assertIsNone(fare.presentation)
        self.assertEqual(self.backend.fare_estimates[0][0], choices[1]["address"])
        self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})

    def test_booking_route_and_quote_still_require_playback(self):
        turn, reply = self.send(
            "Đặt xe từ Hồ Gươm đến Ga Hà Nội", intent="BOOK",
            pickup="Hồ Gươm", dropoff="Ga Hà Nội",
        )
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(self.backend.revision, 2)
        self.play(turn, reply)
        quote = self.backend.quote(None, self.backend.quote_id)
        quote["options"].append({
            "option_id": str(uuid4()), "service_name": "Ô tô", "vehicle_category": "CAR",
            "fare_vnd": 48000, "eta_s": 360, "fare_basis": "PUBLIC_REFERENCE_ESTIMATE",
        })
        with patch.object(self.backend, "quote", return_value=quote):
            _, reply = self.send("đúng rồi", action="CONFIRM")
        # Mixed fare kinds are named per option; prices are rounded to the thousand while comparing.
        self.assertIn("Xe máy, tổng cước khoảng hai mươi chín nghìn, đón sau 4 phút.", reply.text)
        self.assertIn("Ô tô, giá tham khảo khoảng bốn mươi tám nghìn, đón sau 6 phút.", reply.text)
        self.assertTrue(reply.text.endswith("Bác chọn xe máy hay ô tô ạ?"))
        self.assertIsNone(reply.presentation)
        self.assertEqual(self.backend.bookings, [])
        self.assertFalse(any(name == "prepare_summary" for name, _args in self.backend.commands))

        _, chosen = self.send("Lấy xe máy nhé", intent="CONTINUE", action="CONTINUE", vehicle="MOTORBIKE")
        self.assertEqual(chosen.presentation.binding["purpose"], "BOOKING")
        self.assertEqual(self.backend.bookings, [])

    def test_unclear_after_prices_prompts_briefly_then_accepts_vehicle(self):
        turn, route = self.send("Đặt xe từ Ga Hà Nội đến Hồ Gươm", intent="BOOK", pickup="Ga Hà Nội", dropoff="Hồ Gươm")
        self.play(turn, route)
        _, menu = self.send("Đúng rồi", action="CONFIRM")
        self.assertIn("hai mươi chín nghìn", menu.text)
        for intent in ("OTHER", "CONTINUE"):
            _, retry = self.send("Ừm cái đó", intent=intent, action="UNCLEAR")
            self.assertIn("loại xe", retry.text)
            self.assertNotIn("hai mươi chín nghìn", retry.text)
            self.assertIsNone(retry.presentation)
        _, replay = self.send("Đọc lại báo giá giúp em", intent="FARE")
        self.assertIn("hai mươi chín nghìn", replay.text)
        _, selected = self.send("Xe máy nhé", intent="CONTINUE", vehicle="MOTORBIKE")
        self.assertEqual(selected.presentation.binding["purpose"], "BOOKING")
        self.assertEqual([name for name, _ in self.backend.commands].count("quote_ride"), 1)
        self.assertFalse(self.backend.bookings)

    def test_unclear_after_standalone_estimate_does_not_price_again(self):
        _, estimate = self.send("Hỏi giá từ Ga Hà Nội đến Hồ Gươm", intent="FARE", pickup="Ga Hà Nội", dropoff="Hồ Gươm")
        self.assertIn("đồng", estimate.text)
        _, retry = self.send("Ờ cái đó", intent="CONTINUE", action="UNCLEAR")
        self.assertNotIn("đồng", retry.text)
        self.assertEqual(len(self.backend.fare_estimates), 1)

    def test_unclear_after_played_booking_asks_only_the_consent_question(self):
        scope, summary = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), summary.presentation))
        turn, retry = self.send("Ờ cái đó", intent="OTHER", action="UNCLEAR")
        self.assertEqual(retry.text, retry.presentation.question)
        self.assertEqual(retry.presentation.binding, summary.presentation.binding)
        self.assertFalse(self.backend.bookings)
        self.play(turn, retry)
        _, booked = self.send("Tôi đồng ý", intent="CONTINUE", action="CONFIRM")
        self.assertIn("Mã chuyến đang hiện trên màn hình", booked.text)
        self.assertNotIn("REAL-BACKEND-CODE", booked.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_partial_fare_request_keeps_the_spoken_pickup_and_only_asks_for_dropoff(self):
        _, reply = self.send("Giá đi từ Ga Hà Nội", intent="FARE", action="CONTINUE")
        self.assertEqual(reply.clarification, "dropoff")
        self.assertEqual(self.backend.fare_searches, ["Ga Hà Nội"])

        _, fare = self.send("Điểm đến là Hồ Hoàn Kiếm", action="CONTINUE", dropoff="Hồ Hoàn Kiếm")
        self.assertIsNone(fare.presentation)
        self.assertIn("hai mươi chín nghìn đồng", fare.text)
        self.assertEqual(self.search_queries(), [])
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def test_fare_question_with_vehicle_suffix_searches_only_the_two_addresses(self):
        _, reply = self.send(
            "Giá đi từ Ga Hà Nội đến Hồ Hoàn Kiếm hết bao nhiêu tiền xe máy?",
            intent="FARE", action="CONTINUE", pickup="Ga Hà Nội", dropoff="Hồ Hoàn Kiếm", vehicle="MOTORBIKE",
        )
        self.assertEqual(self.backend.fare_searches, ["Ga Hà Nội", "Hồ Hoàn Kiếm"])
        self.assertIsNone(reply.presentation)
        self.assertIn("hai mươi chín nghìn đồng", reply.text)

    def test_four_vehicle_choices_state_each_fare_and_eta_once(self):
        self.backend.extra_options = [
            {"option_id": str(uuid4()), "service_name": name, "vehicle_category": "CAR",
             "fare_vnd": fare, "fare_basis": basis, "eta_s": eta}
            for name, fare, basis, eta in (
                ("Ô tô 7 chỗ", 72000, "PROJECT_DEMO", 601),
                ("Ô tô 4 chỗ Eco", 48000, "PUBLIC_REFERENCE_ESTIMATE", 181),
                ("Ô tô 5 chỗ", 56000, "PROJECT_DEMO", 120),
            )
        ]
        turn, route = self.route()
        self.play(turn, route)
        _, choices = self.send("Đúng rồi", action="CONFIRM")
        self.assertEqual(
            choices.text,
            "Xe máy, tổng cước khoảng hai mươi chín nghìn, đón sau 4 phút. "
            "Ô tô 7 chỗ, tổng cước khoảng bảy mươi hai nghìn, đón sau 11 phút. "
            "Ô tô 4 chỗ Eco, giá tham khảo khoảng bốn mươi tám nghìn, đón sau 4 phút. "
            "Ô tô 5 chỗ, tổng cước khoảng năm mươi sáu nghìn, đón sau 2 phút. "
            "Bác chọn loại nào ạ?",
        )
        _, repeated = self.send("Đọc lại báo giá")
        self.assertEqual(repeated.text, choices.text)
        self.assertFalse(self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def test_car_with_several_seat_classes_asks_which_one(self):
        turn, reply = self.send(
            "Đặt ô tô từ Hồ Gươm đến Ga Hà Nội", intent="BOOK",
            pickup="Hồ Gươm", dropoff="Ga Hà Nội", vehicle="CAR",
        )
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.play(turn, reply)
        quote = self.backend.quote(None, self.backend.quote_id)
        seven = str(uuid4())
        for option_id, name, fare in ((str(uuid4()), "Ô tô 4 chỗ Eco", 48000), (str(uuid4()), "Ô tô 5 chỗ", 56000),
                                      (seven, "Ô tô 7 chỗ", 72000)):
            quote["options"].append({"option_id": option_id, "service_name": name, "vehicle_category": "CAR",
                                     "fare_vnd": fare, "eta_s": 300, "fare_basis": "PROJECT_DEMO"})
        with patch.object(self.backend, "quote", return_value=quote):
            _, choices = self.send("đúng rồi", action="CONFIRM")
            self.assertNotIn("Xe máy", choices.text)
            # Each seat class is named once with its price; the question does not list them again.
            for name in ("Ô tô 4 chỗ Eco", "Ô tô 5 chỗ", "Ô tô 7 chỗ"):
                self.assertEqual(choices.text.count(name), 1)
            self.assertTrue(choices.text.endswith("Bác chọn loại nào ạ?"))
            self.assertIsNone(choices.presentation)
            self.assertEqual(choices.clarification, "vehicle")
            _, replayed = self.send("Đọc lại báo giá")
            self.assertEqual(replayed.text, choices.text)
            _, chosen = self.send(
                "Lấy xe bảy chỗ", intent="CONTINUE", action="CONTINUE",
                **booking_meaning(operation="SET", category="CAR", option_id=seven, vehicle_evidence="xe bảy chỗ"),
            )
        self.assertEqual(chosen.presentation.binding["purpose"], "BOOKING")
        self.assertEqual(self.backend.bookings, [])

    def test_structured_vehicle_selection_preserves_route_and_uses_current_quote(self):
        for text, reference, expected in (
            ("tôi chọn xe máy", "bike", "bike"),
            ("chọn 4 chỗ", "eco", "eco"),
            ("eco đi", "eco", "eco"),
            ("loại đầu tiên", "bike", "bike"),
            ("xe nào nhỉ", "unclear", None),
            ("loại đó", "stale", None),
            ("chọn 4 chỗ", "category_only", None),
            ("chọn 4 chỗ", "wrong_class_only", None),
        ):
            with self.subTest(text=text, reference=reference):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                self.backend.route_confirmed = self.backend.quote_active = True
                for role, name in (("pickup", "Hồ Gươm"), ("dropoff", "Ga Hà Nội")):
                    item = {**place_record(name), "label": name}
                    self.backend.candidates[role] = {"candidates": [item]}
                    self.backend.selected_draft[role] = item["address"]
                options = {"bike": self.backend.option_id, "eco": str(uuid4()), "stale": str(uuid4())}
                self.backend.extra_options = [
                    {"option_id": option_id, "service_name": name, "vehicle_category": "CAR",
                     "fare_vnd": fare, "eta_s": 300, "fare_basis": "PROJECT_DEMO"}
                    for option_id, name, fare in ((options["eco"], "Ô tô 4 chỗ Eco", 48000),
                                                  (str(uuid4()), "Ô tô 7 chỗ", 72000))
                ]
                if reference == "wrong_class_only":
                    self.backend.extra_options.pop(0)
                contexts = []

                def interpret(transcript, context):
                    contexts.append(context)
                    return self.interpret(transcript, context)

                self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               structured_dialogue=True,
                                               address_lookup=lambda *_: self.fail("Vehicle selection must not search"))
                keep = {**address_update(), "resolution": None}
                roles = {"pickup": keep, "dropoff": keep}
                _, menu = self.send("Cho tôi xem giá", intent="CONTINUE", action="CONTINUE",
                                    dialogue_control="CONTINUE", route_updates=roles)
                self.assertEqual(menu.clarification, "vehicle")
                before = deepcopy(self.backend.tool("read_call", {}))
                operation = "UNCLEAR" if reference == "unclear" else "SET"
                category = None if operation == "UNCLEAR" else "MOTORBIKE" if reference == "bike" else "CAR"
                _, reply = self.send(text, intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE",
                                     route_updates=roles, **booking_meaning(
                                         operation=operation, category=category, option_id=options.get(reference),
                                         vehicle_evidence=text,
                                     ))
                after = self.backend.tool("read_call", {})
                self.assertEqual(after["state_snapshot"]["route"], before["state_snapshot"]["route"])
                self.assertEqual(after["state_snapshot"]["candidate_sets"], before["state_snapshot"]["candidate_sets"])
                self.assertEqual(after["context_revision"], before["context_revision"])
                self.assertFalse(self.graph._calls[self.call].unresolved)
                self.assertEqual(contexts[-1]["waiting_for"], "VEHICLE")
                self.assertEqual([item["option_id"] for item in contexts[-1]["options"]],
                                 contexts[-1]["offered_option_ids"])
                self.assertEqual(contexts[-1]["options"][1]["fare_vnd"],
                                 72000 if reference == "wrong_class_only" else 48000)
                self.assertEqual(len(contexts), 2)
                if expected:
                    self.assertEqual(reply.presentation.binding["purpose"], "BOOKING")
                    self.assertEqual(self.backend.selected_option_id, options[expected])
                else:
                    self.assertEqual(reply.clarification, "vehicle")
                    self.assertIsNone(reply.presentation)
                    self.assertFalse(self.backend.confirmation_active)
                self.assertEqual(self.backend.bookings, [])
                self.assertEqual(self.backend.receipts, [])

    def test_spoken_seat_count_picks_the_class_when_the_llm_gives_only_the_category(self):
        for wording, picked in (("Tôi chọn ô tô bốn chỗ.", "Ô tô 4 chỗ Eco"), ("Lấy xe 7 chỗ", "Ô tô 7 chỗ"),
                                ("Ô tô bốn hay năm chỗ đây nhỉ", None)):
            with self.subTest(wording=wording):
                self.setUp()
                turn, reply = self.send("Đặt ô tô từ Hồ Gươm đến Ga Hà Nội", intent="BOOK",
                                        pickup="Hồ Gươm", dropoff="Ga Hà Nội", vehicle="CAR")
                self.play(turn, reply)
                quote = self.backend.quote(None, self.backend.quote_id)
                ids = {}
                for name, fare in (("Ô tô 4 chỗ Eco", 48000), ("Ô tô 5 chỗ", 56000), ("Ô tô 7 chỗ", 72000)):
                    ids[name] = str(uuid4())
                    quote["options"].append({"option_id": ids[name], "service_name": name, "vehicle_category": "CAR",
                                             "fare_vnd": fare, "eta_s": 300, "fare_basis": "PROJECT_DEMO"})
                with patch.object(self.backend, "quote", return_value=quote):
                    _, choices = self.send("đúng rồi", action="CONFIRM")
                    self.assertEqual(choices.clarification, "vehicle")
                    evidence = wording.rstrip(".").removeprefix("Tôi chọn ").removeprefix("Lấy ")
                    _, chosen = self.send(wording, intent="CONTINUE", action="CONTINUE", **booking_meaning(
                        operation="SET", category="CAR", vehicle_evidence=evidence))
                if picked:
                    self.assertEqual(chosen.presentation.binding["purpose"], "BOOKING")
                    self.assertEqual(self.backend.selected_option_id, ids[picked])
                else:
                    # Undecided between two classes: ask again rather than choose.
                    self.assertEqual(chosen.clarification, "vehicle")
                    self.assertNotIn("prepare_summary", [name for name, _ in self.backend.commands])
                self.assertEqual(self.backend.bookings, [])

    def test_exact_route_affirmation_advances_when_interpreter_continues(self):
        for transcript in ("Đúng rồi.", "Đồng ý.", "Tôi đồng ý."):
            with self.subTest(transcript=transcript):
                self.backend = Replay()
                self.graph = self.make_graph()
                turn, route = self.route()
                self.play(turn, route)
                _, options = self.send(transcript, intent="CONTINUE", action="CONTINUE")
                self.assertTrue(self.backend.route_confirmed)
                self.assertEqual(options.clarification, "vehicle")
                self.assertEqual(self.backend.bookings, [])

    def test_conditional_final_mislabeled_as_confirm_cannot_confirm_route(self):
        turn, route = self.route()
        self.play(turn, route)
        retry, repeated = self.send("Tôi đồng ý nếu đổi điểm đón", action="CONFIRM")
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active)
        self.assertEqual(repeated.presentation.binding["purpose"], "ROUTE")
        self.play(retry, repeated)
        retry, repeated = self.send("Có", action="CONFIRM")
        self.assertFalse(self.backend.route_confirmed)

        self.play(retry, repeated)
        self.send("Hai điểm đúng rồi", action="CONFIRM")
        self.assertTrue(self.backend.route_confirmed)

    def test_grounded_paraphrases_answer_only_the_played_route_question(self):
        first, slots = self.grouped_direction_proposal()
        self.play(first, slots)
        second, route = self.send("Bác hiểu ý tôi chuẩn cả hai chỗ rồi ạ", intent="CONTINUE", action="CONFIRM")
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
        self.assertFalse(self.backend.route_confirmed)
        self.play(second, route)
        for ambiguous in ("Chỗ đó phải không ạ?", "Tôi chỉ xác nhận điểm đón thôi ạ", "Điểm đến thì đúng ạ",
                          "Không đúng cả hai, không cần đổi gì", "Nếu hai điểm đúng, không cần đổi gì"):
            third, repeat = self.send(ambiguous, intent="CONTINUE", action="CONFIRM")
            self.assertFalse(self.backend.route_confirmed, ambiguous)
            self.play(third, repeat)
        self.send("Hai địa điểm vừa đọc đều khớp với yêu cầu của tôi", intent="CONTINUE", action="CONFIRM")
        self.assertTrue(self.backend.route_confirmed)
        self.assertEqual(self.backend.bookings, [])

    def test_no_change_clause_confirms_only_the_two_route_questions(self):
        text = "Đúng cả hai, không cần đổi gì"
        turn, reply = self.grouped_direction_proposal()
        for purpose in ("ROUTE_SLOTS", "ROUTE"):
            self.assertEqual(reply.presentation.binding["purpose"], purpose)
            self.play(turn, reply)
            turn, reply = self.send(text, intent="CONTINUE", action="CONFIRM")
        self.assertTrue(self.backend.route_confirmed)
        self.assertFalse(self.backend.bookings)

    def test_unqualified_booking_consent_required_even_after_completed_playback(self):
        for utterance in (
            "Nếu giá giảm thì tôi đồng ý", "Không đồng ý", "Dừng!", "Đừng!",
            "'Tôi đồng ý'", "Đúng rồi?", "Đúng tuyến rồi", "Cô", "Co", "Đá có", "Có 2",
            "Đặt xe được không", "Có đặt xe", "Anh ấy nói đồng ý", "Tôi đồng ý với giá đó",
            "Có lẽ đặt xe", "Vâng nhưng đổi xe máy", "Đặt bàn giúp tôi", "Nhà hát lớn", "ừm",
            "Tôi đồng ý, đặt xe cho chị", "Đồng ý, đặt xe giúp con", "Tôi đồng ý . . . đặt xe",
            "Đặt xe xong chưa", "Khoan bác, cứ đặt xe", "Tôi đồng ý với điều kiện chờ tôi",
            "Người kia bảo là cứ đặt xe", "Hai điểm đều đúng", "Ừ, đặt giúp cho người khác",
            "Đặt xe bao nhiêu tiền", "Dạ tôi khong dong y", "Tôi đồng ý với giá 30 nghìn đồng",
            "Thôi ạ", "Bỏ đi ạ", "Đúng giá thì tôi đồng ý", "Đặt xe bao nhiêu tiền vậy ạ",
            "Hai điểm đều đúng rồi ạ", "Xe máy đúng rồi bác ạ", "Anh ấy nói tôi đồng ý",
            "Dạ, cảm ơn bác ạ", "Cảm ơn bạn nhiều", "Đúng cả hai, không cần đổi gì",
        ):
            with self.subTest(utterance=utterance):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, offer = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
                turn, summary = self.send(utterance, action="CONFIRM", **booking_meaning("UNCLEAR", "UNKNOWN", utterance))
                self.assertEqual(self.backend.bookings, [])
                self.assertEqual(summary.presentation.binding, offer.presentation.binding)
                self.play(turn, summary)
                _, confirmed = self.send("Vâng tôi xác nhận", action="CONFIRM")
                self.assertIn("Mã chuyến đang hiện trên màn hình", confirmed.text)
                self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_natural_booking_assent_needs_confirm_action_and_current_playback(self):
        for utterance in (
            "Dạ, tôi đồng ý", "Ừ, đặt xe giúp mình nhé", "Mình nhất trí, cứ đặt giúp mình chuyến này nhé",
            "Tôi muốn đặt chuyến này", "Vâng, chốt cuốc xe này giúp tôi luôn nha",
            "Cho mình đi chuyến này luôn nhé", "Triển luôn giúp mình đi", "Ok bạn cứ tiến hành đi",
            "Có, đặt chuyến này cho mình", "Đặt cho tôi đi",
            "Vậy thì đặt giúp mình nhé", "Có",
        ):
            with self.subTest(utterance=utterance):
                self.backend = Replay()
                self.graph = self.make_graph()
                scope, reply = self.screen_booking()
                self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), reply.presentation))
                _, retry = self.send(utterance, intent="BOOK", action="CONTINUE")
                self.assertEqual(self.backend.bookings, [])
                self.assertEqual(retry.presentation.binding["purpose"], "BOOKING")

                turn, repeated = self.send(utterance, action="CONFIRM")
                self.assertEqual(self.backend.bookings, [])
                self.play(turn, repeated)
                last, booked = self.send(utterance, action="CONFIRM")
                self.assertIn("Mã chuyến đang hiện trên màn hình", booked.text)
                self.assertIsNone(self.graph.run(last))
                self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_self_beneficiary_words_cannot_confirm_a_ride_for_someone_else(self):
        self.backend.booking_for = "OTHER"
        scope, reply = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), reply.presentation))

        turn, reply = self.send("Có, đặt chuyến này cho mình", action="CONFIRM", **booking_meaning("UNCLEAR", "UNKNOWN"))
        self.assertEqual(self.backend.bookings, [])
        self.play(turn, reply)
        _, booked = self.send("Dạ, tôi đồng ý", action="CONFIRM")
        self.assertIn("Mã chuyến đang hiện trên màn hình", booked.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_trailing_vehicle_phrase_is_not_sent_as_part_of_the_dropoff(self):
        _, reply = self.send(
            "Đặt xe từ Hồ Gươm đến Ga Hà Nội bằng xe máy.",
            intent="BOOK", pickup="Hồ Gươm", dropoff="Ga Hà Nội", vehicle="MOTORBIKE",
        )
        self.assertEqual(self.search_queries(), [("PICKUP", "Hồ Gươm"), ("DROPOFF", "Ga Hà Nội")])
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")

    def test_vehicle_from_first_request_carries_into_the_booking_summary(self):
        turn, reply = self.send(
            "Đặt xe máy từ Hồ Gươm đến Ga Hà Nội", intent="BOOK",
            pickup="Hồ Gươm", dropoff="Ga Hà Nội", vehicle="MOTORBIKE",
        )
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.play(turn, reply)
        _, summary = self.send("Đúng tuyến rồi", action="CONFIRM")
        self.assertIsNotNone(summary.presentation)
        self.assertEqual(summary.presentation.binding["purpose"], "BOOKING")
        self.assertIn("Xe máy", summary.text)
        self.assertIn("hai mươi chín nghìn đồng", summary.text)
        self.assertNotIn("29,000 VND", summary.text)
        self.assertEqual(self.backend.bookings, [])
        turn, repeated = self.send("Đồng ý", action="CONFIRM")
        self.assertEqual(self.backend.bookings, [])
        self.play(turn, repeated)
        _, confirmed = self.send("Vâng tôi xác nhận", action="CONFIRM")
        self.assertIn("Mã chuyến đang hiện trên màn hình", confirmed.text)
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])

    def test_changed_vehicle_replaces_early_choice_without_committing_a_booking(self):
        turn, reply = self.send(
            "Đặt ô tô từ Hồ Gươm đến Ga Hà Nội", intent="BOOK",
            pickup="Hồ Gươm", dropoff="Ga Hà Nội", vehicle="CAR",
        )
        self.play(turn, reply)
        turn, corrected = self.send("Đổi qua xe máy", vehicle="MOTORBIKE")
        self.assertEqual(corrected.presentation.binding["purpose"], "ROUTE")
        self.play(turn, corrected)
        turn, summary = self.send("Hai điểm đúng rồi", action="CONFIRM")
        self.assertIsNotNone(summary.presentation)
        self.assertEqual(summary.presentation.binding["purpose"], "BOOKING")
        self.assertIn("Xe máy", summary.text)
        self.play(turn, summary)
        _, cancelled = self.send("Tôi không đồng ý", action="REJECT")
        self.assertIn("đã dừng", cancelled.text)
        self.assertEqual(self.backend.bookings, [])

    def test_audio_booking_requires_completed_summary_and_later_final(self):
        turn, reply = self.route()
        self.play(turn, reply)
        self.send("đúng rồi", action="CONFIRM")
        turn, reply = self.send("xe máy", vehicle="MOTORBIKE")
        self.assertEqual(reply.presentation.binding["purpose"], "BOOKING")
        self.assertIn("hai mươi chín nghìn đồng", reply.text)
        self.assertNotIn("29,000 VND", reply.text)
        turn, reply = self.send("đồng ý", action="CONFIRM")
        self.assertEqual(self.backend.bookings, [])
        self.play(turn, reply)
        last, reply = self.send("vâng", action="CONFIRM")
        self.assertIn("Mã chuyến đang hiện trên màn hình", reply.text)
        self.assertIsNone(self.graph.run(last))
        self.assertEqual(self.backend.bookings, ["REAL-BACKEND-CODE"])
        self.assertEqual(self.nlu_count, 5)

    def test_edit_precedes_an_affirmative_and_discards_old_proof(self):
        turn, reply = self.route()
        self.play(turn, reply)
        old = turn, reply.presentation
        _, updated = self.send("ừ nhưng đổi điểm đón sang Tràng Tiền", action="CONFIRM", pickup="Tràng Tiền")
        self.assertEqual(updated.presentation.binding["purpose"], "ROUTE")
        self.assertIn("Tràng Tiền", updated.text)
        self.assertFalse(self.graph.playback_finished(old[0], uuid4(), old[1]))
        self.assertFalse(self.backend.quote_active)

    def test_history_rebook_handoff_and_reconnect(self):
        _, reply = self.send("tra chuyến DEMO-17", intent="LOOKUP", booking_code="DEMO-17")
        self.assertIn("DEMO-17", reply.text)
        _, reply = self.send("đặt lại DEMO-17", intent="REBOOK", booking_code="DEMO-17")
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.graph = self.make_graph()
        _, reply = self.send("đúng rồi", action="CONFIRM")
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.assertFalse(self.backend.quote_active)
        _, reply = self.send("gặp tổng đài viên", intent="HANDOFF")
        self.assertTrue(reply.handoff)
        self.assertIsNone(reply.presentation)

    def test_candidate_number_without_an_active_list_cannot_confirm_route(self):
        self.route()
        _, reply = self.send("chọn số một", action="CONTINUE", candidate_number=1)
        self.assertEqual(self.backend.revision, 2)
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE")
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active)

    def test_bare_place_names_follow_the_address_slot_the_agent_asked_for(self):
        def interpret(text, context):
            if text == "Tôi muốn đặt xe":
                return {"intent": "BOOK", "evidence": text}
            slot = context.get("clarification")
            return {slot: text, "evidence": text} if slot in {"pickup", "dropoff"} else {}

        self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _turn: self.backend.tool)
        _, pickup = self.send("Tôi muốn đặt xe")
        _, dropoff = self.send("Ga Hà Nội")
        _, route = self.send("Hồ Gươm")
        self.assertEqual(pickup.clarification, "pickup")
        self.assertEqual(dropoff.clarification, "dropoff")
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(
            [(args["slot"], args["query"]) for name, args in self.backend.commands if name == "search_address"],
            [("PICKUP", "Ga Hà Nội"), ("DROPOFF", "Hồ Gươm")],
        )

    def test_structured_played_selection_binds_interpret_reference_without_rematching_name(self):
        for number, menu_number, expected in ((None, 2, 2), (2, 2, 2), (None, None, None),
                                               (1, 2, None), (None, 4, None)):
            with self.subTest(number=number, menu_number=menu_number):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                self.graph = VoiceBookingGraph(
                    self.interpret, self.backend, bind_tools=lambda _: self.backend.tool, structured_dialogue=True,
                    address_lookup=lambda *_: self.fail("Menu selection must not search"),
                )
                turn, menu, choices = self.candidate_list_turn()
                self.play(turn, menu)
                text = "Long Biên"
                choice = {**address_update("SELECT", number=number, name=text, evidence=text),
                          "menu_number": menu_number, "resolution": None}
                _, reply = self.send(text, intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE",
                                     route_updates={"pickup": choice, "dropoff": {**address_update(), "resolution": None}})
                if expected is None:
                    self.assertFalse(self.backend.selected_draft)
                    self.assertEqual(self.backend.revision, 0)
                    self.assertIn("tên hoặc số", reply.text)
                else:
                    self.assertEqual(self.backend.selected_draft["pickup"], choices[expected - 1]["address"])
                    self.assertEqual(self.backend.revision, 1)
                    self.assertNotEqual(reply.presentation.binding["purpose"] if reply.presentation else None, "GENERAL_PLACE")
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_interrupted_menu_keeps_context_but_choice_requires_a_fresh_ack(self):
        for played, by_name in ((False, False), (True, True)):
            with self.subTest(played=played, by_name=by_name):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                contexts = []

                def interpret(text, context):
                    contexts.append(context)
                    return self.interpret(text, context)

                self.graph = VoiceBookingGraph(
                    interpret, self.backend, bind_tools=lambda _: self.backend.tool, structured_dialogue=True,
                    address_lookup=lambda *_: self.fail("Menu selection must not search"),
                )
                turn, menu, choices = self.candidate_list_turn()
                if played:
                    self.play(turn, menu)
                self.graph.discard_playback(self.call, preserve_context=True)
                self.assertFalse(self.graph.playback_finished(turn, uuid4(), menu.presentation))
                keep = {**address_update(), "resolution": None}
                text = "Long Biên" if by_name else "Số hai."
                choice = {**address_update("SELECT", number=None if by_name else 2,
                                           name=text if by_name else None, evidence=text),
                          "menu_number": 2 if by_name else None, "resolution": None}
                turn, reply = self.send(text, intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE",
                                        route_updates={"pickup": choice, "dropoff": keep})
                self.assertEqual(contexts[-1]["waiting_for"], "CANDIDATE_LIST")
                self.assertEqual([row["label"] for row in contexts[-1]["candidate_choices"]],
                                 [item["label"] for item in choices])
                self.assertEqual(reply.presentation.binding["purpose"], "GENERAL_PLACE")
                self.assertFalse(self.backend.selected_draft)
                self.assertEqual(self.backend.revision, 0)
                accept = dict(intent="CONTINUE", action="ACCEPT_ADDRESS_PROPOSAL", dialogue_control="CONTINUE",
                              route_updates={"pickup": keep, "dropoff": keep})
                turn, repeated = self.send("Chọn điểm này.", **accept)
                self.assertFalse(self.backend.selected_draft)
                self.play(turn, repeated)
                self.send("Chọn điểm này.", **accept)
                self.assertEqual(self.backend.selected_draft["pickup"], choices[1]["address"])
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_native_candidate_confirmation_accepts_semantic_agreement_without_ack(self):
        from src.gsm.voice import native_route_session

        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       structured_dialogue=True)
        self.candidate_list_turn()
        self.graph.discard_playback(self.call, preserve_context=True)
        keep = {**address_update(), "resolution": None}
        choose = {**address_update("SELECT", number=2, evidence="Số hai"), "resolution": None}
        _, question = self.send("Số hai", intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE",
                                route_updates={"pickup": choose, "dropoff": keep})
        assert question.presentation.binding["purpose"] == "GENERAL_PLACE"
        candidate = question.presentation.candidate_list.choices[0].candidate_id
        self.graph.discard_playback(self.call, preserve_context=True)

        token = native_route_session.set(uuid4())
        try:
            self.send("đúng rồi đúng rồi", intent="CONTINUE", action="ACCEPT_ADDRESS_PROPOSAL",
                      dialogue_control="CONTINUE", route_updates={"pickup": keep, "dropoff": keep})
        finally:
            native_route_session.reset(token)

        assert self.backend.candidates["pickup"]["candidates"][0]["candidate_id"] == candidate
        assert self.backend.selected_draft.get("pickup")
        assert not self.backend.route_confirmed and not self.backend.bookings

    def test_unclear_address_turn_replays_current_menu_without_replacing_candidates(self):
        for played, name_selection, action in product((False, True), (False, True), ("CONTINUE", "UNCLEAR")):
            with self.subTest(played=played, name_selection=name_selection, action=action):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                contexts = []

                def interpret(text, context):
                    contexts.append(context)
                    return self.interpret(text, context)

                self.graph = VoiceBookingGraph(
                    interpret, self.backend, bind_tools=lambda _: self.backend.tool, structured_dialogue=True,
                    address_lookup=lambda *_: self.fail("An unclear selection must not search"),
                )
                turn, menu, choices = self.candidate_list_turn(slot="dropoff")
                if played:
                    self.play(turn, menu)
                else:
                    self.graph.discard_playback(self.call, preserve_context=True)
                unclear = "Em nói chưa rõ"
                keep = {**address_update(), "resolution": None}
                retry_turn, retry = self.send(
                    unclear, intent="CONTINUE", action=action, dialogue_control="CONTINUE",
                    route_updates={"pickup": keep, "dropoff": {**address_update("UNCLEAR", evidence=unclear),
                                                                 "resolution": None}},
                )
                self.assertEqual(contexts[-1]["waiting_for"], "CANDIDATE_LIST")
                self.assertEqual(retry.presentation.binding["purpose"] if retry.presentation else None,
                                 "CANDIDATE_LIST")
                self.assertEqual(retry.presentation.candidate_list.choices, menu.presentation.candidate_list.choices)
                self.assertEqual(self.backend.revision, 0)
                self.assertFalse(self.backend.selected_draft)
                self.assertFalse(self.graph.playback_finished(turn, uuid4(), menu.presentation))

                self.play(retry_turn, retry)
                text = choices[1]["label"] if name_selection else "Số hai."
                choice = {**address_update("SELECT", number=None if name_selection else 2,
                                           name=text if name_selection else None, evidence=text),
                          "menu_number": 2, "resolution": None}
                self.send(text, intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE",
                          route_updates={"pickup": keep, "dropoff": choice})
                self.assertEqual(contexts[-1]["waiting_for"], "CANDIDATE_LIST")
                self.assertEqual(self.backend.selected_draft["dropoff"], choices[1]["address"])
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_unclear_address_does_not_reopen_an_already_verified_route(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _: self.backend.tool, structured_dialogue=True,
            address_lookup=lambda *_: self.fail("An unclear address must not search"),
        )
        self.backend.route_confirmed = True
        for slot, label in (("pickup", "Ga Hà Nội"), ("dropoff", "Hồ Gươm")):
            record = place_record(label)
            self.backend.candidates[slot] = {"candidates": [record]}
            self.backend.selected_draft[slot] = record["address"]
        route = self.backend.selected_draft.copy()
        text = "Em nói chưa rõ"
        _, reply = self.send(text, intent="CONTINUE", action="UNCLEAR", dialogue_control="CONTINUE", route_updates={
            "pickup": {**address_update(), "resolution": None},
            "dropoff": {**address_update("UNCLEAR", evidence=text), "resolution": None},
        })
        self.assertNotIn("điểm đến mới", reply.text)
        self.assertEqual(self.backend.selected_draft, route)
        self.assertEqual(self.backend.revision, 0)
        self.assertTrue(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active or self.backend.bookings)

    def test_unplayed_numbered_list_cannot_select_or_search(self):
        self.backend.candidates = {
            "pickup": {"candidates": [
                {"candidate_id": str(uuid4()), "label": "Ga Hà Nội"},
                {"candidate_id": str(uuid4()), "label": "Ga Long Biên"},
            ]},
            "dropoff": {"candidates": [{"candidate_id": str(uuid4()), "label": "Hồ Gươm"}]},
        }
        self.send("Tôi muốn đặt xe", intent="BOOK")
        _, reply = self.send("Số hai", action="CONTINUE", candidate_number=2)
        self.assertEqual(reply.clarification, "pickup")
        self.assertFalse(self.backend.route_confirmed)
        self.assertEqual(self.backend.receipts, [])
        self.assertNotIn("search_address", [name for name, _args in self.backend.commands])

    def test_unresolved_semantic_menu_hint_only_asks_about_a_current_candidate(self):
        airport = ("Sân Bay Nội Bài Han", "Sân Bay Nội Bài Đường Võ Nguyên Giáp",
                   "Sân Bay Nội Bài Nhà Ga T2 - Phú Cường")
        station = ("Ga Hà Nội", "Ga Long Biên")
        for labels, text, hint, heard, focus in (
            (airport, "sân bay Nội Bài ga T2", 3, True, True),
            (("Sân Bay Tân Sơn Nhất Nhà Ga T3", "Sân Bay Tân Sơn Nhất Nhà Ga T2"),
             "sân bay Tân Sơn Nhất ga T3", 1, True, True),
            (station, "Ga dưới chân cầu Long Biên", 2, True, True),
            (airport, "sân bay Nội Bài ga T1", 3, True, False),
            (airport, "sân bay Nội Bài ga T2", 1, True, False),
            (airport, "sân bay Nội Bài ga T2", 4, True, False),
            (airport, "sân bay Nội Bài ga T2", 3, False, False),
            (airport, "sân bay Nội Bài ga T2 đúng không?", 3, True, False),
            (airport, "số 1, sân bay Nội Bài ga T2", 3, True, False),
            (station, "Ga Hà Nội", 2, True, False),
        ):
            with self.subTest(text=text, hint=hint, heard=heard):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               address_lookup=lambda *_: self.fail("A menu suggestion queried the map"))
                turn, menu, items = self.candidate_list_turn(slot="dropoff", labels=labels)
                if heard:
                    self.play(turn, menu)
                turn, reply = self.send(text, intent="CONTINUE", action="CONTINUE", route_updates={
                    "pickup": address_update(),
                    "dropoff": {**address_update("SELECT", name=text, evidence=text), "menu_number": hint},
                })
                purpose = reply.presentation.binding["purpose"] if reply.presentation else None
                self.assertEqual(purpose == "GENERAL_PLACE", focus)
                self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
                if focus:
                    self.assertEqual(reply.presentation.candidate_list.choices[0].candidate_id, items[hint - 1]["candidate_id"])
                    self.assertIn(labels[hint - 1], reply.text)
                    turn, repeated = self.send("Có")
                    self.assertEqual(repeated.presentation.binding["purpose"], "GENERAL_PLACE")
                    self.assertFalse(self.backend.selected_draft)
                    self.play(turn, repeated)
                    _, route = self.send("Đúng rồi.")
                    self.assertEqual(route.presentation.binding["dropoff_candidate_id"], items[hint - 1]["candidate_id"])
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_ordinal_with_abbreviated_name_only_asks_a_bound_single_candidate_question(self):
        labels = ("Bến Xe Gia Lâm Nhà Điều Hành 09 P. Ngô Gia Khảm", "Bến Xe Gia Lâm 12 P. Ngô Gia Khảm",
                  "Bến Xe Gia Lâm Phố Ngô Gia Khảm")
        tail = "12 Ngô Gia Khảm"
        for text, number, name, hint, heard, stale, proposed in (
            ("Số 2, 12 Ngô Gia Khảm", 2, tail, 2, True, False, True),
            ("Số hai, 12 Ngô Gia Khảm", 2, tail, 2, True, False, True),
            ("Số 2, 12 Ngô Gia Khảm", 1, tail, 2, True, False, False),     # number contradicts the hint
            ("Số 2, 12 Ngô Gia Khảm", 2, tail, 1, True, False, False),     # hint contradicts the number
            ("Số 2, 12 Ngô Gia Khảm", 2, tail, 3, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm", 2, None, 2, True, False, False),     # name missing
            ("Số 2, 12 Ngô Gia Khảm", 3, tail, 3, True, False, False),     # spoken number differs
            ("Số 4, 12 Ngô Gia Khảm", 4, tail, 4, True, False, False),     # outside the list
            ("Số 12 Ngô Gia Khảm", 12, "Ngô Gia Khảm", 2, True, False, False),   # a house number
            ("Hình như số 2, 12 Ngô Gia Khảm", 2, tail, 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm?", 2, tail, 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm chắc là", 2, tail, 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm tôi nghĩ là", 2, tail, 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm tôi nghĩ là", 2, "12 Ngô Gia Khảm tôi nghĩ là", 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm, Ga Long Biên", 2, tail, 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm, Ga Long Biên", 2, "12 Ngô Gia Khảm, Ga Long Biên", 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm hay 12 Nguyễn Trãi", 2, tail, 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm hoặc 12 Nguyễn Trãi", 2, tail, 2, True, False, False),
            ("Số 2, Bến Xe Gia Lâm Phố Ngô Gia Khảm", 2, "Bến Xe Gia Lâm Phố Ngô Gia Khảm", 2, True, False, False),
            ("Số 2, 12 Ngô Gia Khảm", 2, tail, 2, False, False, False),    # list not heard
            ("Số 2, 12 Ngô Gia Khảm", 2, tail, 2, True, True, False),      # context revision changed
        ):
            with self.subTest(text=text, number=number, hint=hint, heard=heard, stale=stale):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               address_lookup=lambda *_: self.fail("A menu suggestion queried the map"))
                turn, menu, items = self.candidate_list_turn(slot="pickup", labels=labels)
                if heard:
                    self.play(turn, menu)
                if stale:
                    self.backend.revision += 1
                _, reply = self.send(text, intent="CONTINUE", action="CONTINUE", route_updates={
                    "pickup": {**address_update("SELECT", number=number, name=name, evidence=text),
                               "menu_number": hint},
                    "dropoff": address_update(),
                })
                purpose = reply.presentation.binding["purpose"] if reply.presentation else None
                self.assertEqual(purpose == "GENERAL_PLACE", proposed)
                if proposed:
                    self.assertEqual(reply.presentation.candidate_list.choices[0].candidate_id, items[1]["candidate_id"])
                    self.assertEqual(len(reply.presentation.candidate_list.choices), 1)
                self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
                self.assertFalse(self.backend.selected_draft or self.backend.route_confirmed or self.backend.bookings)

    def test_numbered_abbreviated_name_question_needs_ack_then_reads_back_route_without_booking(self):
        labels = ("Bến Xe Gia Lâm Nhà Điều Hành 09 P. Ngô Gia Khảm", "Bến Xe Gia Lâm 12 P. Ngô Gia Khảm",
                  "Bến Xe Gia Lâm Phố Ngô Gia Khảm")
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: self.fail("A menu suggestion queried the map"))
        turn, menu, items = self.candidate_list_turn(slot="pickup", labels=labels)
        self.play(turn, menu)
        text = "Số 2, 12 Ngô Gia Khảm"
        turn, question = self.send(text, intent="CONTINUE", action="CONTINUE", route_updates={
            "pickup": {**address_update("SELECT", number=2, name="12 Ngô Gia Khảm", evidence=text), "menu_number": 2},
            "dropoff": address_update(),
        })
        self.assertEqual(question.presentation.binding["purpose"], "GENERAL_PLACE")
        turn, repeated = self.send("Có")      # the question was not played, so the answer cannot select
        self.assertEqual(repeated.presentation.binding["purpose"], "GENERAL_PLACE")
        self.assertFalse(self.backend.selected_draft)
        self.play(turn, repeated)
        _, route = self.send("Đúng rồi.")
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], items[1]["candidate_id"])
        self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_conflicting_spoken_tail_declines_even_when_model_name_is_shortened(self):
        for name in ("Long Biên", "Ga", "Ga Hà Nội"):
            with self.subTest(name=name):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               address_lookup=lambda *_: self.fail("A menu suggestion queried the map"))
                turn, menu, _ = self.candidate_list_turn(slot="pickup")
                self.play(turn, menu)
                text = "Số 1, Ga Long Biên."
                _, reply = self.send(text, intent="CONTINUE", action="CONTINUE", route_updates={
                    "pickup": {**address_update("SELECT", number=1, name=name, evidence=text), "menu_number": 1},
                    "dropoff": address_update(),
                })
                purpose = reply.presentation.binding["purpose"] if reply.presentation else None
                self.assertNotEqual(purpose, "GENERAL_PLACE")
                self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
                self.assertFalse(self.backend.selected_draft or self.backend.route_confirmed or self.backend.bookings)

    def test_exact_ordinal_and_name_selection_is_not_replaced_by_a_question(self):
        labels = ("Bến Xe Gia Lâm Nhà Điều Hành 09 P. Ngô Gia Khảm", "Bến Xe Gia Lâm 12 P. Ngô Gia Khảm",
                  "Bến Xe Gia Lâm Phố Ngô Gia Khảm")
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: self.fail("A selection queried the map"))
        turn, menu, items = self.candidate_list_turn(slot="pickup", labels=labels)
        self.play(turn, menu)
        text = "Số 2, Bến Xe Gia Lâm 12 P. Ngô Gia Khảm"
        _, route = self.send(text, intent="CONTINUE", action="CONTINUE", route_updates={
            "pickup": {**address_update("SELECT", number=2, name="Bến Xe Gia Lâm 12 P. Ngô Gia Khảm", evidence=text),
                       "menu_number": 2},
            "dropoff": address_update(),
        })
        self.assertNotEqual(route.presentation.binding["purpose"], "GENERAL_PLACE")
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], items[1]["candidate_id"])
        self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_unlisted_terminal_question_looks_up_venue_before_offering_a_change(self):
        for heard, exact, request in ((True, True, "Có ga T1 không?"), (True, False, "Có ga T1 ở Nội Bài không?"),
                                      (False, True, "Có ga T1 không?"),
                                      (True, True, "Có ga T1 sân bay Tân Sơn Nhất không?")):
            with self.subTest(heard=heard, exact=exact, request=request):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                locality = ", Xã Nội Bài, Thành phố Hà Nội"
                airport = "Sân Bay Nội Bài"
                pickup = "VinUniversity, Xã Gia Lâm, Thành phố Hà Nội"
                terminal = "Nhà Ga T1 Sân Bay Nội Bài" + locality
                lookups = []

                def address(label, lng):
                    return {"display_address": label, "location": {"lat": 21.2, "lng": lng}, "source": "TEXT_SEARCH"}

                def lookup(text, slot, query):
                    lookups.append((slot, query))
                    if slot == "pickup":
                        return [address(pickup, 105.93)], None
                    if query == "sân bay Nội Bài":
                        return [address(airport + " Han" + locality, 105.80),
                                address(airport + " Nhà Ga T2 - Phú Cường" + locality, 105.81)], None
                    return [address(terminal if exact else airport + locality, 105.82)], None

                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               address_lookup=lookup)
                turn, menu = self.send("Đón ở VinUni và đi đến sân bay Nội Bài.", intent="BOOK", action="CONTINUE",
                                       route_updates={
                                           "pickup": address_update("SET", query="VinUni", evidence="Đón ở VinUni"),
                                           "dropoff": address_update("SET", query="sân bay Nội Bài", evidence="đến sân bay Nội Bài"),
                                       })
                if heard:
                    self.play(turn, menu)
                before = self.backend.revision
                turn, reply = self.send(request, intent="CONTINUE", action="CONTINUE", route_updates={
                    "pickup": address_update(), "dropoff": address_update("CHECK", query="ga T1", evidence="ga T1"),
                })
                self.assertEqual(self.backend.revision, before)
                if heard and "Tân Sơn Nhất" not in request:
                    self.assertEqual(lookups[2:], [("dropoff", "Nhà ga T1 sân bay Nội Bài" + locality)])
                    if exact:
                        self.assertIn(terminal, reply.text)
                        turn, retry = self.send("Có")
                        self.assertEqual(self.backend.revision, before)
                        self.play(turn, retry)
                        _, route = self.send("Có")
                        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
                        self.assertIn("VinUniversity, Xã Gia Lâm", route.text)
                        self.assertIn("Nhà Ga T1 Sân Bay Nội Bài", route.text)
                    else:
                        self.assertIn("chưa xác minh được nhà ga T1", reply.text)
                else:
                    self.assertEqual(len(lookups), 2)
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def candidate_list_turn(self, *, intent="BOOK", slot="pickup", labels=("Ga Hà Nội", "Ga Long Biên")):
        choices = [
            {"candidate_id": str(uuid4()), "label": label, "address": {"name": label}}
            for label in labels
        ]
        other = "dropoff" if slot == "pickup" else "pickup"
        self.backend.candidates = {
            slot: {"candidates": choices, "candidate_set_id": str(uuid4()),
                   "expires_at": (datetime.now(UTC) + timedelta(minutes=5)).isoformat()},
            other: {"candidates": [{"candidate_id": str(uuid4()), "label": "Hồ Gươm",
                                    "address": {"name": "Hồ Gươm"}}]},
        }
        turn, reply = self.send(
            "Bắt đầu", intent=intent, route_updates={"pickup": address_update(), "dropoff": address_update()},
        )
        self.assertEqual(reply.clarification, slot)
        return turn, reply, choices

    def test_structured_menu_search_requires_played_proposal_before_replacing_candidates(self):
        self.backend.voice_mode = "LIVE"
        query = "Vincom Nguyễn Chí Thanh"
        address = place_record(query)["address"]
        calls = []

        def lookup(_text, slot, query):
            calls.append((slot, query))
            return [address], None

        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
            address_lookup=lookup, structured_dialogue=True,
        )
        turn, menu, _ = self.candidate_list_turn(slot="dropoff")
        self.play(turn, menu)
        before = self.backend.candidates.copy()
        keep = {**address_update(), "resolution": None}
        turn, proposal = self.send(
            f"Có {query} không?", intent="CONTINUE", action="CONTINUE", dialogue_control="CONTINUE",
            route_updates={"pickup": keep, "dropoff": {
                **address_update("SEARCH", query=query, evidence=query), "resolution": "REPLACE",
            }},
        )
        self.assertEqual(calls, [("dropoff", query)])
        self.assertEqual(proposal.presentation.binding["purpose"], "ADDRESS_RECOVERY")
        self.assertEqual(self.backend.candidates, before)
        self.assertEqual(self.backend.revision, 0)
        affirmation = dict(intent="CONTINUE", action="ACCEPT_ADDRESS_PROPOSAL", dialogue_control="CONTINUE",
                           route_updates={"pickup": keep, "dropoff": keep})
        turn, unplayed = self.send("Chọn điểm này.", **affirmation)
        self.assertEqual(self.backend.candidates, before)
        self.play(turn, unplayed)
        self.send("Chọn điểm này.", **affirmation)
        self.assertEqual(self.backend.candidates["pickup"], before["pickup"])
        self.assertEqual(self.backend.candidates["dropoff"]["candidates"][0]["address"], address)
        self.assertEqual(self.backend.revision, 1)
        self.assertFalse(self.backend.bookings or self.backend.route_confirmed or self.backend.quote_active)

    def test_temporary_errors_preserve_address_search_recovery(self):
        for failure in ("provider", "manual_permission", "interpret"):
            with self.subTest(failure=failure):
                self.setUp()
                address = place_record("Bưu điện Trung tâm")["address"]
                self.backend.voice_mode = "LIVE"
                lookup = MagicMock(side_effect={
                    "provider": [GsmError(503, "PROVIDER_TIMEOUT", "Fixture"), ([address], None)],
                    "manual_permission": [([], None), ([address], None)],
                    "interpret": [([address], None)],
                }[failure])
                self.graph = VoiceBookingGraph(
                    self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                    address_lookup=lookup, structured_dialogue=True,
                )
                turn, menu, _ = self.candidate_list_turn(slot="dropoff")
                pickup = place_record("Hồ Gươm")
                self.backend.candidates["pickup"] = {"candidates": [pickup]}
                self.backend.selected_draft["pickup"] = pickup["address"]
                self.play(turn, menu)
                before = deepcopy(self.backend.tool("read_call", {}))
                keep = {**address_update(), "resolution": None}
                roles = {"pickup": keep, "dropoff": keep}
                self.send("Không địa điểm nào phù hợp.", intent="CONTINUE", action="CONTINUE",
                          dialogue_control="REJECT_PROPOSAL", route_updates=roles)

                query = address["display_address"]
                request = dict(intent="CONTINUE", action="CONTINUE", dialogue_control="CONTINUE", route_updates={
                    **roles, "dropoff": {**address_update("SEARCH", query=query, evidence=query),
                                         "resolution": "REPLACE"},
                })
                grant = MagicMock(side_effect=GsmError(409, "VOICE_OWNER_STALE", "Fixture"))
                if failure == "manual_permission":
                    with patch.object(self.backend, "allow_manual", grant):
                        _, failed = self.send(query, **request)
                    grant.assert_called_once()
                    self.assertEqual(failed.clarification, "dropoff")
                    self.assertIn(query, failed.text)
                    self.assertNotIn("nhập tay", failed.text)
                elif failure == "interpret":
                    with self.unreliable_understanding("unavailable"):
                        _, failed = self.send(query, **request)
                    lookup.assert_not_called()
                    self.assertIn("chưa xử lý", failed.text)
                else:
                    _, failed = self.send(query, **request)
                    self.assertIn("bản đồ", failed.text)
                    self.assertEqual(self.graph._calls[self.call].address_proposal.query, query)

                self.assertEqual(self.backend.tool("read_call", {}), before)
                self.assertIsNotNone(self.graph._calls[self.call].address_proposal)
                _, proposal = self.send(query, **request)
                self.assertEqual(proposal.presentation.binding["purpose"], "ADDRESS_RECOVERY")
                self.assertEqual(self.backend.tool("read_call", {}), before)
                self.assertEqual(self.backend.bookings, [])

    def test_structured_interpret_outage_preserves_the_exact_played_candidate_list(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       structured_dialogue=True, address_lookup=lambda *_: None)
        turn, menu, choices = self.candidate_list_turn()
        self.play(turn, menu)
        original = self.graph._calls[self.call].pending
        text = "Số hai."
        request = dict(intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE", route_updates={
            "pickup": {**address_update("SELECT", number=2, evidence=text), "resolution": None},
            "dropoff": {**address_update(), "resolution": None},
        })
        with self.unreliable_understanding("unavailable"):
            _, failed = self.send(text, **request)
        self.assertIn("chưa xử lý", failed.text)
        self.assertIsNone(failed.presentation)
        self.assertIs(self.graph._calls[self.call].pending, original)
        self.assertEqual(self.backend.revision, 0)
        self.send(text, **request)
        self.assertEqual(self.backend.selected_draft["pickup"], choices[1]["address"])
        self.assertFalse(self.backend.bookings)

    def test_rejecting_played_menu_starts_read_only_recovery(self):
        self.backend.voice_mode = "LIVE"
        address = place_record("Bưu điện Trung tâm")["address"]

        def lookup(*_args):
            return [address], None
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
            address_lookup=lookup, structured_dialogue=True,
        )
        turn, menu, _ = self.candidate_list_turn(slot="dropoff")
        self.play(turn, menu)
        before = self.backend.candidates.copy()
        keep = {**address_update(), "resolution": None}
        _, rejected = self.send(
            "Không địa điểm nào trong danh sách phù hợp.", intent="CONTINUE", action="CONTINUE",
            dialogue_control="REJECT_PROPOSAL", route_updates={"pickup": keep, "dropoff": keep},
        )
        self.assertIsNone(rejected.presentation)
        self.assertEqual(rejected.clarification, "dropoff")
        _, stale = self.send(
            "Số hai.", intent="CONTINUE", action="SELECT", dialogue_control="CONTINUE",
            route_updates={"pickup": keep, "dropoff": {
                **address_update("SELECT", number=2, evidence="Số hai."), "resolution": None,
            }},
        )
        self.assertIsNone(stale.presentation)
        self.assertEqual(self.backend.candidates, before)
        _, proposal = self.send(
            "Bưu điện Trung tâm.", intent="CONTINUE", action="CONTINUE", dialogue_control="CONTINUE",
            route_updates={"pickup": keep, "dropoff": {
                **address_update("SEARCH", query="Bưu điện Trung tâm", evidence="Bưu điện Trung tâm"),
                "resolution": "REPLACE",
            }},
        )
        self.assertEqual(proposal.presentation.binding["purpose"], "ADDRESS_RECOVERY")
        self.assertEqual(self.backend.candidates, before)
        self.assertFalse(self.backend.bookings)

    def test_recall_of_heard_choices_is_read_only_and_keeps_their_numbers(self):
        for intent in ("BOOK", "FARE"):
            with self.subTest(intent=intent):
                self.setUp()
                turn, reply, choices = self.candidate_list_turn(slot="dropoff", intent=intent)
                self.play(turn, reply)
                before = self.nlu_count
                for question, read_all in (("Bác đọc lại các lựa chọn giúp tôi", True),
                                           ("Số hai là địa chỉ nào?", False), ("Nhắc lại số hai", False)):
                    turn, answer = self.send(question)
                    self.assertIn("Số 2, Ga Long Biên", answer.text)
                    self.assertEqual("Số 1, Ga Hà Nội" in answer.text, read_all)
                    self.assertIs(answer.presentation, reply.presentation)
                    self.play(turn, answer)
                self.assertEqual(self.nlu_count, before)
                self.assertFalse(self.search_queries())
                self.assertFalse(self.backend.bookings)
                _, answer = self.send("Số một", action="UNCLEAR")
                if intent == "BOOK":
                    self.assertEqual(answer.presentation.binding["dropoff_candidate_id"], choices[0]["candidate_id"])
                else:
                    self.assertIn("Ga Hà Nội", answer.text)

    def test_whole_name_precedes_number_and_direction_tokens(self):
        labels = ("Đền Ngọc Sơn", "Số 2 Hàng Bài", "Hai Bà Trưng")
        for index, label in enumerate(labels):
            with self.subTest(label=label):
                self.setUp()
                turn, reply, choices = self.candidate_list_turn(slot="dropoff", labels=labels)
                self.play(turn, reply)
                _, route = self.send(label, action="CONTINUE", route_updates={
                    "dropoff": address_update("SELECT", name=label, evidence=label), "pickup": address_update(),
                })
                self.assertEqual(route.presentation.binding["dropoff_candidate_id"], choices[index]["candidate_id"])
                self.assertIn(label, route.text)
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)
                self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})

    def test_only_unique_just_played_recall_binds_that_place(self):
        for question, played, succeeds in (
            ("Số hai à", True, True), ("Hình như số hai", True, True), ("Số hai phải không?", True, True),
            ("Số hai là Ga Long Biên phải không?", True, True),
            ("Đọc lại danh sách", True, False), ("Số hai ở đâu?", False, False),
        ):
            with self.subTest(question=question, played=played):
                self.setUp()
                turn, reply, choices = self.candidate_list_turn()
                self.play(turn, reply)
                turn, recalled = self.send(question, candidate_number=2, action="CONFIRM")
                self.assertEqual(recalled.clarification, "pickup")
                self.assertIn("Ga Long Biên", recalled.text)
                if played:
                    self.play(turn, recalled)
                _, next_step = self.send("Lấy chỗ đó", candidate_number=1, action="CONTINUE")
                if succeeds:
                    self.assertIn("Ga Long Biên", next_step.text)
                    self.assertEqual(next_step.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
                else:
                    self.assertEqual(next_step.clarification, "pickup")
                self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_recall_with_a_second_request_is_not_handled_as_a_list_readback(self):
        turn, reply, _ = self.candidate_list_turn()
        self.play(turn, reply)
        before = self.nlu_count
        self.send("Đọc lại các lựa chọn rồi đổi điểm đến", intent="CONTINUE", action="UNCLEAR")
        self.assertEqual(self.nlu_count, before + 1)

    def test_explicit_selection_of_a_played_pin_recovers_from_nlu_errors(self):
        labels = ("Ga Đà Lạt cổng Đông", "Ga Đà Lạt cổng Tây")
        for failure in ("unclear", "unavailable"):
            for text in ("Tôi chọn ghim thứ hai.", "Tôi chọn Ga Đà Lạt cổng Tây."):
                with self.subTest(failure=failure, text=text):
                    self.setUp()
                    self.backend.voice_mode = "LIVE"
                    self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                                   address_lookup=lambda *_: self.fail("A pin selection queried the map"))
                    turn, menu, items = self.candidate_list_turn(labels=labels)
                    self.play(turn, menu)
                    with self.unreliable_understanding(failure):
                        _, route = self.send(text, intent="CONTINUE", action="UNCLEAR", route_updates={
                            "pickup": address_update("UNCLEAR", evidence=text), "dropoff": address_update(),
                        })
                    self.assertEqual(self.backend.selections, [{"pickup": items[1]["candidate_id"]}])
                    self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
                    self.assertEqual(route.presentation.binding["pickup_candidate_id"], items[1]["candidate_id"])
                    self.assertIn(labels[1], route.text)
                    self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
                    self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_mixed_live_address_edit_does_not_persist_only_the_spoken_choice(self):
        self.backend.voice_mode = "LIVE"
        dropoff = place_record("Tràng Tiền")["address"]
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
            address_lookup=lambda *_: ([dropoff], None),
        )
        turn, menu, items = self.candidate_list_turn()
        self.play(turn, menu)
        revision = self.backend.revision
        error = GsmError(409, "STALE_CONTEXT", "Fixture context changed.")
        with patch.object(self.backend, "store_address_candidates", side_effect=error) as store:
            _, reply = self.send(
                "Đón ở số hai và đến Tràng Tiền.", action="CONTINUE", route_updates={
                    "pickup": address_update("SELECT", number=2, evidence="số hai"),
                    "dropoff": address_update("SET", query="Tràng Tiền", evidence="đến Tràng Tiền"),
                },
            )

        store.assert_called_once()
        self.assertEqual(store.call_args.args[1:], (revision, {"dropoff": [dropoff]}))
        self.assertEqual(store.call_args.kwargs["selections"], {"pickup": items[1]["candidate_id"]})
        self.assertEqual(self.backend.revision, revision)
        self.assertFalse(self.backend.selections or self.backend.selected_draft or self.backend.bookings)
        self.assertIsNone(reply.presentation)

    def test_pin_selection_recovery_requires_a_current_played_list_and_whole_command(self):
        choice = "Tôi chọn ghim thứ hai."
        for wording, played, stale in (
            (choice, False, False), (choice, True, True),
            ("Tôi chọn ghim thứ hai?", True, False),
            ("Hình như tôi chọn ghim thứ hai.", True, False),
            ("Tôi không chọn ghim thứ hai.", True, False),
            ("Tôi chọn ghim thứ hai, nhưng đổi điểm đến.", True, False),
        ):
            with self.subTest(text=wording, played=played, stale=stale):
                self.setUp()
                turn, menu, _ = self.candidate_list_turn()
                if played:
                    self.play(turn, menu)
                if stale:
                    self.backend.candidates["pickup"]["candidate_set_id"] = str(uuid4())
                with self.unreliable_understanding("unavailable") as nlu:
                    _, reply = self.send(wording)
                nlu.assert_called_once()
                self.assertNotEqual(reply.presentation and reply.presentation.binding["purpose"], "ROUTE")
                self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
                self.assertFalse(self.backend.selected_draft or self.backend.route_confirmed or self.backend.bookings)

    def test_unsubstantiated_recall_label_requests_a_number_without_repeating_every_choice(self):
        turn, menu, choices = self.candidate_list_turn()
        self.play(turn, menu)
        for ambiguous in ("Xóm một.", "Dạ, cái ấy."):
            turn, retry = self.send(ambiguous, intent="CONTINUE", action="RECALL_CHOICES")
            self.assertEqual(retry.text, "Bác chọn điểm đón số mấy ạ?")
            self.assertIs(retry.presentation, menu.presentation)
            self.play(turn, retry)
        turn, recalled = self.send("Đọc lại hai điểm đón giúp tôi.", intent="CONTINUE", action="RECALL_CHOICES")
        self.assertIn("Số 2, Ga Long Biên", recalled.text)
        self.play(turn, recalled)
        _, route = self.send("Số hai", action="CONTINUE", candidate_number=2)
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
        self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_indirect_question_about_choices_reads_the_list_without_acting_on_a_selection(self):
        turn, reply, choices = self.candidate_list_turn(slot="dropoff")
        self.play(turn, reply)
        wording = "Em quên mất chỗ nào là chỗ nào rồi, hình như là số hai?"
        turn, recalled = self.send(wording, intent="CONTINUE", action="RECALL_CHOICES", route_updates={
            "pickup": address_update(),
            "dropoff": address_update("SELECT", number=2, evidence="số hai"),
        })
        self.assertEqual(recalled.presentation.binding["purpose"], "CANDIDATE_LIST")
        self.assertIn("Số 1, Ga Hà Nội", recalled.text)
        self.assertIn("Số 2, Ga Long Biên", recalled.text)
        self.play(turn, recalled)
        _, chosen = self.send("Số một", intent="CONTINUE", action="UNCLEAR")
        self.assertEqual(chosen.presentation.binding["dropoff_candidate_id"], choices[0]["candidate_id"])
        self.assertEqual(self.search_queries(), [])

    def test_recall_request_with_handoff_never_applies_a_preference(self):
        turn, reply, _ = self.candidate_list_turn()
        self.play(turn, reply)
        text = "Em quên số một ở đâu, cho em gặp tổng đài viên"
        _, answer = self.send(text, intent="HANDOFF", action="RECALL_CHOICES", route_updates={
            "pickup": address_update("SELECT", number=1, evidence="số một"), "dropoff": address_update(),
        })
        self.assertTrue(answer.handoff)
        self.assertFalse(self.backend.selected_draft)
        self.assertFalse(self.backend.bookings)

    def test_typed_choice_and_independent_set_preserve_the_selected_head(self):
        turn, reply, choices = self.candidate_list_turn(slot="dropoff")
        self.play(turn, reply)
        expiry = self.backend.candidates["dropoff"]["expires_at"]
        _, route = self.send(
            "Số hai, còn đón ở Nhà Hát Lớn", action="CONTINUE",
            route_updates={
                "pickup": address_update("SET", query="Nhà Hát Lớn", evidence="đón ở Nhà Hát Lớn"),
                "dropoff": address_update("SELECT", number=2, evidence="Số hai"),
            },
        )
        self.assertEqual(route.presentation.binding["dropoff_candidate_id"], choices[1]["candidate_id"])
        self.assertEqual(self.backend.candidates["dropoff"]["expires_at"], expiry)
        self.assertEqual(self.search_queries(), [("PICKUP", "Nhà Hát Lớn")])
        self.assertFalse(self.backend.route_confirmed)

    def test_typed_bare_and_colloquial_ordinals_require_the_played_list(self):
        for wording in ("2", "hai", "cái thứ hai", "À, số hai", "Tôi chọn ghim thứ hai"):
            with self.subTest(wording=wording):
                self.setUp()
                turn, reply, choices = self.candidate_list_turn()
                self.play(turn, reply)
                _, route = self.send(
                    wording, action="CONTINUE",
                    route_updates={"pickup": address_update("SELECT", number=2, evidence=wording),
                                   "dropoff": address_update()},
                )
                self.assertEqual(route.presentation.binding.get("pickup_candidate_id"), choices[1]["candidate_id"])

    def test_vietmap_spoken_choice_is_saved_as_draft_before_route_assent(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: ([], None))
        turn, reply, choices = self.candidate_list_turn()
        self.play(turn, reply)
        _, route = self.send(
            "Số 2", action="CONTINUE",
            route_updates={"pickup": address_update("SELECT", number=2, evidence="Số 2"),
                           "dropoff": address_update()},
        )
        self.assertEqual(self.backend.selected_draft["pickup"], choices[1]["address"])
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertEqual(route.presentation.revision, self.backend.revision)
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active)

    def test_prefilled_device_pickup_sets_destination_context_for_bare_place(self):
        pickup = {"display_address": "Lăng Bác", "source": "DEVICE_LOCATION"}
        pickup_id = str(uuid4())
        self.backend.voice_mode = "LIVE"
        self.backend.selected_draft["pickup"] = pickup
        self.backend.candidates["pickup"] = {
            "candidates": [{"candidate_id": pickup_id, "label": "Lăng Bác", "address": pickup}],
            "expires_at": (datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
        }

        def interpret(text, context):
            self.assertEqual(context["clarification"], "dropoff")
            return self.interpret(text, context)

        self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda _text, _slot, query: ([{"display_address": query}], None))
        _, route = self.send("Văn Miếu", action="CONTINUE", route_updates={
            "pickup": address_update(), "dropoff": address_update("SET", query="Văn Miếu", evidence="Văn Miếu"),
        })
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], pickup_id)
        self.assertIn("Đón tại Vị trí hiện tại, đến Văn Miếu", route.text)
        _, recall = self.send("Đọc lại điểm đón")
        self.assertIn("Điểm đón là Vị trí hiện tại.", recall.text)
        self.assertEqual(self.backend.selected_draft["pickup"], pickup)
        self.assertFalse(self.backend.route_confirmed)

    def test_structured_dialogue_distinguishes_replacement_from_refinement(self):
        for resolution, expected in (("REPLACE", "Nhà hát lớn"), ("REFINE", "Bến cũ Nhà hát lớn")):
            with self.subTest(resolution=resolution):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                calls = []
                contexts = []

                def lookup(_text, role, query):
                    calls.append((role, query))
                    return [], None

                def interpret(text, context):
                    contexts.append(context)
                    return self.interpret(text, context)

                self.graph = VoiceBookingGraph(
                    interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                    address_lookup=lookup, structured_dialogue=True,
                )
                for text, query, operation in (
                    ("Tôi cần đến Bến cũ", "Bến cũ", "REPLACE"),
                    ("Thôi lấy Nhà hát lớn giúp tôi", "Nhà hát lớn", resolution),
                ):
                    self.send(text, intent="BOOK", action="CONTINUE", dialogue_control="CONTINUE", route_updates={
                        "pickup": {**address_update(), "resolution": None},
                        "dropoff": {**address_update("SET", query=query, evidence=text), "resolution": operation},
                    })
                self.assertEqual(calls, [("dropoff", "Bến cũ"), ("dropoff", expected)])
                self.assertEqual(contexts[1]["waiting_for"], "ADDRESS_DETAIL")
                self.assertEqual(contexts[1]["recent_turns"][0]["customer"], "Tôi cần đến Bến cũ")
                self.assertFalse(self.backend.bookings)

    def test_structured_restart_supersedes_current_route_and_waits_for_missing_role(self):
        self.backend.voice_mode = "LIVE"
        queries = []

        def lookup(_text, role, query):
            queries.append((role, query))
            return [{"display_address": query}], None

        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lookup, structured_dialogue=True)
        keep = {**address_update(), "resolution": None}

        def sent(text, pickup=None, dropoff=None, control="CONTINUE"):
            updates = {
                role: {**address_update("SET", query=query, evidence=text), "resolution": "REPLACE"} if query else keep
                for role, query in (("pickup", pickup), ("dropoff", dropoff))
            }
            return self.send(text, intent="BOOK", action="CONTINUE", dialogue_control=control, route_updates=updates)

        turn, first = sent("Đón ở Bến xe Giáp Bát đi Bảo tàng Dân tộc học",
                           "Bến xe Giáp Bát", "Bảo tàng Dân tộc học")
        self.play(turn, first)
        _, missing = sent("Bỏ chuyến vừa nói làm chuyến khác đón tôi ở Ga Hà Nội",
                          "Ga Hà Nội", control="RESTART")
        self.assertEqual(missing.clarification, "dropoff")
        self.assertIsNone(missing.presentation)
        _, same_connection = sent("Tiếp tục yêu cầu mới")
        self.assertEqual(same_connection.clarification, "dropoff")
        self.graph.close(self.call, reconnect_customer_id=self.customer)
        _, reconnected = sent("Tiếp tục yêu cầu mới")
        self.assertEqual(reconnected.clarification, "dropoff", reconnected.text)
        self.assertIsNone(reconnected.presentation)
        self.assertIsNone(self.backend.candidates["dropoff"])
        _, route = sent("Tôi xuống ở Công viên Thống Nhất", dropoff="Công viên Thống Nhất")
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
        self.assertIn("Ga Hà Nội", route.text)
        self.assertIn("Công viên Thống Nhất", route.text)
        self.assertNotIn("Bảo tàng", route.text)
        self.assertFalse(self.backend.route_confirmed or self.backend.bookings)
        self.assertEqual(len(queries), 4)

    def test_structured_restart_clears_confirmed_route_before_repeat(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
            address_lookup=lambda *_: self.fail("Restart and repeat should not look up addresses."),
            structured_dialogue=True,
        )
        old_route = {"pickup": "Cầu Long Biên", "dropoff": "Công viên Thống Nhất"}
        self.backend.selected_draft = {role: {"display_address": name} for role, name in old_route.items()}
        for role, address in self.backend.selected_draft.items():
            self.backend.candidates[role] = {"candidates": [{
                "candidate_id": str(uuid4()), "label": address["display_address"], "address": address,
            }]}
        self.backend.route_confirmed = self.backend.quote_active = self.backend.confirmation_active = True
        keep = {role: {**address_update(), "resolution": None} for role in old_route}
        before = self.backend.revision
        with patch.object(self.backend, "quote", return_value={
            **self.backend.quote(None, self.backend.quote_id), **self.backend.selected_draft,
        }):
            _, started = self.send("Bỏ chuyến vừa rồi bắt đầu một chuyến mới", intent="BOOK", action="CONTINUE",
                                   dialogue_control="RESTART", route_updates=keep)
            _, repeated = self.send("Nhắc lại hai điểm giúp tôi", intent="CONTINUE", action="CONTINUE",
                                    dialogue_control="REPEAT_ROUTE", route_updates=keep)
        self.assertEqual(started.clarification, "pickup")
        self.assertNotIn(old_route["pickup"], repeated.text)
        self.assertNotIn(old_route["dropoff"], repeated.text)
        self.assertEqual(self.backend.revision, before + 1)
        self.assertFalse(self.backend.selected_draft or self.backend.route_confirmed or self.backend.quote_active
                         or self.backend.confirmation_active or self.backend.bookings)

    def test_structured_restart_returns_booking_message_if_booking_wins_the_race(self):
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       structured_dialogue=True)
        keep = {**address_update(), "resolution": None}
        booked = GsmError(409, "BOOKING_ALREADY_CREATED", "Booking won the call lock.")
        with patch.object(self.backend, "reset_draft", side_effect=booked) as reset:
            _, reply = self.send("Bỏ tuyến cũ để bắt đầu lại", intent="BOOK", action="CONTINUE",
                                 dialogue_control="RESTART", route_updates={"pickup": keep, "dropoff": keep})
        reset.assert_called_once()
        self.assertIn("Đã ghi nhận chuyến", reply.text)
        self.assertIsNone(reply.presentation)

    def test_structured_selection_binds_to_played_list_without_keyword(self):
        self.backend.voice_mode = "LIVE"

        def interpret(text, context):
            raw = self.interpret(text, context)
            return {**raw, "route_updates": {
                role: {"resolution": None, **update} for role, update in raw["route_updates"].items()
            }}

        self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: self.fail("Selection must not search"),
                                       structured_dialogue=True)
        turn, menu, choices = self.candidate_list_turn()
        self.play(turn, menu)
        _, route = self.send("Phương án thứ nhì giúp tôi", intent="CONTINUE", action="SELECT",
                             dialogue_control="CONTINUE", route_updates={
                                 "pickup": {**address_update("SELECT", number=2, evidence="Phương án thứ nhì"), "resolution": None},
                                 "dropoff": {**address_update(), "resolution": None},
                             })
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_fare_speaks_device_pickup_while_pricing_the_verified_address(self):
        pickup = {"display_address": "Nhà Hát Lớn", "source": "DEVICE_LOCATION"}
        self.backend.selected_draft["pickup"] = pickup
        self.backend.candidates["pickup"] = {
            "expires_at": (datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
            "candidates": [{"candidate_id": str(uuid4()), "label": pickup["display_address"], "address": pickup}],
        }
        _, reply = self.send("Hỏi giá từ đây đến Ga Hà Nội", intent="FARE", dropoff="Ga Hà Nội")
        self.assertIn("Giá tham khảo từ Vị trí hiện tại đến Ga Hà Nội.", reply.text)
        self.assertEqual(self.backend.fare_estimates[0][0], pickup)
        self.assertEqual(self.backend.fare_searches, ["Ga Hà Nội"])

    def test_structured_device_pickup_uses_only_a_current_verified_self_location(self):
        variants = (
            ("Đón ở vị trí hiện tại, đi đến VinUni.", "Đón ở vị trí hiện tại", "VinUni", "verified"),
            ("Đón tôi ở đây.", "Đón tôi ở đây", None, "suggested"),
            ("Đón tại chỗ tôi đang đứng.", "Đón tại chỗ tôi đang đứng", None, "missing"),
            ("Đón tôi ở đây.", "Đón tôi ở đây", None, "expired"),
            ("Đón tôi ở đây.", "Đón tôi ở đây", None, "other"),
        )
        for text, evidence, destination, location in variants:
            with self.subTest(location=location):
                self.setUp()
                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               structured_dialogue=True)
                if location != "missing":
                    pickup = place_record("Địa chỉ gần thiết bị")
                    pickup["address"]["source"] = "DEVICE_LOCATION"
                    self.backend.candidates["pickup"] = {
                        "expires_at": (datetime.now(UTC) + timedelta(minutes=-1 if location == "expired" else 1)).isoformat(),
                        "candidates": [pickup],
                    }
                    if location != "suggested":
                        self.backend.selected_draft["pickup"] = pickup["address"]
                if location == "other":
                    self.backend.booking_for = "OTHER"
                dropoff = place_record("VinUni")
                dropoff["label"] = "VinUni"
                if not destination:
                    self.backend.selected_draft["dropoff"] = dropoff["address"]
                    self.backend.candidates["dropoff"] = {"candidates": [dropoff]}
                _, reply = self.send(text, intent="BOOK", action="CONTINUE", dialogue_control="CONTINUE",
                                     route_updates={
                                         "pickup": {**address_update("USE_DEVICE_LOCATION", evidence=evidence), "resolution": None},
                                         "dropoff": {**address_update("SET", query=destination, evidence="đến VinUni"),
                                                     "resolution": "REPLACE"} if destination else
                                         {**address_update(), "resolution": None},
                                     })
                if location in {"verified", "suggested"}:
                    self.assertIn("Vị trí hiện tại", reply.text)
                    self.assertIn("VinUni", reply.text)
                    self.assertNotIn(pickup["address"]["display_address"], reply.text)
                    self.assertEqual(self.backend.selected_draft["pickup"]["location"], pickup["address"]["location"])
                else:
                    self.assertEqual(reply.clarification, "pickup")
                    self.assertIn("địa chỉ đón", reply.text)
                if not destination:
                    self.assertEqual(self.backend.selected_draft["dropoff"], dropoff["address"])
                self.assertTrue(all(args["slot"] == "DROPOFF" for name, args in self.backend.commands if name == "search_address"))
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_structured_device_pickup_fare_does_not_price_or_change_the_old_pickup(self):
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       structured_dialogue=True)
        old, gps, dropoff = (place_record(label) for label in ("Ga Hà Nội", "Địa chỉ gần thiết bị", "VinUni"))
        gps["address"]["source"] = "DEVICE_LOCATION"
        gps["address"]["location"] = {"lat": 20.99, "lng": 105.94}
        self.backend.selected_draft = {"pickup": old["address"], "dropoff": dropoff["address"]}
        self.backend.candidates = {"pickup": {"candidates": [old, gps]}, "dropoff": {"candidates": [dropoff]}}
        _, reply = self.send("Hỏi giá từ vị trí hiện tại", intent="FARE", action="CONTINUE", dialogue_control="CONTINUE",
                             route_updates={
                                 "pickup": {**address_update("USE_DEVICE_LOCATION", evidence="từ vị trí hiện tại"), "resolution": None},
                                 "dropoff": {**address_update(), "resolution": None},
                             })
        self.assertIn("Vị trí hiện tại", reply.text)
        self.assertEqual(self.backend.fare_estimates[0][0], gps["address"])
        self.assertEqual(self.backend.selected_draft["pickup"], old["address"])

    def test_here_only_reuses_a_current_device_pickup_for_the_same_rider(self):
        examples = [
            ("DEVICE_LOCATION", "SELF", 5, "vị trí hiện tại", "Ga Hà Nội", True),
            ("TEXT_SEARCH", "SELF", 5, "đây", "Ga Hà Nội", False),
            ("REBOOK", "SELF", 5, "đây", "Ga Hà Nội", False),
            ("DEVICE_LOCATION", "OTHER", 5, "đây", "Ga Hà Nội", False),
            ("DEVICE_LOCATION", "SELF", -5, "đây", "Ga Hà Nội", False),
            ("DEVICE_LOCATION", "SELF", 5, "Nhà hàng Đây", "Ga Hà Nội", False),
            ("DEVICE_LOCATION", "SELF", 5, "Ga Hà Nội", "đây", False),
        ]
        for source, rider, minutes, origin, destination, reuse in examples:
            with self.subTest(source=source, rider=rider, minutes=minutes, origin=origin, destination=destination):
                self.setUp()
                verified = {"display_address": "Nhà Hát Lớn", "source": source}
                self.backend.booking_for = rider
                self.backend.selected_draft["pickup"] = verified
                self.backend.candidates["pickup"] = {
                    "expires_at": (datetime.now(UTC) + timedelta(minutes=minutes)).isoformat(),
                    "candidates": [{"candidate_id": str(uuid4()), "label": verified["display_address"], "address": verified}],
                }
                self.send(f"Hỏi giá từ {origin} đến {destination}", intent="FARE", pickup=origin, dropoff=destination)
                start, end, _ = self.backend.fare_estimates[0]
                self.assertEqual(start["display_address"], verified["display_address"] if reuse else origin)
                self.assertEqual(end["display_address"], destination)

    def test_typed_choice_survives_an_unclear_opposite_role_in_same_turn(self):
        turn, reply, choices = self.candidate_list_turn()
        self.play(turn, reply)
        _, retry = self.send(
            "Số 2, còn điểm đến là Ga A hay Ga B", action="CONTINUE",
            route_updates={
                "pickup": address_update("SELECT", number=2, evidence="Số 2"),
                "dropoff": address_update("UNCLEAR", evidence="điểm đến là Ga A hay Ga B"),
            },
        )
        self.assertEqual(retry.clarification, "dropoff")
        _, route = self.send(
            "Điểm đến là Ga Hà Nội", action="CONTINUE",
            route_updates={"pickup": address_update(),
                           "dropoff": address_update("SET", query="Ga Hà Nội", evidence="Điểm đến là Ga Hà Nội")},
        )
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertEqual(self.search_queries(), [("DROPOFF", "Ga Hà Nội")])

    def test_typed_conflicting_omitted_name_preserves_independent_edit_and_requires_new_choice(self):
        turn, reply, choices = self.candidate_list_turn()
        self.play(turn, reply)
        _, retry = self.send(
            "Số hai Ga Hà Nội, còn đến Nhà Hát Lớn", action="CONTINUE",
            route_updates={
                "pickup": address_update("SELECT", number=2, evidence="Số hai"),
                "dropoff": address_update("SET", query="Nhà Hát Lớn", evidence="đến Nhà Hát Lớn"),
            },
        )
        self.assertEqual(retry.clarification, "pickup")
        self.assertEqual(self.search_queries(), [("DROPOFF", "Nhà Hát Lớn")])
        keep = {"pickup": address_update(), "dropoff": address_update()}
        turn, retry = self.send("Đúng rồi", action="CONFIRM", route_updates=keep)
        self.assertEqual(retry.clarification, "pickup")
        self.assertFalse(self.backend.route_confirmed)
        self.play(turn, retry)
        _, route = self.send(
            "Ga Long Biên", action="CONTINUE",
            route_updates={**keep, "pickup": address_update("SELECT", name="Ga Long Biên", evidence="Ga Long Biên")},
        )
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertFalse(self.backend.quote_active)

    def test_typed_malformed_route_will_not_search_using_legacy_fields(self):
        _, reply = self.send(
            "Đón tại Ga Hà Nội", action="CONTINUE", pickup="Ga Hà Nội", route_updates={"pickup": None},
        )
        self.assertEqual(reply.clarification, "pickup")
        self.assertEqual(self.search_queries(), [])
        self.assertFalse(self.backend.route_confirmed)

    def test_bare_address_mislabeled_for_opposite_slot_keeps_the_asked_role(self):
        pickup = {"candidate_id": str(uuid4()), "label": "Ga Hà Nội"}
        self.backend.candidates["pickup"] = {"candidates": [pickup]}
        _, question = self.send("Đặt xe", intent="BOOK")
        self.assertEqual(question.clarification, "dropoff")
        _, retry = self.send(
            "Dạ Nhà Hát Lớn ạ", action="CONTINUE",
            route_updates={"pickup": address_update("SET", query="Nhà Hát Lớn", evidence="Nhà Hát Lớn"),
                           "dropoff": address_update()},
        )
        self.assertEqual(retry.clarification, "dropoff")
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.candidates["pickup"]["candidates"], [pickup])

    def test_typed_fare_name_choice_uses_local_list_and_no_booking_mutation(self):
        turn, reply, choices = self.candidate_list_turn(intent="FARE")
        self.play(turn, reply)
        _, fare = self.send(
            "Ga Long Biên", action="CONTINUE",
            route_updates={
                "pickup": address_update("SELECT", name="Ga Long Biên", evidence="Ga Long Biên"),
                "dropoff": address_update(),
            },
        )
        self.assertIn("Giá tham khảo", fare.text)
        self.assertEqual(self.backend.fare_estimates[0][0], choices[1]["address"])
        self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
        self.assertEqual(self.backend.receipts, [])

    def test_typed_ordinal_mislabeled_as_search_is_blocked_but_street_number_is_allowed(self):
        self.candidate_list_turn()
        _, retry = self.send(
            "Số hai Ga Hà Nội", action="CONTINUE",
            route_updates={"pickup": address_update("SET", query="Ga Hà Nội", evidence="Số hai Ga Hà Nội"),
                           "dropoff": address_update()},
        )
        self.assertEqual(retry.clarification, "pickup")
        self.assertEqual(self.search_queries(), [])
        _, route = self.send(
            "Số 2 phố Tràng Tiền", action="CONTINUE",
            route_updates={"pickup": address_update("SET", query="Số 2 phố Tràng Tiền", evidence="Số 2 phố Tràng Tiền"),
                           "dropoff": address_update()},
        )
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(self.search_queries(), [("PICKUP", "Số 2 phố Tràng Tiền")])

    def test_typed_numbered_address_without_street_keyword_is_a_new_query(self):
        self.candidate_list_turn()
        _, route = self.send(
            "Số 2 Lạc Long Quân", action="CONTINUE",
            route_updates={"pickup": address_update("SET", query="Số 2 Lạc Long Quân", evidence="Số 2 Lạc Long Quân"),
                           "dropoff": address_update()},
        )
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(self.search_queries(), [("PICKUP", "Số 2 Lạc Long Quân")])

    def test_typed_candidate_name_mislabeled_as_set_requires_a_played_offer(self):
        turn, list_reply, _ = self.candidate_list_turn()
        _, reply = self.send(
            "Ga Long Biên", action="CONTINUE",
            route_updates={"pickup": address_update("SET", query="Ga Long Biên", evidence="Ga Long Biên"),
                           "dropoff": address_update()},
        )
        self.assertFalse(self.graph.playback_finished(turn, uuid4(), list_reply.presentation))
        self.assertEqual(reply.clarification, "pickup")
        self.assertEqual(self.search_queries(), [])

    def test_candidate_proof_expires_or_rejects_another_set_in_the_same_revision(self):
        for change in ("expiry", "set_identity", "cancel"):
            with self.subTest(change=change):
                self.setUp()
                turn, reply, _ = self.candidate_list_turn()
                self.play(turn, reply)
                if change == "expiry":
                    self.backend.candidates["pickup"]["expires_at"] = datetime.now(UTC).isoformat()
                elif change == "set_identity":
                    self.backend.candidates["pickup"]["candidate_set_id"] = str(uuid4())
                else:
                    self.graph.discard_playback(self.call)
                _, retry = self.send(
                    "Số hai", action="CONTINUE",
                    route_updates={"pickup": address_update("SELECT", number=2, evidence="Số hai"),
                                   "dropoff": address_update()},
                )
                self.assertEqual(retry.clarification, "pickup")
                self.assertEqual(self.search_queries(), [])
                self.assertEqual(self.backend.receipts, [])

    def test_two_address_commands_chain_returned_revision_and_fail_closed_on_screen_change(self):
        tool = self.backend.tool
        received = []

        def race(name, arguments):
            if name != "search_address":
                return tool(name, arguments)
            received.append(arguments["expected_context_revision"])
            if len(received) == 2:
                self.assertEqual(self.backend.revision, 2)
                raise GsmError(409, "STALE_CONTEXT", "Fixture context changed.")
            result = tool(name, arguments)
            self.backend.revision += 1  # A screen edit after the voice tool returned.
            return result

        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: race)
        route_updates = {
            "pickup": address_update("SET", query="Ga Hà Nội", evidence="đón tại Ga Hà Nội"),
            "dropoff": address_update("SET", query="Hồ Gươm", evidence="đến Hồ Gươm"),
        }
        _, retry = self.send("đón tại Ga Hà Nội, đến Hồ Gươm", intent="BOOK", route_updates=route_updates)
        self.assertEqual(received, [0, 1])
        self.assertIsNone(retry.presentation)
        self.assertEqual(self.search_queries(), [("PICKUP", "Ga Hà Nội")])
        self.assertFalse(self.backend.route_confirmed)

    def test_candidate_choice_rechecks_revision_after_interpretation(self):
        def interpret(text, context):
            if text == "Số hai":
                self.backend.revision += 1  # A rival screen edit during language understanding.
            return self.interpret(text, context)

        self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _: self.backend.tool)
        turn, reply, _ = self.candidate_list_turn()
        self.play(turn, reply)
        _, retry = self.send(
            "Số hai", action="CONTINUE",
            route_updates={"pickup": address_update("SELECT", number=2, evidence="Số hai"),
                           "dropoff": address_update()},
        )
        self.assertIsNone(retry.presentation)
        _, again = self.send("Nói lại", action="CONTINUE")
        self.assertEqual(again.clarification, "pickup")
        self.assertEqual(self.search_queries(), [])

    def test_selected_candidate_survives_opposite_provider_error_and_correction(self):
        tool = self.backend.tool

        def lookup(name, arguments):
            if name == "search_address" and arguments["query"] == "Địa chỉ lỗi":
                raise GsmError(503, "PROVIDER_UNAVAILABLE", "Fixture provider error.")
            return tool(name, arguments)

        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: lookup)
        turn, reply, choices = self.candidate_list_turn()
        self.play(turn, reply)
        self.send(
            "Số hai, còn đến Địa chỉ lỗi", action="CONTINUE",
            route_updates={"pickup": address_update("SELECT", number=2, evidence="Số hai"),
                           "dropoff": address_update("SET", query="Địa chỉ lỗi", evidence="đến Địa chỉ lỗi")},
        )
        _, unresolved = self.send("Đúng rồi", action="CONFIRM")
        self.assertEqual(unresolved.clarification, "dropoff")
        self.assertFalse(self.backend.route_confirmed)
        _, route = self.send(
            "Điểm đến là Nhà Hát Lớn", action="CONTINUE",
            route_updates={"pickup": address_update(),
                           "dropoff": address_update("SET", query="Nhà Hát Lớn", evidence="Điểm đến là Nhà Hát Lớn")},
        )
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertEqual(self.search_queries(), [("DROPOFF", "Nhà Hát Lớn")])

    def test_judge_format_question_uses_only_persisted_opposite_endpoint(self):
        for failed, opposite in (("dropoff", "empty"), ("dropoff", "draft"), ("pickup", "selected"),
                                 ("dropoff", "replace_both")):
            with self.subTest(failed=failed, opposite=opposite):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                other = "dropoff" if failed == "pickup" else "pickup"
                if opposite in {"draft", "replace_both"}:
                    self.backend.selected_draft[other] = place_record("Địa điểm đã chọn")["address"]
                if opposite == "selected":
                    choices = [place_record("Cổng Bắc"), place_record("Cổng Nam")]
                    self.backend.candidates[other] = {"candidates": choices}
                before = deepcopy(self.backend.tool("read_call", {})["state_snapshot"])
                calls = []

                def lookup(_text, slot, query):
                    calls.append(slot)
                    if slot == failed:
                        raise GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Fixture judge format.")
                    return [place_record(query)["address"]], None

                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               address_lookup=lookup)
                if opposite == "selected":
                    scope = FinalTurn(self.customer, self.call, self.backend.epoch, uuid4(), "")
                    self.graph._call_for(scope).selected[other] = choices[1]["candidate_id"]
                both = opposite in {"empty", "replace_both"}
                text = "Từ Ga Hà Nội đến Hồ Hoàn Kiếm" if both else (
                    "Đón tôi tại Ga Hà Nội" if failed == "pickup" else "Điểm đến là Hồ Hoàn Kiếm"
                )
                observed, reply = self.send(text, intent="BOOK", route_updates={
                    "pickup": address_update("SET", query="Ga Hà Nội", evidence="Từ Ga Hà Nội"),
                    "dropoff": address_update("SET", query="Hồ Hoàn Kiếm", evidence="đến Hồ Hoàn Kiếm"),
                } if both else {
                    other: address_update(), failed: address_update(
                        "SET", query="Ga Hà Nội" if failed == "pickup" else "Hồ Hoàn Kiếm", evidence=text,
                    ),
                })
                self.assertEqual(calls, ["pickup", "dropoff"] if both else [failed])
                point = "điểm đón" if failed == "pickup" else "điểm đến"
                self.assertIn(f"chưa xác minh được {'hai địa chỉ' if both else point}", reply.text)
                self.assertIn("tổng đài viên", reply.text)
                self.assertEqual(reply.clarification, "addresses" if both else failed)
                self.assertIsNone(reply.presentation)
                self.assertEqual(self.backend.revision, 0)
                self.assertEqual(self.backend.tool("read_call", {})["state_snapshot"], before)
                if opposite == "selected":
                    self.assertEqual(self.graph._call_for(observed).selected[other], choices[1]["candidate_id"])

    def test_failed_replacement_pair_cannot_read_back_the_previous_destination_on_retry(self):
        self.route()
        self.backend.voice_mode = "LIVE"
        gate = "cổng số 37 Bến xe Mỹ Đình"

        def lookup(_text, _slot, query):
            if query == gate:
                raise GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Fixture")
            return [place_record(query)["address"]], None

        with patch.object(self.graph, "_address_lookup", side_effect=lookup):
            _, failed = self.send(f"Đón tôi tại {gate}, đến Tràng Tiền.", intent="BOOK", route_updates={
                "pickup": address_update("SET", query=gate, evidence=gate),
                "dropoff": address_update("SET", query="Tràng Tiền", evidence="Tràng Tiền"),
            })
            self.assertEqual(failed.clarification, "addresses")
            _, retry = self.send("Đón ở Bến xe Mỹ Đình.", intent="BOOK", route_updates={
                "pickup": address_update("SET", query="Bến xe Mỹ Đình", evidence="Bến xe Mỹ Đình"),
                "dropoff": address_update(),
            })
            self.assertEqual(retry.clarification, "dropoff")
            self.assertIsNone(retry.presentation)
            _, route = self.send("Đến Tràng Tiền.", intent="BOOK", route_updates={
                "pickup": address_update(), "dropoff": address_update("SET", query="Tràng Tiền", evidence="Tràng Tiền"),
            })
        self.assertIn("Đón tại Bến xe Mỹ Đình, đến Tràng Tiền", route.text)
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")
        self.assertFalse(self.backend.quote_active or self.backend.bookings)

    def test_failed_pair_never_offers_the_old_station_list_for_the_new_endpoint(self):
        self.backend.voice_mode = "LIVE"
        old = [place_record("Ga Hà Nội cổng A"), place_record("Ga Hà Nội cổng B")]
        self.backend.candidates["dropoff"] = {"candidates": old}
        self.backend.selected_draft["dropoff"] = old[0]["address"]
        gate = "cổng số 37 Bến xe Mỹ Đình"
        with patch.object(self.graph, "_address_lookup", side_effect=[
            GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Fixture"),
            ([place_record("Bến xe Mỹ Đình")["address"]], None),
            ([place_record("Tràng Tiền")["address"]], None),
        ]):
            self.send(f"Đón ở {gate}, đến Tràng Tiền.", intent="BOOK", route_updates={
                "pickup": address_update("SET", query=gate, evidence=gate),
                "dropoff": address_update("SET", query="Tràng Tiền", evidence="Tràng Tiền"),
            })
            _, retry = self.send("Đón ở Bến xe Mỹ Đình.", intent="BOOK", route_updates={
                "pickup": address_update("SET", query="Bến xe Mỹ Đình", evidence="Bến xe Mỹ Đình"),
                "dropoff": address_update(),
            })
            self.assertEqual(retry.clarification, "dropoff")
            self.assertIsNone(retry.presentation)
            _, ordinal = self.send("Số hai.", intent="BOOK", route_updates={
                "pickup": address_update(), "dropoff": address_update("SELECT", number=2, evidence="Số hai"),
            })
            self.assertIsNone(ordinal.presentation)
            self.assertEqual(self.backend.candidates["dropoff"]["candidates"], old)
            _, fresh = self.send("Đến Tràng Tiền.", intent="BOOK", route_updates={
                "pickup": address_update(), "dropoff": address_update("SET", query="Tràng Tiền", evidence="Tràng Tiền"),
            })
        self.assertIn("Bến xe Mỹ Đình, đến Tràng Tiền", fresh.text)
        self.assertEqual(fresh.presentation.binding["purpose"], "ROUTE")
        self.assertFalse(self.backend.bookings)

    def failed_pickup_then_gps_suggestions(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: self.fail("Selecting a listed GPS pin needs no lookup"))
        old, destination, first, second = (place_record(label) for label in
                                          ("Ga cũ", "Nhà hát", "Bưu điện", "Bảo tàng"))
        for point in (old, destination, first, second):
            point["label"] = point["address"]["display_address"]
        for point in (first, second):
            point["address"]["source"] = "DEVICE_LOCATION"
        self.backend.candidates = {slot: {"candidates": [point]} for slot, point in
                                   (("pickup", old), ("dropoff", destination))}
        self.backend.selected_draft = {"pickup": old["address"], "dropoff": destination["address"]}
        scope = VoiceScope(self.customer, self.call, self.backend.epoch)
        call = self.graph._call_for(scope)
        call.selected["pickup"] = old["candidate_id"]
        self.fail_pickup_replacement()
        # GPS suggest_location retains the selected address and appends its original candidate.
        self.backend.revision += 1
        self.backend.candidates["pickup"] = {
            "candidate_set_id": str(uuid4()), "expires_at": (datetime.now(UTC) + timedelta(minutes=5)).isoformat(),
            "candidates": [first, second, old],
        }
        return call, old, first, second

    def fail_pickup_replacement(self):
        with patch.object(self.graph, "_address_lookup",
                          side_effect=GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Fixture")):
            _, reply = self.send("Đổi điểm đón sang Ga mới.", intent="BOOK", route_updates={
                "pickup": address_update("SET", query="Ga mới", evidence="điểm đón sang Ga mới"),
                "dropoff": address_update(),
            })
        self.assertEqual(reply.clarification, "pickup")

    def test_gps_mixed_candidates_bind_only_fresh_choices_across_recall_and_select(self):
        call, old, first, second = self.failed_pickup_then_gps_suggestions()
        stored = self.backend.candidates["pickup"]
        original = deepcopy(self.backend.tool("read_call", {}))
        turn, choices = self.send("Tôi muốn đặt xe.", intent="BOOK")
        menu = choices.presentation.candidate_list
        self.assertEqual([c.candidate_id for c in menu.choices], [first["candidate_id"], second["candidate_id"]])
        self.assertEqual(menu.set_identity[:2], (stored["candidate_set_id"], stored["expires_at"]))
        self.assertNotIn("Ga cũ", choices.text)
        self.assertNotIn("pickup", call.selected)
        self.play(turn, choices)
        turn, recalled = self.send("Đọc lại các lựa chọn.", action="RECALL_CHOICES")
        self.assertEqual(recalled.presentation.candidate_list.choices, menu.choices)
        self.assertNotIn("Ga cũ", recalled.text)
        self.assertEqual(original, self.backend.tool("read_call", {}))

        self.play(turn, recalled)
        turn, invalid = self.send("Số ba.", intent="BOOK", route_updates={
            "pickup": address_update("SELECT", number=3, evidence="Số ba"), "dropoff": address_update(),
        })
        self.assertEqual(invalid.presentation.candidate_list.choices, menu.choices)
        self.assertEqual(original, self.backend.tool("read_call", {}))
        self.play(turn, invalid)
        stored["candidates"] = [second, old, first]
        select = {"pickup": address_update("SELECT", number=1, evidence="Số một"), "dropoff": address_update()}
        turn, reordered = self.send("Số một.", intent="BOOK", route_updates=select)
        self.assertEqual([c.candidate_id for c in reordered.presentation.candidate_list.choices],
                         [second["candidate_id"], first["candidate_id"]])
        self.assertEqual(self.backend.selected_draft["pickup"], old["address"])
        self.play(turn, reordered)
        _, route = self.send("Số một.", intent="BOOK", route_updates=select)
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], second["candidate_id"])
        self.assertEqual(self.backend.selected_draft["pickup"], second["address"])
        self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_single_fresh_gps_pin_at_the_retired_address_still_needs_an_explicit_choice(self):
        call, old, fresh, _ = self.failed_pickup_then_gps_suggestions()
        # A second reverse lookup can return exactly the same Address with a different ID.
        old["address"] = deepcopy(fresh["address"])
        self.backend.selected_draft["pickup"] = old["address"]
        self.backend.candidates["pickup"]["candidates"] = [fresh, old]
        raw = self.backend.tool("read_call", {})
        view = call.addresses_for_dialogue(raw)
        self.assertIsNone(view["state_snapshot"]["route"].get("pickup"))
        self.assertEqual(raw["state_snapshot"]["route"]["pickup"], old["address"])
        turn, reply = self.send("Tôi muốn đặt xe.", intent="BOOK")
        self.assertEqual([item.candidate_id for item in reply.presentation.candidate_list.choices], [fresh["candidate_id"]])
        self.play(turn, reply)
        _, route = self.send("Số một.", intent="BOOK", route_updates={
            "pickup": address_update("SELECT", number=1, evidence="Số một"), "dropoff": address_update(),
        })
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], fresh["candidate_id"])
        view = call.addresses_for_dialogue(self.backend.tool("read_call", {}))
        self.assertEqual(view["state_snapshot"]["route"]["pickup"], fresh["address"])
        self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_repeated_failed_pickup_retires_each_id_until_a_fresh_gps_draft_is_selected(self):
        call, old, first, second = self.failed_pickup_then_gps_suggestions()
        self.fail_pickup_replacement()
        stored = self.backend.candidates["pickup"]
        stored["candidates"] = [old, second, first]
        original = deepcopy(self.backend.tool("read_call", {}))
        for _ in range(2):
            view = call.addresses_for_dialogue(self.backend.tool("read_call", {}))["state_snapshot"]
            self.assertIsNone(view["candidate_sets"]["pickup"])
            self.assertIsNone(view["route"]["pickup"])
        self.assertEqual(original, self.backend.tool("read_call", {}))

        fresh = {**first, "candidate_id": str(uuid4())}
        self.backend.revision += 1
        # The explicit route-draft selection narrows the set to this new candidate ID.
        stored["candidates"] = [fresh]
        self.backend.selected_draft["pickup"] = fresh["address"]
        _, route = self.send("Tôi muốn đặt xe.", intent="BOOK")
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], fresh["candidate_id"])
        self.assertIn("Vị trí hiện tại".casefold(), route.text.casefold())
        self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_failed_judged_offer_edit_preserves_route_and_blocks_old_consent(self):
        for code, expected in (
            ("ADDRESS_JUDGE_INVALID_FORMAT", "Em chưa xác minh được điểm đến trên bản đồ lúc này. "
             "Bác có thể cho em một địa chỉ khác hoặc yêu cầu gặp tổng đài viên."),
            ("PROVIDER_UNAVAILABLE", "Em chưa tra được bản đồ lúc này. Bác thử lại sau ít phút nhé."),
        ):
            with self.subTest(code=code):
                self.setUp()
                turn, route = self.route()
                self.play(turn, route)
                self.send("Đúng rồi", action="CONFIRM")
                turn, offer = self.send("Chọn xe máy", vehicle="MOTORBIKE")
                self.play(turn, offer)
                self.backend.voice_mode = "LIVE"
                before = deepcopy(self.backend.tool("read_call", {})["state_snapshot"])
                revision = self.backend.revision
                text = "Đổi điểm đến sang Tràng Tiền nhé."
                with patch.object(self.graph, "_address_lookup", side_effect=GsmError(503, code, "Fixture")) as lookup:
                    failed_turn, reply = self.send(
                        text, intent="CONTINUE", action="CONTINUE", **booking_meaning(context_edit=text),
                        route_updates={"pickup": address_update(), "dropoff": address_update(
                            "SET", query="Tràng Tiền", evidence=text,
                        )},
                    )
                lookup.assert_called_once_with(text, "dropoff", "Tràng Tiền")
                self.assertEqual(reply.text, expected)
                self.assertIsNone(reply.presentation)
                self.assertEqual(self.backend.revision, revision)
                self.assertEqual(self.backend.tool("read_call", {})["state_snapshot"],
                                 {**before, "current_confirmation_request_id": None})
                self.assertEqual(self.graph._call_for(failed_turn).blocked_offer_revision, revision)
                scope = VoiceScope(self.customer, self.call, self.backend.epoch)
                self.assertIsNone(self.graph.screen_booking_reply(scope, revision, self.backend.confirmation_id))
                self.send("Có, đặt đi.", action="CONFIRM",
                          **booking_meaning("AFFIRM", "BOOKING_OFFER", "Có, đặt đi."))
                self.assertEqual(self.backend.bookings, [])

    def venue_turn(self, mode="BOOK", *, gap=0.00057, slot="pickup"):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: ([], None))
        labels = ("Chợ Bến Thành", "Chợ Bến Thành")
        pins = [{"candidate_id": str(uuid4()), "label": label,
                 "address": {"display_address": label, "location": {"lat": 10.77, "lng": lng}}}
                for label, lng in zip(labels, (106.69, 106.69 + gap))]
        other = "dropoff" if slot == "pickup" else "pickup"
        self.backend.candidates = {slot: {"candidate_set_id": str(uuid4()), "candidates": pins}, other: {"candidates": [
            {"candidate_id": str(uuid4()), "label": "Ga Sài Gòn", "address": {"display_address": "Ga Sài Gòn"}},
        ]}}
        turn, reply = self.send("Bắt đầu", intent=mode, route_updates={"pickup": address_update(), "dropoff": address_update()})
        return turn, reply, pins

    def test_same_name_general_offer_understands_natural_acceptance_with_context(self):
        for mode in ("BOOK", "FARE"):
            with self.subTest(mode=mode):
                self.setUp()
                _, offer, pins = self.venue_turn(mode)
                fields = {"pickup": address_update(), "dropoff": address_update()}
                turn, replay = self.send("Đúng rồi, chính nó.", intent="CONTINUE", action="ACCEPT_ADDRESS_PROPOSAL",
                                         route_updates=fields)
                self.assertEqual(replay.text, offer.text)
                self.assertFalse(self.backend.selected_draft or self.backend.fare_estimates)
                self.play(turn, replay)
                with patch.object(self.graph, "_interpret", wraps=self.interpret) as interpret:
                    _, reply = self.send("Đúng rồi, chính nó.", intent="CONTINUE", action="ACCEPT_ADDRESS_PROPOSAL",
                                         route_updates=fields)
                ctx = interpret.call_args.args[1]
                self.assertEqual(ctx["waiting_for"], "ADDRESS_PROPOSAL")
                self.assertEqual(ctx["question"], offer.text)
                if mode == "BOOK":
                    self.assertEqual(reply.presentation.binding["pickup_candidate_id"], pins[0]["candidate_id"])
                else:
                    pickup, _, _ = self.backend.fare_estimates[0]
                    self.assertEqual(pickup, pins[0]["address"])

    def test_same_name_general_offer_accepts_only_the_heard_original_id(self):
        for mode, slot in (("BOOK", "pickup"), ("FARE", "dropoff")):
            with self.subTest(mode=mode):
                self.setUp()
                turn, offer, pins = self.venue_turn(mode, slot=slot)
                self.assertEqual(offer.presentation.binding["purpose"], "GENERAL_PLACE")
                self.assertIn("Chợ Bến Thành", offer.text)
                self.assertIn("Bác có muốn chọn vị trí em đề xuất", offer.text)
                self.assertEqual([choice.candidate_id for choice in offer.presentation.candidate_list.choices],
                                 [pins[0]["candidate_id"]])
                self.play(turn, offer)
                turn, again = self.send("Em vừa đề xuất chỗ nào? Đọc lại nhé.")
                self.assertEqual(again.text, offer.text)
                self.play(turn, again)
                turn, unclear = self.send("Chọn điểm này?", candidate_number=1)
                self.assertFalse(self.backend.selected_draft or self.backend.fare_estimates)
                self.play(turn, unclear)
                _, chosen = self.send("Dạ, chọn điểm này.", action="UNCLEAR")
                self.assertIn("Chợ Bến Thành", chosen.text)
                self.assertIn("Ga Sài Gòn", chosen.text)
                if mode == "BOOK":
                    self.assertEqual(chosen.presentation.binding[slot + "_candidate_id"], pins[0]["candidate_id"])
                else:
                    self.assertEqual(self.backend.fare_estimates[0][1], pins[0]["address"])
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_general_place_uncertainty_preserves_only_an_unquestioned_persisted_companion(self):
        for slot, explicit in (("pickup", False), ("dropoff", False), ("pickup", True)):
            with self.subTest(slot=slot, explicit=explicit):
                self.setUp()
                _, _, pins = self.venue_turn(slot=slot)
                other = "dropoff" if slot == "pickup" else "pickup"
                companion, = self.backend.candidates[other]["candidates"]
                self.backend.selected_draft[other] = companion["address"]
                self.backend.revision += 1  # as after the public route-draft selection
                text = "Tôi muốn đặt xe nhưng tôi không biết chọn vị trí nào."
                if explicit:
                    text = "Tôi không biết chọn vị trí nào và điểm đến cũng sai."
                turn, offer = self.send(text, intent="BOOK", action="CONTINUE", route_updates={
                    role: address_update("UNCLEAR", evidence=text) for role in ("pickup", "dropoff")})
                self.assertEqual(offer.presentation.binding["purpose"], "GENERAL_PLACE")
                self.play(turn, offer)
                _, answer = self.send("Dạ, dùng điểm này nhé.")
                self.assertEqual(self.backend.selected_draft[slot], pins[0]["address"])
                self.assertEqual(self.backend.selected_draft[other], companion["address"])
                if explicit:
                    self.assertEqual(answer.clarification, other)
                else:
                    self.assertEqual(answer.presentation.binding["purpose"], "ROUTE")
                    self.assertEqual(answer.presentation.binding[other + "_candidate_id"], companion["candidate_id"])
                    self.assertIn("Ga Sài Gòn", answer.text)
                    self.assertIn("Chợ Bến Thành", answer.text)
                self.assertFalse(self.backend.route_confirmed or self.backend.quote_active or self.backend.bookings)

    def test_unplayed_or_replaced_general_offer_cannot_select(self):
        for stale in (False, True):
            with self.subTest(stale=stale):
                self.setUp()
                turn, offer, _ = self.venue_turn()
                if stale:
                    self.play(turn, offer)
                    self.backend.candidates["pickup"]["candidate_set_id"] = str(uuid4())
                _, reply = self.send("Chọn điểm này.", candidate_number=1)
                self.assertFalse(self.backend.selected_draft or self.backend.route_confirmed or self.backend.bookings)
                self.assertNotEqual(reply.presentation and reply.presentation.binding["purpose"], "ROUTE")

    def test_declining_general_place_preserves_other_endpoint_and_accepts_a_new_address(self):
        for mode, slot in (("BOOK", "pickup"), ("FARE", "dropoff")):
            with self.subTest(mode=mode):
                self.setUp()
                turn, offer, _ = self.venue_turn(mode, slot=slot)
                self.play(turn, offer)
                _, refused = self.send("Không chọn điểm này.", action="REJECT")
                self.assertIn("gặp tổng đài viên", refused.text)
                self.assertNotIn("có muốn chọn", refused.text)
                _, retry = self.send("Không biết.", action="UNCLEAR")
                self.assertNotIn("có muốn chọn", retry.text)
                self.assertFalse(self.backend.selected_draft or self.backend.fare_estimates)
                query = "Nhà hát Thành phố"
                other = "dropoff" if slot == "pickup" else "pickup"
                text = f"Điểm {'đón' if slot == 'pickup' else 'đến'} là {query}."
                with patch.object(self.graph, "_address_lookup", return_value=([{"display_address": query}], None)):
                    _, reply = self.send(text, intent=mode, route_updates={
                        slot: address_update("SET", query=query, evidence=text), other: address_update()})
                self.assertIn(query, reply.text)
                self.assertIn("Ga Sài Gòn", reply.text)
                self.assertFalse(self.backend.bookings)

    def test_fare_gate_judge_format_allows_retry_with_only_the_missing_endpoint(self):
        self.backend.voice_mode = "LIVE"
        requested = "cổng số 37 Bến xe Mỹ Đình"
        text = f"Giá từ Hồ Gươm đến {requested}."
        self.graph = VoiceBookingGraph(
            self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
            address_lookup=lambda *_: self.fail("unexpected lookup"),
        )
        with patch.object(self.graph, "_address_lookup",
                          side_effect=GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Fixture")):
            _, failed = self.send(text, intent="FARE", route_updates={
                "pickup": address_update("SET", query="Hồ Gươm", evidence="Hồ Gươm"),
                "dropoff": address_update("SET", query=requested, evidence=requested),
            })
        self.assertIn("chưa xác minh được điểm đến", failed.text)
        self.assertIn("tổng đài viên", failed.text)
        self.assertEqual(failed.clarification, "dropoff")
        self.assertFalse(self.backend.fare_estimates)
        _, reply = self.send("Đến Ga Hà Nội.", intent="FARE", route_updates={
            "pickup": address_update(), "dropoff": address_update("SET", query="Ga Hà Nội", evidence="Ga Hà Nội"),
        })
        self.assertIn("Giá tham khảo từ Hồ Gươm đến Ga Hà Nội", reply.text)
        self.assertEqual(self.backend.fare_searches, ["Hồ Gươm", "Ga Hà Nội"])
        self.assertFalse(self.backend.selected_draft or self.backend.quote_active or self.backend.bookings)

    def test_fare_gate_retry_uses_the_new_companion_from_the_same_turn(self):
        self.backend.voice_mode = "LIVE"
        gate = "cổng số 37 Bến xe Mỹ Đình"
        with patch.object(self.graph, "_address_lookup",
                          side_effect=GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Fixture")):
            _, first = self.send("Hỏi giá từ Hồ Gươm đến Ga Hà Nội.", intent="FARE", route_updates={
                "pickup": address_update("SET", query="Hồ Gươm", evidence="Hồ Gươm"),
                "dropoff": address_update("SET", query="Ga Hà Nội", evidence="Ga Hà Nội"),
            })
            self.assertIn("Giá tham khảo", first.text)
            _, failed = self.send(f"Hỏi giá từ {gate} đến Tràng Tiền.", intent="FARE", route_updates={
                "pickup": address_update("SET", query=gate, evidence=gate),
                "dropoff": address_update("SET", query="Tràng Tiền", evidence="Tràng Tiền"),
            })
            self.assertEqual(failed.clarification, "pickup")
            self.assertEqual(len(self.backend.fare_estimates), 1)
            _, reply = self.send("Đón ở Bến xe Mỹ Đình.", intent="FARE", route_updates={
                "pickup": address_update("SET", query="Bến xe Mỹ Đình", evidence="Bến xe Mỹ Đình"),
                "dropoff": address_update(),
            })
        self.assertIn("Bến xe Mỹ Đình đến Tràng Tiền", reply.text)
        self.assertEqual(self.backend.fare_searches, ["Hồ Gươm", "Ga Hà Nội", "Tràng Tiền", "Bến xe Mỹ Đình"])
        self.assertFalse(self.backend.selected_draft or self.backend.quote_active or self.backend.bookings)

    def test_missing_fare_gate_offers_verified_general_address_without_changing_booking(self):
        self.backend.voice_mode = "LIVE"
        requested = "cổng số 37 Bến xe Mỹ Đình"
        other = "Hồ Gươm"
        general = {"display_address": "Bến xe Mỹ Đình, Hà Nội", "place_ref": "verified"}
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: ([], general))
        text = f"Giá từ {other} đến {requested}."
        turn, offer = self.send(text, intent="FARE", route_updates={
            "pickup": address_update("SET", query=other, evidence=other),
            "dropoff": address_update("SET", query=requested, evidence=requested)})
        self.assertIn(requested, offer.text)
        self.assertIn(general["display_address"], offer.text)
        self.assertEqual(offer.presentation.binding["purpose"], "ADDRESS_RECOVERY")
        self.assertFalse(self.backend.fare_estimates)
        self.play(turn, offer)
        _, fare = self.send("Chọn điểm này.", action="CONFIRM")
        self.assertIn(other, fare.text)
        self.assertEqual(self.backend.fare_estimates[0][1], general)
        self.assertFalse(self.backend.selected_draft or self.backend.route_confirmed or self.backend.bookings)

    def test_landmark_preserves_locality_and_moves_past_the_same_question(self):
        self.backend.voice_mode = "LIVE"
        lookup = MagicMock(return_value=([], None))
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lookup)
        for query, text in (("Gigamall, Thủ Đức", "Đón ở Gigamall, Thủ Đức"),
                            ("Phạm Văn Đồng", "Tên đường là Phạm Văn Đồng")):
            _, reply = self.send(text, intent="BOOK", action="CONTINUE", route_updates={
                "pickup": address_update("SET", query=query, evidence=text), "dropoff": address_update(),
            })
        self.assertEqual(lookup.call_args.args[2], "Gigamall Phạm Văn Đồng, Thủ Đức")
        self.assertIn("Phạm Văn Đồng", reply.text)
        self.assertNotIn("xin tên đường", reply.text)
        self.assertFalse(self.backend.selected_draft)
        count = lookup.call_count
        with patch.object(self.graph, "_interpret", wraps=self.interpret) as interpret:
            self.send("Tên đường là Phạm Văn Đồng", intent="CONTINUE", route_updates={
                "pickup": address_update("SET", query="Phạm Văn Đồng", evidence="Tên đường là Phạm Văn Đồng"),
                "dropoff": address_update(),
            })
        self.assertEqual(lookup.call_count, count)
        ctx = interpret.call_args.args[1]
        self.assertEqual(ctx["address_detail"]["last_detail"], "Phạm Văn Đồng")
        self.assertIn("đã tra theo Phạm Văn Đồng", ctx["question"])

    def test_gate_recovery_never_offers_an_unrelated_landmark_after_refusal(self):
        for mode in ("BOOK", "FARE"):
            with self.subTest(mode=mode):
                self.setUp()
                self.backend.voice_mode = "LIVE"
                gate = "cổng số 37 Bến xe Mỹ Đình"
                verified = {"display_address": "Bến xe Mỹ Đình, Hà Nội", "place_ref": "station"}
                unrelated = {"display_address": "Quầy báo, Thành phố khác", "place_ref": "unrelated"}
                def lookup(_text, _slot, query):
                    return ([], verified) if query == gate else ([unrelated], None)

                self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                               address_lookup=lookup)
                turn, offer = self.send("Điểm đến là " + gate, intent=mode, route_updates={
                    "pickup": address_update(), "dropoff": address_update("SET", query=gate, evidence=gate)})
                self.play(turn, offer)
                _, declined = self.send("Không chọn điểm này.")
                self.assertIn("mốc", declined.text)
                _, reply = self.send("Gần quầy báo", intent=mode, route_updates={
                    "pickup": address_update(), "dropoff": address_update("SET", query="quầy báo", evidence="quầy báo")})
                self.assertIsNone(reply.presentation)
                self.assertNotIn(unrelated["display_address"], reply.text)
                _, help_reply = self.send("Không biết")
                self.assertIn("tổng đài viên", help_reply.text)
                self.assertNotIn("Dùng vị trí hiện tại", help_reply.text)
                self.assertFalse(self.backend.fare_estimates or self.backend.selected_draft or self.backend.bookings)

    def test_same_name_same_coordinates_represent_one_place_for_booking_and_fare(self):
        for mode in ("BOOK", "FARE"):
            with self.subTest(mode=mode):
                self.setUp()
                _, answer, _ = self.venue_turn(mode, gap=0)
                self.assertIn("Chợ Bến Thành", answer.text)
                self.assertIn("Ga Sài Gòn", answer.text)
                self.assertNotIn("phía", answer.text)
                if mode == "BOOK":
                    self.assertEqual(answer.presentation.binding["purpose"], "ROUTE")
                else:
                    self.assertEqual(len(self.backend.fare_estimates), 1)
                self.assertFalse(self.backend.route_confirmed or self.backend.bookings)

    def test_missing_gate_and_missing_landmark_can_end_in_requested_handoff(self):
        self.backend.voice_mode = "LIVE"
        self.graph = VoiceBookingGraph(self.interpret, self.backend, bind_tools=lambda _: self.backend.tool,
                                       address_lookup=lambda *_: ([], None))
        gate = "cổng số 37 Bến xe Mỹ Đình"
        for query in (gate, "tháp đồng hồ"):
            text = "Đón tôi ở " + gate if query == gate else "Tôi ở gần tháp đồng hồ"
            _, retry = self.send(text, intent="BOOK", route_updates={
                "pickup": address_update("SET", query=query, evidence=text), "dropoff": address_update()})
            self.assertIn("tên đường" if query == gate else "tháp đồng hồ", retry.text)
        _, help_reply = self.send("Không biết")
        self.assertIn(gate, help_reply.text)
        self.assertIn("gặp tổng đài viên", help_reply.text)
        self.assertNotIn("tên đường", help_reply.text)
        self.assertFalse(self.backend.selected_draft or self.backend.bookings)
        self.assertEqual({name for name, _ in self.backend.commands}, {"read_call"})
        with self.unreliable_understanding("unavailable"):
            _, handoff = self.send("Gặp tổng đài viên")
        self.assertTrue(handoff.handoff)
        self.assertEqual(self.backend.commands[-1][0], "request_operator")

    def test_mixed_duplicate_and_distinct_names_offer_only_the_distinct_choice(self):
        label = "Cổng Nhà Hát Lớn, phố Tràng Tiền"
        unique = {"candidate_id": str(uuid4()), "label": label, "address": place_record(label)["address"]}
        self.backend.candidates = {
            "pickup": {"candidates": [
                *({"candidate_id": str(uuid4()), "label": "Nhà Hát Lớn", "address": {"pin": pin}}
                  for pin in (1, 2)),
                unique,
            ]},
            "dropoff": {"candidates": [{"candidate_id": str(uuid4()), "label": "Hồ Gươm"}]},
        }
        turn, reply = self.send("Tôi muốn đặt xe", intent="BOOK")
        self.assertIn("Số 1, Cổng Nhà Hát Lớn", reply.text)
        self.assertIn("trùng tên", reply.text)
        self.assertNotIn("Số 2", reply.text)
        self.play(turn, reply)
        turn, ambiguous = self.send(
            "Nhà Hát Lớn", action="CONTINUE", route_updates={
                "pickup": address_update("SELECT", name="Nhà Hát Lớn", evidence="Nhà Hát Lớn"),
                "dropoff": address_update(),
            },
        )
        self.assertEqual(ambiguous.clarification, "pickup")
        self.play(turn, ambiguous)
        turn, route = self.send("Số một", action="CONTINUE", candidate_number=1)
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], unique["candidate_id"])
        self.assertEqual(self.search_queries(), [])
        self.play(turn, route)
        _, quoted = self.send("Đúng rồi", action="CONFIRM")
        self.assertTrue(self.backend.route_confirmed)
        self.assertTrue(self.backend.quote_active)
        self.assertIsNotNone(quoted)

    def test_acknowledged_unique_name_can_select_when_model_labels_it_as_new_address(self):
        turn, reply, choices = self.candidate_list_turn()
        def named_pickup():
            return self.send("Ga Long Biên", action="CONTINUE", route_updates={
                "pickup": address_update("SET", query="Ga Long Biên", evidence="Ga Long Biên"),
                "dropoff": address_update(),
            })

        turn, before_ack = named_pickup()
        self.assertEqual(before_ack.clarification, "pickup")
        self.play(turn, before_ack)
        _, route = named_pickup()
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertEqual(self.search_queries(), [])

    def test_acknowledged_unique_name_recovers_from_unclear_or_unavailable_nlu(self):
        for failure in ("unclear", "unavailable"):
            with self.subTest(failure=failure):
                self.setUp()

                def interpret(text, context):
                    if failure == "unavailable" and text == "Ga Long Biên":
                        raise GsmError(503, "VOICE_INTERPRETATION_UNAVAILABLE", "Unavailable.")
                    return self.interpret(text, context)

                self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _: self.backend.tool)
                turn, reply, choices = self.candidate_list_turn()
                self.play(turn, reply)
                _, route = self.send("Ga Long Biên", intent="OTHER", action="UNCLEAR", route_updates={
                    "pickup": address_update(), "dropoff": address_update(),
                })
                self.assertIsNotNone(route.presentation)
                self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
                self.assertEqual(self.search_queries(), [])

    def test_nlu_failure_repeats_focused_question_without_changing_route(self):
        def interpret(text, context):
            if text in {"Phố Tràng Tiền, phường Cửa Nam", "Đón tôi tại Ga Hà Nội"}:
                raise GsmError(503, "VOICE_INTERPRETATION_UNAVAILABLE", "Unavailable.")
            return self.interpret(text, context)

        self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _: self.backend.tool)
        self.backend.candidates = {
            "pickup": {"candidates": [
                {"candidate_id": str(uuid4()), "label": "Nhà Hát Lớn", "address": {"pin": pin}}
                for pin in (1, 2)
            ]},
            "dropoff": {"candidates": [destination := {"candidate_id": str(uuid4()), "label": "Hồ Gươm"}]},
        }
        self.send("Tôi muốn đặt xe", intent="BOOK")
        _, retry = self.send("Phố Tràng Tiền, phường Cửa Nam")
        self.assertEqual(retry.clarification, "pickup")
        self.assertIn("Nhà Hát Lớn", retry.text)
        self.assertEqual(self.search_queries(), [])
        _, recovered = self.send("Đón tôi tại Ga Hà Nội")
        self.assertEqual(recovered.presentation.binding["dropoff_candidate_id"], destination["candidate_id"])
        self.assertEqual(self.search_queries(), [("PICKUP", "Ga Hà Nội")])
        self.assertFalse(self.backend.route_confirmed)

    def test_duplicate_labels_without_verified_coordinates_request_a_landmark(self):
        self.backend.candidates = {
            "pickup": {"candidates": [
                {"candidate_id": str(uuid4()), "label": "Phố Hàng Trống", "address": {"pin": first}}
                for first in (1, 2)
            ]},
            "dropoff": {"candidates": [{"candidate_id": str(uuid4()), "label": "Hồ Gươm"}]},
        }
        retained = self.backend.candidates["dropoff"]
        _, retry = self.send("Tôi muốn đặt xe", intent="BOOK")
        self.assertEqual(retry.clarification, "pickup")
        self.assertIsNone(retry.presentation)
        self.assertIn("Phố Hàng Trống", retry.text)
        self.assertIn("mốc", retry.text)
        _, retry = self.send(
            "Số 2", route_updates={"pickup": address_update("SELECT", number=2, evidence="Số 2"),
                                   "dropoff": address_update()},
        )
        self.assertEqual(retry.clarification, "pickup")
        self.assertEqual(self.search_queries(), [])
        self.assertIs(self.backend.candidates["dropoff"], retained)

    def test_unresolved_active_offer_edit_blocks_same_screen_and_voice_offer(self):
        scope, offer = self.screen_booking()
        self.assertTrue(self.graph.screen_booking_playback_finished(scope, uuid4(), offer.presentation))
        edit = "Hình như cần đổi điểm đón"
        _, retry = self.send(
            edit, action="CONTINUE", **booking_meaning(context_edit=edit),
            route_updates={"pickup": address_update("UNCLEAR", evidence=edit), "dropoff": address_update()},
        )
        self.assertIn("điểm đón", retry.text)
        self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id))
        _, clarify = self.send("Đúng rồi", action="CONFIRM")
        self.assertIn("điểm đón", clarify.text)
        self.assertEqual(self.backend.bookings, [])
        self.assertEqual(len(self.backend.receipts), 1)

    def test_unresolved_confirmed_route_blocks_first_screen_offer_at_same_revision(self):
        self.backend.route_confirmed = self.backend.quote_active = True
        _, retry = self.send(
            "Điểm đón nào tôi chưa chắc", action="CONTINUE",
            route_updates={"pickup": address_update("UNCLEAR", evidence="Điểm đón nào tôi chưa chắc"),
                           "dropoff": address_update()},
        )
        self.assertEqual(retry.clarification, "pickup")
        self.backend.confirmation_active = True
        scope = VoiceScope(self.customer, self.call, self.backend.epoch)
        self.assertIsNone(self.graph.screen_booking_reply(scope, self.backend.revision, self.backend.confirmation_id))
        _, retry = self.send("Có", action="CONFIRM")
        self.assertEqual(retry.clarification, "pickup")
        self.assertEqual(self.backend.bookings, [])
        self.assertEqual(self.backend.receipts, [])

    def test_vehicle_list_names_a_shared_fare_kind_once_and_rounds_prices(self):
        options = [
            {"vehicle_category": "CAR", "service_name": "Ô tô 5 chỗ", "fare_vnd": 257_792, "eta_s": 300,
             "fare_basis": "PROJECT_DEMO"},
            {"vehicle_category": "MOTORBIKE", "service_name": "Xe máy", "fare_vnd": 120_500, "eta_s": 240,
             "fare_basis": "PROJECT_DEMO"},
        ]
        for option in options:
            option["option_id"] = str(uuid4())
        quote = {"quote_id": str(uuid4()), "options": options}
        call = MagicMock()
        reply = VoiceBookingGraph._vehicle_choices(call, quote)
        self.assertEqual(call.offered_quote_id, quote["quote_id"])
        self.assertEqual(call.offered_options, tuple(option["option_id"] for option in options))
        self.assertEqual(reply.text, (
            "Tổng cước khoảng: Ô tô 5 chỗ hai trăm năm mươi tám nghìn, đón sau 5 phút. "
            "Xe máy một trăm hai mươi mốt nghìn, đón sau 4 phút. Bác chọn xe máy hay ô tô ạ?"
        ))
        self.assertEqual(reply.clarification, "vehicle")

    def test_only_short_numbered_candidates_are_offered_and_selectable(self):
        candidates = [
            {"candidate_id": str(uuid4()), "label": "Ga Hà Nội " + "đường Lê Duẩn " * 12},
            {"candidate_id": str(uuid4()), "label": "Ga Long Biên " + "đường Trần Nhật Duật " * 12},
            {"candidate_id": str(uuid4()), "label": "Hồ Hoàn Kiếm, Yên Phụ, Hà Nội"},
            {"candidate_id": str(uuid4()), "label": "Điểm thứ tư chưa đọc"},
        ]
        self.backend.candidates = {
            "pickup": {"candidates": candidates},
            "dropoff": {"candidates": [{"candidate_id": str(uuid4()), "label": "Hồ Gươm"}]},
        }
        seen = []

        def interpret(text, context):
            seen.append(context)
            return self.interpret(text, context)

        self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _turn: self.backend.tool)
        turn, question = self.send("Tôi muốn đặt xe", intent="BOOK")
        self.assertEqual(question.presentation.binding["purpose"], "CANDIDATE_LIST")
        self.assertIn("Ga Hà Nội", question.text)
        self.assertIn("Ga Long Biên", question.text)
        self.assertIn("Số 3, Hồ Hoàn Kiếm.", question.text)
        self.assertNotIn("Yên Phụ", question.text)
        self.assertNotIn("Điểm thứ tư", question.text)
        self.assertIn("tìm lại", question.text)
        self.assertLess(len(question.text), 290)
        self.play(turn, question)
        turn, unspoken = self.send("chọn số bốn", action="CONTINUE", candidate_number=4)
        self.assertEqual(unspoken.clarification, "pickup")
        self.assertEqual(
            [(item["number"], item["label"]) for item in seen[-1]["candidate_choices"]],
            [(index, item["label"]) for index, item in enumerate(candidates[:3], 1)],
        )
        self.play(turn, unspoken)
        _, route = self.send("Số 3, Hồ Hoàn Kiếm, Yên Phụ", action="UNCLEAR")
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], candidates[2]["candidate_id"])
        self.assertFalse(self.backend.route_confirmed)
        self.assertNotIn("search_address", [name for name, _args in self.backend.commands])

    def test_named_pickup_choice_reuses_the_offered_candidate(self):
        choices = [
            {"candidate_id": str(uuid4()), "label": "Ga Hà Nội, Lê Duẩn"},
            {"candidate_id": str(uuid4()), "label": "Ga Long Biên, Trần Nhật Duật"},
        ]
        self.backend.candidates["pickup"] = {"candidates": choices}
        self.play(*self.send("Tôi muốn đi", intent="BOOK"))
        _, route = self.send(
            "Ga Long Biên, Trần Nhật Duật", action="CONTINUE",
            pickup="Ga Long Biên, Trần Nhật Duật",
        )
        self.assertEqual(route.clarification, "dropoff")
        _, route = self.send("Hồ Gươm", action="CONTINUE", dropoff="Hồ Gươm")
        self.assertEqual(route.presentation.binding["pickup_candidate_id"], choices[1]["candidate_id"])
        self.assertEqual(
            [args["slot"] for name, args in self.backend.commands if name == "search_address"], ["DROPOFF"],
        )

    def test_saying_number_one_acknowledges_pickup_when_dropoff_needs_retry(self):
        pickup = {"candidate_id": str(uuid4()), "label": "Hồ Hoàn Kiếm, Hàng Trống"}
        self.backend.candidates = {
            "pickup": {"candidates": [pickup, {"candidate_id": str(uuid4()), "label": "Hồ Hoàn Kiếm, Yên Phụ"}]},
            "dropoff": {"candidates": []},
        }
        self.play(*self.send("Tôi muốn đặt xe", intent="BOOK"))

        _, reply = self.send("Số 1", action="UNCLEAR")

        self.assertIn("Đã chọn điểm đón Hồ Hoàn Kiếm.", reply.text)
        self.assertIn("chưa tìm thấy điểm đến", reply.text)
        self.assertEqual(reply.clarification, "dropoff")
        self.assertFalse(self.backend.quote_active)

        _, recovered = self.send("Điểm đến là Ga Hà Nội", action="CONTINUE", dropoff="Ga Hà Nội")
        self.assertEqual(recovered.presentation.binding["pickup_candidate_id"], pickup["candidate_id"])

    def test_spoken_pickup_choice_is_committed_to_the_route_draft_at_once(self):
        """The map reads the route draft, so a spoken "số 1" must update it before the dropoff is known."""
        pickup = {"candidate_id": str(uuid4()), "label": "Bệnh viện Bạch Mai, Giải Phóng"}
        self.backend.candidates = {
            "pickup": {"candidates": [pickup, {"candidate_id": str(uuid4()), "label": "Bệnh viện Bạch Mai, Trần Phú"}]},
            "dropoff": {"candidates": [
                {"candidate_id": str(uuid4()), "label": "Công viên Thống Nhất, Lê Duẩn"},
                {"candidate_id": str(uuid4()), "label": "Công viên Thống Nhất, Trần Nhân Tông"},
            ]},
        }
        turn, first_list = self.send("Tôi muốn đặt xe", intent="BOOK")
        self.play(turn, first_list)
        before = self.backend.revision

        _, reply = self.send("Số một", action="CONTINUE", candidate_number=1)
        # How to answer a list is explained with the first list of the call only.
        self.assertIn("Nói số, tên, hoặc địa chỉ khác để tìm lại.", first_list.text)
        self.assertIn("Số 2, Công viên Thống Nhất, Trần Nhân Tông.", reply.text)
        self.assertNotIn("Nói số", reply.text)

        self.assertEqual(self.backend.selections, [{"pickup": pickup["candidate_id"]}])
        self.assertEqual(self.backend.selected_draft["pickup"], pickup["label"])
        self.assertEqual(self.backend.candidates["pickup"]["candidates"], [pickup])
        self.assertGreater(self.backend.revision, before)
        self.assertIn("Đã chọn điểm đón Bệnh viện Bạch Mai.", reply.text)
        self.assertEqual(reply.clarification, "dropoff")
        self.assertEqual(reply.presentation.revision, self.backend.revision)

    def test_explicit_dropoff_correction_recovers_after_structured_nlu_misses(self):
        for operation in ("KEEP", "UNCLEAR"):
            with self.subTest(operation=operation):
                self.setUp()
                first = {"candidate_id": str(uuid4()), "label": "Sân Bay Nội Bài, ghim phía đông"}
                second = {"candidate_id": str(uuid4()), "label": "Sân Bay Nội Bài, ghim phía tây"}
                self.backend.candidates = {
                    "pickup": {"candidates": [first, second]},
                    "dropoff": {"candidates": []},
                }
                self.play(*self.send("Tôi muốn đặt xe", intent="BOOK"))
                _, missed = self.send("Số 1", action="UNCLEAR")
                self.assertEqual(missed.clarification, "dropoff")

                _, route = self.send(
                    "Điểm đến là Chợ Đồng Xuân.", intent="CONTINUE", action="UNCLEAR",
                    route_updates={"pickup": address_update(), "dropoff": address_update(operation)},
                )

                self.assertEqual(self.search_queries(), [("DROPOFF", "Chợ Đồng Xuân")])
                self.assertEqual(route.presentation.binding["pickup_candidate_id"], first["candidate_id"])
                self.assertIn("đến Chợ Đồng Xuân", route.text)
                self.assertFalse(self.backend.route_confirmed)
                self.assertFalse(self.backend.quote_active)
                self.assertEqual(self.backend.bookings, [])

    def test_explicit_dropoff_retry_keeps_an_independent_rider_update(self):
        self.backend.candidates["dropoff"] = {"candidates": []}
        original_tool = self.backend.tool

        def tool(name, args):
            if name != "set_booking_for":
                return original_tool(name, args)
            self.backend.booking_for = args["booking_for"]
            self.backend.revision += 1
            return {"data": {"context_revision": self.backend.revision}}

        self.backend.tool = tool
        self.send("Tôi muốn đặt xe", intent="BOOK")

        self.send(
            "Điểm đến là VinUni, đặt hộ chị Lan", intent="CONTINUE", action="CONTINUE",
            booking_for="OTHER",
            route_updates={"pickup": address_update(), "dropoff": address_update()},
        )

        self.assertEqual(self.backend.booking_for, "OTHER")
        self.assertEqual(self.search_queries(), [])
        self.assertFalse(self.backend.quote_active)

    def test_normalized_name_echo_selects_the_unique_spoken_pickup_without_search(self):
        pickup = {"candidate_id": str(uuid4()), "label": "Nhà Hát Lớn, 1 Tràng Tiền, Hà Nội"}
        other = {"candidate_id": str(uuid4()), "label": "Ga Hà Nội, Lê Duẩn"}
        self.backend.candidates["pickup"] = {"candidates": [other, pickup]}
        self.backend.candidates["dropoff"] = {"candidates": [
            {"candidate_id": str(uuid4()), "label": "Hồ Gươm"},
        ]}
        self.play(*self.send("Tôi muốn đi", intent="BOOK"))

        _, route = self.send("Nha Hat Lon.", action="CONTINUE", pickup="Nha Hat Lon.")

        self.assertEqual(route.presentation.binding["pickup_candidate_id"], pickup["candidate_id"])
        self.assertNotIn("search_address", [name for name, _args in self.backend.commands])
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active)

    def test_name_shared_by_an_unspoken_candidate_still_requires_disambiguation(self):
        self.backend.candidates["pickup"] = {"candidates": [
            {"candidate_id": str(uuid4()), "label": "Nhà Hát Lớn, 1 Tràng Tiền"},
            {"candidate_id": str(uuid4()), "label": "Ga Hà Nội, Lê Duẩn"},
            {"candidate_id": str(uuid4()), "label": "Ga Long Biên, Trần Nhật Duật"},
            {"candidate_id": str(uuid4()), "label": "Nhà Hát Lớn, Đường số 2"},
        ]}
        self.backend.candidates["dropoff"] = {"candidates": [
            {"candidate_id": str(uuid4()), "label": "Hồ Gươm"},
        ]}
        self.play(*self.send("Tôi muốn đi", intent="BOOK"))

        for echo in ("Nhà Hát Lớn", None):
            with self.subTest(echo=echo):
                turn, reply = self.send("Nhà Hát Lớn", action="CONTINUE", pickup=echo, candidate_number=1)
                self.assertEqual(reply.clarification, "pickup")
                self.assertEqual(reply.presentation.binding["purpose"], "CANDIDATE_LIST")
                self.play(turn, reply)

        self.assertNotIn("search_address", [name for name, _args in self.backend.commands])
        self.assertFalse(self.backend.route_confirmed)
        _, reply = self.send("Chọn số một", action="CONTINUE", candidate_number=1)
        spoken = self.backend.candidates["pickup"]["candidates"][0]
        self.assertEqual(reply.presentation.binding["pickup_candidate_id"], spoken["candidate_id"])
        self.assertFalse(self.backend.route_confirmed)

    def test_empty_pickup_results_request_a_more_specific_address(self):
        self.backend.candidates["pickup"] = {"candidates": []}

        _, reply = self.send("Tôi muốn đi", intent="BOOK")

        self.assertEqual(reply.clarification, "pickup")
        self.assertIn("chưa tìm thấy điểm đón", reply.text.casefold())
        self.assertIn("địa chỉ cụ thể", reply.text)
        self.assertNotIn("Số 1", reply.text)
        self.assertIsNone(reply.presentation)

    def test_successive_empty_pickup_searches_offer_manual_then_accept_a_correction(self):
        self.backend.unmatched_queries = {"Điểm sai một", "Điểm sai hai", "Điểm sai ba"}
        destination = {"candidate_id": str(uuid4()), "label": "Hồ Gươm"}
        self.backend.candidates["dropoff"] = {"candidates": [destination]}
        for number, phrase in enumerate(("Điểm sai một", "Điểm sai hai", "Điểm sai ba"), 1):
            _, reply = self.send(f"Điểm đón là {phrase}", action="CONTINUE", pickup=phrase)
            self.assertEqual(reply.clarification, "pickup")
            self.assertEqual(self.backend.revision, number)
        self.assertIn("nhập tay", reply.text)
        self.assertEqual(self.backend.manual_grants, [self.call])

        _, recovered = self.send("Điểm đón là Ga Hà Nội", intent="OTHER", action="UNCLEAR")
        self.assertEqual(recovered.presentation.binding["dropoff_candidate_id"], destination["candidate_id"])
        self.assertIn("Đón tại Ga Hà Nội", recovered.text)
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active)

    def test_explicit_retry_recovers_when_groq_is_temporarily_unavailable(self):
        destination = {"candidate_id": str(uuid4()), "label": "Hồ Gươm"}
        self.backend.candidates = {"pickup": {"candidates": []}, "dropoff": {"candidates": [destination]}}

        def unavailable(_text, _context):
            raise GsmError(503, "VOICE_INTERPRETATION_UNAVAILABLE", "Unavailable")

        self.graph = VoiceBookingGraph(unavailable, self.backend, bind_tools=lambda _turn: self.backend.tool)
        _, tentative = self.send("Điểm đón là hình như Ga Hà Nội")
        self.assertIsNone(tentative.presentation)
        self.assertNotIn("search_address", [name for name, _args in self.backend.commands])
        _, recovered = self.send("Điểm đón là Ga Hà Nội")
        self.assertEqual(recovered.presentation.binding["dropoff_candidate_id"], destination["candidate_id"])
        self.assertIn("Đón tại Ga Hà Nội", recovered.text)
        self.assertFalse(self.backend.quote_active)

    def test_new_pickup_address_replaces_the_previous_choices(self):
        self.backend.candidates["pickup"] = {"candidates": [
            {"candidate_id": str(uuid4()), "label": "Ga Hà Nội"},
            {"candidate_id": str(uuid4()), "label": "Ga Long Biên"},
        ]}
        self.send("Tôi muốn đi", intent="BOOK")
        _, reply = self.send(
            "Số hai, nhưng đổi điểm đón sang Ga Cát Linh", action="CONTINUE",
            candidate_number=2, pickup="Ga Cát Linh",
        )
        self.assertEqual(reply.clarification, "dropoff")
        _, route = self.send("Hồ Gươm", action="CONTINUE", dropoff="Hồ Gươm")
        self.assertIn("Đón tại Ga Cát Linh", route.text)
        self.assertEqual(route.presentation.binding["purpose"], "ROUTE")

    def test_interpretation_error_asks_to_repeat_without_blame_on_maps(self):
        def interpret(_text, _context):
            raise GsmError(503, "VOICE_INTERPRETATION_UNAVAILABLE", "Voice interpretation is unavailable.")

        self.graph = VoiceBookingGraph(interpret, self.backend, bind_tools=lambda _turn: self.backend.tool)
        _, reply = self.send("Tôi muốn đi")
        self.assertIn("nói lại", reply.text)
        self.assertNotIn("địa chỉ", reply.text)
        self.assertIsNone(reply.presentation)
        self.assertEqual([name for name, _args in self.backend.commands], ["read_call"])

    def test_two_unclear_replies_at_same_slot_offer_backend_manual_input(self):
        self.send("tôi muốn đặt xe", intent="BOOK")
        self.send("ở đằng kia", action="UNCLEAR")
        self.assertEqual(self.backend.manual_grants, [])
        _, reply = self.send("chỗ ấy", action="UNCLEAR")
        self.assertIn("nhập tay", reply.text)
        self.assertEqual(self.backend.manual_grants, [self.call])
        self.send("một chỗ", action="UNCLEAR")
        self.assertEqual(self.backend.manual_grants, [self.call])

    def test_map_candidate_that_expires_before_affirmative_requires_new_search(self):
        turn, reply = self.route()
        self.play(turn, reply)
        self.backend.candidates["pickup"]["expires_at"] = "2000-01-01T00:00:00+00:00"
        _, retry = self.send("đúng rồi", action="CONFIRM")
        self.assertIn("điểm đón", retry.text)
        self.assertIsNone(retry.presentation)
        self.assertFalse(self.backend.route_confirmed)

    def test_new_confirmation_without_revision_change_invalidates_old_playback(self):
        turn, reply = self.route()
        self.play(turn, reply)
        self.send("đúng rồi", action="CONFIRM")
        turn, reply = self.send("xe máy", vehicle="MOTORBIKE")
        self.play(turn, reply)
        self.backend.confirmation_id = str(uuid4())
        _, updated = self.send("vâng", action="CONFIRM")
        self.assertEqual(updated.presentation.binding["confirmation_request_id"], self.backend.confirmation_id)
        self.assertEqual(self.backend.bookings, [])

    def search_queries(self):
        return [(args["slot"], args["query"]) for name, args in self.backend.commands if name == "search_address"]

    def assert_route_roles_unclear(self, reply):
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.revision, 0)
        self.assertIn("điểm đón", reply.text.lower())
        self.assertRegex(reply.text.lower(), r"điểm (đến|trả)")
        self.assertIsNone(reply.presentation)

    def test_book_three_grouped_places_do_not_search_until_customer_supplies_clear_roles(self):
        _, unclear = self.send(
            "Tôi muốn đi tới Nhà Hát Lớn Hà Nội đến Ga Hà Nội rồi tới Hồ Gươm",
            intent="BOOK", pickup="Nhà Hát Lớn Hà Nội đến Ga Hà Nội rồi tới Hồ Gươm",
        )
        self.assert_route_roles_unclear(unclear)
        _, bare_yes = self.send("đúng rồi", action="CONFIRM")
        self.assertIsNone(bare_yes.presentation)
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.revision, 0)

        _, resolved = self.send(
            "Đón ở Nhà Hát Lớn Hà Nội trả ở Ga Hà Nội",
            pickup="Nhà Hát Lớn Hà Nội trả ở Ga Hà Nội",
        )
        self.assertEqual(self.search_queries(), [("PICKUP", "Nhà Hát Lớn Hà Nội"), ("DROPOFF", "Ga Hà Nội")])
        self.assertEqual(resolved.presentation.binding["purpose"], "ROUTE")
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active)
        self.assertEqual(self.backend.bookings, [])

    def test_fare_with_waypoint_waits_even_if_nlu_splits_two_names(self):
        _, unclear = self.send(
            "Hỏi giá xe máy đi tới Nhà Hát Lớn Hà Nội ghé qua Bưu điện Hà Nội rồi đến Ga Hà Nội",
            intent="FARE", vehicle="MOTORBIKE", pickup="Nhà Hát Lớn Hà Nội", dropoff="Ga Hà Nội",
        )
        self.assert_route_roles_unclear(unclear)

        _, fare = self.send(
            "Từ Nhà Hát Lớn Hà Nội đến Ga Hà Nội",
            pickup="Nhà Hát Lớn Hà Nội", dropoff="Ga Hà Nội",
        )
        self.assertEqual(self.backend.fare_searches, ["Nhà Hát Lớn Hà Nội", "Ga Hà Nội"])
        self.assertIsNone(fare.presentation)
        self.assertFalse(self.backend.quote_active)
        self.assertIn("hai mươi chín nghìn đồng", fare.text)
        self.assertFalse(self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def lookup_proposal(self):
        turn, reply = self.send(
            "Hình như từ Nhà Hát Lớn Hà Nội đến Ga Hà Nội", intent="BOOK",
            pickup="Nhà Hát Lớn Hà Nội", dropoff="Ga Hà Nội",
        )
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE_SLOTS")
        return turn, reply

    def grouped_direction_proposal(self):
        turn, reply = self.send(
            "Tôi muốn đặt xe đi tới Nhà Hát Lớn Hà Nội đến Ga Hà Nội.",
            intent="BOOK", action="CONTINUE", pickup=None, dropoff="Nhà Hát Lớn Hà Nội đến Ga Hà Nội",
        )
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.revision, 0)
        self.assertIn("đón ở Nhà Hát Lớn Hà Nội", reply.text)
        self.assertIn("đến Ga Hà Nội", reply.text)
        self.assertEqual(reply.presentation.binding["purpose"], "ROUTE_SLOTS")
        return turn, reply

    def assert_lookup_did_not_commit(self):
        self.assertFalse(self.backend.route_confirmed)
        self.assertFalse(self.backend.quote_active)
        self.assertFalse(self.backend.confirmation_active)
        self.assertEqual(self.backend.bookings, [])

    def test_affirming_proposal_without_playback_does_not_search(self):
        first_turn, first_proposal = self.grouped_direction_proposal()
        self.send("vâng", action="CONFIRM")
        self.assertFalse(self.graph.playback_finished(first_turn, uuid4(), first_proposal.presentation))
        self.send("đúng rồi", action="CONFIRM")
        self.assertEqual(self.search_queries(), [])
        self.assertEqual(self.backend.receipts, [])
        self.assert_lookup_did_not_commit()

    def test_grouped_direction_ack_and_affirmative_search_two_distinct_slots_only(self):
        turn, proposal = self.grouped_direction_proposal()
        self.play(turn, proposal)
        self.assertEqual(self.search_queries(), [])

        _, resolved = self.send("đúng rồi", action="CONFIRM")
        self.assertEqual(self.search_queries(), [("PICKUP", "Nhà Hát Lớn Hà Nội"), ("DROPOFF", "Ga Hà Nội")])
        self.assertEqual(resolved.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(self.backend.receipts, [])
        self.assert_lookup_did_not_commit()

    def test_playback_and_affirmative_allow_lookup_then_require_fresh_route_consent(self):
        turn, proposal = self.lookup_proposal()
        self.play(turn, proposal)
        self.assertEqual(self.backend.receipts, [])

        affirm, resolved = self.send("đúng rồi", action="CONFIRM")
        self.assertEqual(self.search_queries(), [("PICKUP", "Nhà Hát Lớn Hà Nội"), ("DROPOFF", "Ga Hà Nội")])
        self.assertEqual(resolved.presentation.binding["purpose"], "ROUTE")
        self.assertEqual(self.backend.receipts, [])
        self.assert_lookup_did_not_commit()
        self.assertIsNone(self.graph.run(affirm))
        self.assertEqual(len(self.search_queries()), 2)

        next_turn, repeated_question = self.send("vâng", action="CONFIRM")
        self.assertEqual(repeated_question.presentation.binding["purpose"], "ROUTE")
        self.assert_lookup_did_not_commit()
        self.play(next_turn, repeated_question)
        self.send("đồng ý", action="CONFIRM")
        self.assertTrue(self.backend.route_confirmed)
        self.assertTrue(self.backend.quote_active)
        self.assertEqual(self.backend.bookings, [])

    def test_expired_played_proposal_does_not_allow_lookup(self):
        started = datetime(2030, 1, 1, tzinfo=UTC)
        with patch("src.agents.voice_booking_graph.now", return_value=started) as clock:
            turn, proposal = self.grouped_direction_proposal()
            self.play(turn, proposal)
            clock.return_value = started + timedelta(minutes=2)
            self.send("vâng", action="CONFIRM")
        self.assertEqual(self.search_queries(), [])
        self.assert_lookup_did_not_commit()

    def test_revision_change_invalidates_played_proposal(self):
        turn, proposal = self.grouped_direction_proposal()
        self.play(turn, proposal)
        self.backend.revision += 1
        self.send("vâng", action="CONFIRM")
        self.assertEqual(self.search_queries(), [])
        self.assert_lookup_did_not_commit()

    def test_unrelated_fields_cannot_revive_stale_route_proposal(self):
        started = datetime(2030, 1, 1, tzinfo=UTC)
        for reason in ("expired", "scope_changed", "playback_discarded"):
            with self.subTest(reason=reason):
                self.backend = Replay()
                self.graph = self.make_graph()
                with (patch("src.agents.voice_booking_graph.now", return_value=started) as clock,
                      patch("src.agents.voice_booking_graph.instant") as trace):
                    turn, proposal = self.lookup_proposal()
                    self.play(turn, proposal)
                    if reason == "expired":
                        clock.return_value += timedelta(minutes=2)
                    elif reason == "scope_changed":
                        self.backend.revision += 1
                    else:
                        self.graph.discard_playback(self.call)
                    wording = "Đúng rồi."
                    _, reply = self.send(wording, action="CONFIRM", booking_for="OTHER", **booking_meaning(
                        "AFFIRM", "ROUTE_SLOTS", wording, operation="UNCLEAR", vehicle_evidence=wording,
                    ))

                self.assertIsNone(reply.presentation)
                self.assertEqual(self.search_queries(), [])
                trace.assert_any_call(f"graph.slot_proposal.invalidated.{reason}")
                self.assert_lookup_did_not_commit()

    def test_negative_mislabeled_as_affirmative_discards_the_played_proposal(self):
        turn, proposal = self.grouped_direction_proposal()
        self.play(turn, proposal)
        _, declined = self.send("Không", action="CONFIRM")
        self.assertIsNone(declined.presentation)
        _, later = self.send("vâng", action="CONFIRM")
        self.assertIsNone(later.presentation)
        self.assertEqual(self.search_queries(), [])
        self.assert_lookup_did_not_commit()

    def test_semantic_refusal_discards_the_played_slot_proposal(self):
        turn, proposal = self.grouped_direction_proposal()
        self.play(turn, proposal)
        _, correction = self.send("Bác nghe trái ý tôi mất rồi", intent="CONTINUE", action="REJECT")
        self.assertIsNone(correction.presentation)
        self.send("Vâng", action="CONFIRM")
        self.assertEqual(self.search_queries(), [])

    def assert_mislabeled_affirmative_does_not_search(self, transcript):
        turn, proposal = self.lookup_proposal()
        self.play(turn, proposal)
        self.send(transcript, action="CONFIRM")
        self.assertEqual(self.search_queries(), [])
        self.assert_lookup_did_not_commit()

    def test_conditional_affirmative_does_not_authorize_lookup(self):
        self.assert_mislabeled_affirmative_does_not_search("Đúng rồi nếu chờ được")

    def test_filler_mislabeled_as_affirmative_does_not_authorize_lookup(self):
        self.assert_mislabeled_affirmative_does_not_search("à")

    def test_unlabelled_correction_does_not_replace_either_candidate_or_confirm_the_old_route(self):
        turn, original = self.route()
        self.play(turn, original)
        before = {slot: item["candidates"][0]["candidate_id"] for slot, item in self.backend.candidates.items()}
        revision = self.backend.revision
        searches = self.search_queries()

        _, clarified = self.send("ừ nhưng đổi qua Tràng Tiền", action="CONFIRM", pickup="Tràng Tiền")
        self.assertIn("điểm đón", clarified.text.lower())
        self.assertRegex(clarified.text.lower(), r"điểm (đến|trả)")
        self.assertIsNone(clarified.presentation)
        self.send("vâng", action="CONFIRM")

        self.assertEqual(self.search_queries(), searches)
        self.assertEqual(self.backend.revision, revision)
        self.assertEqual(
            {slot: item["candidates"][0]["candidate_id"] for slot, item in self.backend.candidates.items()}, before,
        )
        self.assert_lookup_did_not_commit()

    def test_corrected_pickup_replaces_pending_proposal_without_searching_unconfirmed_dropoff(self):
        turn, proposal = self.grouped_direction_proposal()
        self.play(turn, proposal)
        _, reply = self.send("Vâng, nhưng đổi điểm đón sang Hồ Gươm", action="CONFIRM", pickup="Hồ Gươm")
        self.assertEqual(self.search_queries(), [("PICKUP", "Hồ Gươm")])
        self.assertEqual(reply.clarification, "dropoff")
        self.assertIsNone(reply.presentation)
        self.assertFalse(self.graph.playback_finished(turn, uuid4(), proposal.presentation))

        self.send("vâng", action="CONFIRM")
        self.assertEqual(self.search_queries(), [("PICKUP", "Hồ Gươm")])
        self.assert_lookup_did_not_commit()
