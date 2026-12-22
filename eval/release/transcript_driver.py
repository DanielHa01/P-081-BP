"""In-process transcript driver, using the same concrete graph as the voice host."""
from copy import deepcopy
from uuid import uuid4

from eval.release.qa_journey import traverse
from src.agents.voice_booking_graph import VoiceBookingGraph
from src.gsm.address_labels import distinguish_candidate_labels
from src.gsm.auth import GsmError
from src.gsm.voice_text import booking_summary_for_speech, spoken_route_labels
from src.services.voice_booking.gsm_turns import FinalTurn
from tests.test_api.test_voice_booking_graph import Replay, address_update, booking_meaning

from .transcript_speech import has_price, site_words, spoken_question


class FixedBackend(Replay):
    """Use the existing consent-aware playback fixture and a finite local gazetteer."""
    def __init__(self, case):
        super().__init__()
        self.voice_mode = "LIVE"  # Select the product verified-address path.
        self.places = case["places"]
        self.history_routes = {self.booking_history[0]["booking_id"]: {
            "pickup": self.places[0], "dropoff": self.places[1],
        }}
        self.city = case["city"]
        self.alternatives = case.get("alternative", {})
        self.geometry = case.get("duplicate_geometry")
        self.pins = case["pins"]
        self.failures_left = case["map_faults"]
        self.ops = []
        self.prepared_fare = None
        self.extra_options = [dict(option_id=str(uuid4()), service_name="Ô tô", vehicle_category="CAR",
                                   fare_vnd=48000, eta_s=360, fare_basis="PROJECT_DEMO")]

    def lookup(self, text, slot, query):
        self.ops.append("map_" + slot)
        if self.failures_left:
            self.failures_left -= 1
            raise GsmError(503, "PROVIDER_UNAVAILABLE", "Synthetic map outage")
        key = self.place_key(query)
        if key in self.alternatives:
            return [], {"display_address": self.alternatives[key]}
        if key is None:
            return [], None
        if self.geometry and key == self.places[0]:
            # Synthetic geometry exercises the product label formatter. Only
            # the relative displacement has meaning in this local fixture.
            return [{"display_address": key, "location": {"lat": lat, "lng": 106.0}}
                    for lat in (10.0, 10.01 if self.geometry == "distinct" else 10.0)], None
        labels = self.pins if self.pins and key == self.places[0] else [key]
        return [{"display_address": name} for name in labels], None

    def place_key(self, query):
        names = [*self.places, *self.alternatives, *self.alternatives.values()]
        city_aliases = {"TP.HCM": ("TP HCM", "HCM", "TPHCM", "Hồ Chí Minh", "Thành phố Hồ Chí Minh"),
                        "Hà Nội": ("HN", "TP Hà Nội")}
        cities = (self.city, *city_aliases.get(self.city, ()))
        key = site_words(query)
        matches = {name for name in names if key in {site_words(v) for v in
                   (name, *(f"{name}, {city}" for city in cities))}}
        return next(iter(matches)) if len(matches) == 1 else None

    def store_address_candidates(self, turn, revision, updates, **kwargs):
        self.ops.append("store")
        for slot in updates:
            self.selected_draft.pop(slot, None)
        revision = super().store_address_candidates(turn, revision, updates, **kwargs)
        for slot in updates:
            candidate_set = self.candidates[slot]
            candidate_set["candidates"] = distinguish_candidate_labels(candidate_set["candidates"])
        return revision

    def point(self, slot):
        if point := self.selected_draft.get(slot):
            return point["display_address"]
        values = (self.candidates[slot] or {}).get("candidates", [])
        return values[0]["label"] if len(values) == 1 else None

    def endpoint_identity(self, slot):
        candidates = (self.candidates[slot] or {}).get("candidates", [])
        return tuple(item["candidate_id"] for item in candidates), deepcopy(self.selected_draft.get(slot))

    def tool(self, name, args):
        if name != "read_call":
            self.ops.append(name)
        result = super().tool(name, args)
        if name == "prepare_summary":
            self.prepared_fare = (args["quote_id"], args["selected_option_id"], args["expected_context_revision"],
                                  result["data"]["confirmation_request_id"], result["data"]["summary_hash"])
        if name == "rebook_ride":
            for slot, place in self.history_routes[args["booking_id"]].items():
                self.candidates[slot]["candidates"][0].update(label=place, address={"display_address": place})
        return result

    def confirmation(self, turn, confirmation_id):
        summary = super().confirmation(turn, confirmation_id)
        option = next(o for o in self.quote(turn, self.quote_id)["options"] if o["option_id"] == self.selected_option_id)
        quote = {slot: {"display_address": self.point(slot)} for slot in ("pickup", "dropoff")}
        summary["spoken_summary"] = booking_summary_for_speech({**quote, "booking_for": self.booking_for},
                                                              option, option["fare_vnd"])
        return summary

    def fare_candidates(self, turn, revision, query):
        self.ops.append("fare_search")
        key = self.place_key(query)
        if key is None:
            return []
        return super().fare_candidates(turn, revision, key)

    def fare_estimate(self, *args):
        self.ops.append("fare_estimate")
        return super().fare_estimate(*args)

    def confirm(self, turn, presentation, receipt):
        purpose = presentation.binding["purpose"]
        self.ops.append("confirm_" + purpose.lower())
        result = super().confirm(turn, presentation, receipt)
        if purpose == "BOOKING":
            self.confirmation_active = False
        else:
            for slot in ("pickup", "dropoff"):
                bound = presentation.binding[slot + "_candidate_id"]
                chosen = next(item for item in self.candidates[slot]["candidates"] if item["candidate_id"] == bound)
                self.selected_draft[slot] = chosen["address"]
        return result

    def decline_booking(self, *args):
        self.ops.append("decline_booking")
        return super().decline_booking(*args)


class _ObservedGraph(VoiceBookingGraph):
    """Keep the structured list passed to the renderer for this particular reply."""
    rendered_list = None

    def _vehicle_choices(self, call, quote, options=None):
        snapshot = deepcopy(quote)
        advertised_ids = tuple(item["option_id"] for item in (quote["options"] if options is None else options))
        reply = super()._vehicle_choices(call, quote, options)
        self.rendered_list = (reply, snapshot, advertised_ids)
        return reply

    def fare_evidence(self, turn, reply, backend, quote):
        call = self._call_for(turn)
        if (not reply or call.intent != "BOOK" or not backend.quote_active or not backend.route_confirmed
                or call.revision != backend.revision or call.epoch != turn.audio_epoch
                or quote.get("status") != "READY" or quote.get("quote_id") != backend.quote_id):
            return None
        selected = None
        confirmation_id = None
        if self.rendered_list and self.rendered_list[0] is reply and self.rendered_list[1] == quote:
            kind = "prices"
            ids = self.rendered_list[2]
            if call.offered_quote_id != backend.quote_id or ids != call.offered_options:
                return None
        elif reply.presentation and reply.presentation.binding.get("purpose") == "BOOKING":
            kind = "offer"
            confirmation_id = reply.presentation.binding.get("confirmation_request_id")
            selected = backend.selected_option_id
            if (not backend.confirmation_active or not confirmation_id or confirmation_id != backend.confirmation_id
                    or reply.presentation.revision != backend.revision
                    or backend.prepared_fare != (backend.quote_id, selected, backend.revision, confirmation_id,
                                                 reply.presentation.binding.get("summary_hash"))):
                return None
            ids = (selected,)
        else:
            return None
        route = None
        if kind == "offer" and backend.point("pickup") and backend.point("dropoff"):
            pickup, _ = spoken_route_labels(backend.point("pickup"), backend.point("dropoff"))
            route = f"{pickup} đến {backend.point('dropoff')}"
        return {"kind": kind, "quote_id": quote["quote_id"], "revision": backend.revision, "route": route,
                "confirmation_id": confirmation_id, "selected_option_id": selected, "advertised_ids": list(ids),
                "options": [{field: option.get(field) for field in ("option_id", "service_name", "vehicle_category", "fare_vnd")}
                            for option in quote["options"]]}


class AnnotatedUnderstanding:
    """Provide typed semantics from the input annotations without reading the oracle."""
    raw = None

    def __call__(self, text, _context):
        raw = self.raw
        act, vehicle = raw.get("consent"), raw.get("vehicle")
        fields = {"intent": raw.get("intent", "CONTINUE"), "action": raw.get("action", "CONTINUE"), "evidence": text}
        if "booking_code" in raw:
            fields["booking_code"] = raw["booking_code"]
        fields.update(booking_meaning(act=act or "NONE", target="BOOKING_OFFER" if act else None,
                                      evidence=text if act else None, operation="SET" if vehicle else "KEEP",
                                      category=vehicle, vehicle_evidence=text if vehicle else None,
                                      context_edit=raw.get("offer_context_edit")))
        if "offer_context_edit" not in raw:
            fields.pop("offer_context_edit")
        updates = {}
        for slot in ("pickup", "dropoff"):
            if query := raw.get(slot):
                updates[slot] = address_update("SET", query=query, evidence=text)
            elif raw.get("unclear_slot") == slot:
                updates[slot] = address_update("UNCLEAR", evidence=text)
            elif slot == "pickup" and ("select_number" in raw or "select_name" in raw):
                updates[slot] = address_update("SELECT", number=raw.get("select_number"),
                                              name=raw.get("select_name"), evidence=text)
            else:
                updates[slot] = address_update()
        fields["route_updates"] = updates
        return fields

    def verify_booking_consent(self, _text, _context):
        return "AUTHORIZE" if self.raw.get("consent") == "AFFIRM" else "UNCERTAIN"


# Deterministic observations of the *spoken* speech act, complemented by
# presentation binding and verbatim fragments. Unrecognised wording is visible.
def meaning(reply):
    if not reply:
        return "missing", None
    text = reply.text.casefold()
    if reply.handoff:
        return "handoff", None
    if reply.presentation:
        purpose = reply.presentation.binding.get("purpose")
        if purpose == "ADDRESS_RECOVERY":
            return "alternative", "alternative_consent"
        if purpose == "ROUTE":
            return "route", "route_consent"
        if purpose == "BOOKING":
            return ("offer" if has_price(text) else "clarify_consent"), "booking_consent"
        if purpose == "GENERAL_PLACE":
            return "general_place", "alternative_consent"
        if reply.presentation.candidate_list:
            kind = "ask_number" if spoken_question("ask_number", text) else "choices"
            return kind, reply.presentation.candidate_list.slot + "_choice"
    if spoken_question("landmark", text) and any(w in text for w in ("số nhà", "tên đường", "mốc", "cổng")):
        return "landmark", reply.clarification or ("dropoff" if "điểm đến" in text else "pickup")
    if reply.clarification in {"pickup", "dropoff"} and "số 1" in text and "chọn" in text:
        return "choices", reply.clarification + "_choice"
    if reply.clarification == "vehicle":
        return ("prices" if has_price(text) else "ask_vehicle"), "vehicle"
    if reply.clarification in {"pickup", "dropoff"} and "cho em xin" in text:
        return "need_" + reply.clarification, reply.clarification
    for fragment, kind in (("giá tham khảo từ", "fare"), ("đã dừng", "decline"),
                           ("đã ghi nhận chuyến", "booked"), ("không tìm thấy chuyến", "empty_history"),
                           ("mã chuyến trong lịch sử", "history"), ("chưa tra được bản đồ", "outage")):
        if fragment in text:
            return kind, None
    return "unclassified", reply.clarification


async def execute_case(case, live=None, *, observed=None):
    backend = FixedBackend(case)
    understanding = live or AnnotatedUnderstanding()
    graph = _ObservedGraph(understanding, backend, bind_tools=lambda _: backend.tool,
                              verify_booking_consent=understanding.verify_booking_consent, address_lookup=backend.lookup)
    customer, call = uuid4(), uuid4()
    inputs = {t["id"]: {key: t[key] for key in ("text", "input", "play")} for t in case["turns"]}
    if observed is None:
        observed = []

    async def perform(key, action, row):
        if action != {"kind": "SAY"}:
            raise ValueError("Only customer transcript input is supported")
        if live is None:
            understanding.raw = row["input"]
        backend.ops.clear()
        turn = FinalTurn(customer, call, 0, uuid4(), row["text"])
        previous = {role: backend.endpoint_identity(role) for role in ("pickup", "dropoff")}
        graph.rendered_list = None
        reply = graph.run(turn)
        kind, slot = meaning(reply)
        if row["play"] and reply and reply.presentation:
            if not graph.playback_finished(turn, uuid4(), reply.presentation):
                raise ValueError("Fixture playback acknowledgement failed")
        quote = backend.quote(turn, backend.quote_id)
        selected = next((o["vehicle_category"] for o in quote["options"]
                         if o["option_id"] == backend.selected_option_id), None)
        binding = reply.presentation if reply else None
        actual = dict(reply=kind, next_slot=slot, pickup=backend.point("pickup"), dropoff=backend.point("dropoff"),
                      binding=binding.binding.get("purpose") if binding else None,
                      quote=backend.quote_active, confirmed=backend.route_confirmed, offer=backend.confirmation_active,
                      bookings=len(backend.bookings), operations=list(backend.ops),
                      vehicle=selected if backend.confirmation_active else None)
        for role, identity in previous.items():
            actual[f"{role}_identity_retained"] = backend.endpoint_identity(role) == identity
        fares = graph.fare_evidence(turn, reply, backend, quote) if live is None else None
        if fares is not None:
            actual.update(context_revision=backend.revision, quote_id=backend.quote_id,
                          confirmation_id=backend.confirmation_id if backend.confirmation_active else None,
                          selected_option_id=backend.selected_option_id if backend.confirmation_active else None)
            fares.update(case_id=case["case_id"], turn_id=key)
        return dict(turn_id=key, observed={**actual, "reply_kind": kind}, text=reply.text if reply else "",
                    fare_evidence=fares)

    await traverse(case, inputs, perform, observed)
    return observed
