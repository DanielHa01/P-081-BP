"""Route one authenticated final through the GSM booking tools."""

import re
from collections import OrderedDict
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, wait
from contextvars import copy_context
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from re import escape, findall, fullmatch, search, split, sub
from threading import Lock
from time import perf_counter
from typing import Literal, Protocol, TypedDict
from unicodedata import normalize
from uuid import UUID, uuid4

from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from src.agents.booking_consent import booking_offer_declined, route_consent_veto
from src.agents.route_slot_checker import check_route_slots, explicit_address_restatement, supports_route_query
from src.agents.voice_address_recovery import (
    _CHOOSE,
    _DECLINE,
    _EXPIRED,
    Proposal,
    _proposal_words,
    access_point,
    distinct_places,
    map_point,
    new_proposal,
    venue_detail_response,
    venue_help,
)
from src.agents.voice_turn_semantics import (
    BOOKING_VERIFICATION_UNAVAILABLE,
    INTERPRETATION_UNAVAILABLE,
    ROUTE_VERIFICATION_UNAVAILABLE,
    AddressUpdate,
    BookingConsent,
    BookingMeaning,
    RouteUpdates,
    VehicleUpdate,
    decode_booking_meaning,
    decode_route_updates,
    decode_vehicle_update,
)
from src.gsm.address_labels import (
    PIN_SEPARATOR,
    display_address_label,
    distinct_verified_places,
    distinguish_candidate_labels,
)
from src.gsm.address_labels import normalized_label as _normalized_name
from src.gsm.agent_tools import tools_for_turn
from src.gsm.auth import GsmError, now
from src.gsm.quotes import selected_route_candidate
from src.gsm.state import digest
from src.gsm.vietmap import same_named_venue
from src.gsm.voice import native_route_session, route_binding
from src.gsm.voice_text import (
    short_place_labels,
    short_route_labels,
    spoken_fare_approx,
    spoken_fare_kind,
    spoken_fare_vnd,
    spoken_pickup_label,
    spoken_route_labels,
    spoken_vehicle,
    vehicle_service_label,
)
from src.observability import semantic
from src.observability.runtime import (
    candidate_list_event,
    candidate_selection_input,
    graph_decision,
    observe_node,
    recording_address_diagnostics,
)
from src.services.voice_booking import audit as voice_audit
from src.services.voice_booking import spoken_address
from src.services.voice_booking.gsm_turns import (
    CandidateList,
    FinalTurn,
    Presentation,
    SpokenChoice,
    VoiceReply,
    VoiceScope,
)
from src.services.voice_booking.support import NLU_CALL_REF, NLU_LIMIT_CODE
from src.services.voice_booking.timing import binding as trace_binding
from src.services.voice_booking.timing import detail, instant, span


class BookingVoiceBackend(Protocol):
    """Read authoritative resources and submit trusted audio decisions."""

    def reset_draft(self, turn: FinalTurn, revision: int) -> int: ...
    def quote(self, turn: FinalTurn, quote_id: str) -> dict: ...
    def fare_candidates(self, turn: FinalTurn, revision: int, query: str) -> list[dict]: ...
    def store_address_candidates(self, turn: FinalTurn, revision: int, updates: dict[str, list[dict]], *,
                                 booking_for: str | None = None, selections: dict[str, str] | None = None,
                                 confirmation_id: str | None = None, require_no_confirmation: bool = False) -> int: ...
    def select_address_candidates(self, turn: FinalTurn, revision: int, choices: dict[str, str]) -> int: ...
    def fare_estimate(self, turn: FinalTurn, revision: int, pickup: dict, dropoff: dict,
                      vehicle: str | None) -> list[dict]: ...
    def confirmation(self, turn: FinalTurn, confirmation_id: str) -> dict: ...
    def screen_booking_confirmation(self, scope: VoiceScope, revision: int, confirmation_id: str) -> dict: ...
    def present(self, scope: VoiceScope, response_id: UUID, presentation: Presentation) -> UUID: ...
    def confirm(self, turn: FinalTurn, presentation: Presentation, receipt: UUID | None) -> dict: ...
    def decline_booking(self, turn: FinalTurn, revision: int, confirmation_id: str, summary_hash: str) -> dict | None: ...
    def reconcile_booking(self, turn: FinalTurn, key: str) -> dict: ...
    def allow_manual(self, turn: FinalTurn, revision: int) -> None: ...


class VoiceDecision(TypedDict, total=False):
    intent: Literal["CONTINUE", "BOOK", "FARE", "LOOKUP", "REBOOK", "HANDOFF", "OTHER"]
    action: Literal["CONTINUE", "CONFIRM", "REJECT", "UNCLEAR", "RECALL_CHOICES", "ACCEPT_ADDRESS_PROPOSAL", "RETRY_QUOTE"]
    evidence: str | None
    booking_for: Literal["SELF", "OTHER"] | None
    pickup: str | None
    dropoff: str | None
    candidate_number: int | None
    vehicle: Literal["CAR", "MOTORBIKE"] | None
    booking_code: str | None


class ToolCall(Protocol):
    def __call__(self, name: str, arguments: dict) -> dict: ...


def _bind_tools(turn: FinalTurn) -> ToolCall:
    with span("graph.tools.bind"):
        tools = {
            tool.name: tool
            for tool in tools_for_turn(
                customer_id=turn.customer_id, call_id=turn.call_id,
                audio_epoch=turn.audio_epoch, final_turn_id=turn.turn_id,
            )
        }

    def invoke(name, arguments):
        tool = tools[name]
        started = perf_counter()
        result = error_class = error_code = None
        try:
            with span(f"graph.tool.{tool.name}"):
                result = tool.invoke(arguments)
                if "error" in result:
                    error = result["error"]
                    error_code = error.get("code") if isinstance(error, dict) else None
                    raise GsmError(409, error["code"], error["message"], error["recovery_action"])
                return result
        except BaseException as caught:
            error_class = type(caught).__name__
            raise
        finally:
            semantic.emit("tool.call", name=name, arguments=arguments, result=result, error_class=error_class,
                          error_code=error_code, elapsed_ms=round((perf_counter() - started) * 1000, 2))

    return invoke


@dataclass
class _Pending:
    source: tuple[int, UUID | None]
    presentation: Presentation
    receipt: UUID | None = None
    slot_question_played: bool = False
    list_response_id: UUID | None = None

    @property
    def context_only(self) -> bool:
        """A retained presentation with neither an ACK source nor a receipt."""
        return self.source[1] is None and self.receipt is None


@dataclass(frozen=True)
class _BookingOffer:
    confirmation: dict
    option: dict | None


class _SemanticAddressQuestion(Presentation):
    """A model suggestion awaiting spoken confirmation of one existing pin."""


class _OptionalQuestion(VoiceReply):
    """An invitation to hear more or recheck, outside booking consent."""


_ASK_ROUTE_ROLES = "Bác cho em xin điểm đón và điểm đến nhé."
_ROUTE_QUESTION = "Hai điểm này đúng không ạ?"
_ROUTE_CORRECTION_QUESTION = "Bác muốn sửa điểm đón hay điểm đến ạ? Bác cho em xin tên địa chỉ nhé."
_BOOKING_QUESTION = "Bác có muốn đặt chuyến này không?"
_REQUOTE_QUESTION = "Bác muốn em kiểm tra lại giá không ạ?"
_QUOTE_RECOVERY_QUESTION = "Bác muốn đổi địa chỉ, yêu cầu kiểm tra lại giá hay gặp tổng đài viên ạ?"
_BOOKING_CLARIFICATION = "Bác có muốn đặt chuyến này ngay không ạ?"
_SLOT_PROPOSAL_TTL = timedelta(seconds=45)
_ROUTE_CONTINUE_AFFIRMATIVES = {
    "dong y a", "toi dong y a", "da dong y", "vang dong y", "vang toi dong y",
    "xac nhan", "toi xac nhan", "da toi xac nhan", "vang toi xac nhan",
    "dung tuyen", "dung tuyen roi", "hai diem dung", "hai diem dung roi",
    "hai diem deu dung", "ca hai diem deu dung", "xac nhan tuyen", "toi xac nhan tuyen",
    "dung roi", "dung roi a", "dung vay", "da dung roi", "da dung roi a", "vang dung roi", "chinh xac",
    "dong y", "toi dong y", "dung roi dat di", "dung roi dat xe di", "dung tuyen roi dat di",
}
_SLOT_DENIALS = {
    "khong", "khong a", "khong dung", "khong dung dau", "khong phai", "da khong", "da khong a",
    "khong dong y", "toi khong dong y", "sai", "sai roi", "thoi", "thoi bo di", "dung lai",
}
_SlotInvalidation = Literal[
    "scope_changed", "expired", "processing_error", "playback_discarded", "service_changed", "declined", "competing_edit",
]


@dataclass(frozen=True, repr=False)
class _SlotQuestion:
    question: str
    proposal: VoiceDecision | None = None
    expires_at: datetime | None = None
    displaced_confirmation_id: str | None = None
    slot: Literal["pickup", "dropoff"] | None = None
    verify_place: bool = False


@dataclass
class _FareInquiry:
    candidate_sets: dict[str, dict | None] = field(default_factory=dict)
    selected: dict[str, str] = field(default_factory=dict)
    vehicle: str | None = None
    estimate_given: bool = False
    spoken_prices: str = ""
    failed_estimate: tuple[str | None, str | None] | None = None
    unresolved: set[str] = field(default_factory=set)

    def snapshot(self, booking_snapshot: dict) -> dict:
        state = booking_snapshot["state_snapshot"]
        return {**booking_snapshot, "state_snapshot": {
            **state,
            "candidate_sets": {**state["candidate_sets"], **self.candidate_sets},
            "route": {**state["route"], **dict.fromkeys(self.candidate_sets)},
        }}


@dataclass
class _Call:
    lock: Lock = field(default_factory=Lock)
    seen: set[UUID] = field(default_factory=set)
    epoch: int = -1
    revision: int = -1
    intent: str = "BOOK"
    preferred_vehicle: str | None = None
    prepared_option: tuple[str, str] | None = None
    selected: dict[str, str] = field(default_factory=dict)
    saved_drafts: dict[str, str] = field(default_factory=dict, repr=False)
    unresolved: set[str] = field(default_factory=set)
    superseded_candidates: dict[str, set[str]] = field(default_factory=dict, repr=False)
    rider: str | None = None
    blocked_offer_revision: int | None = None
    fare: _FareInquiry | None = field(default=None, repr=False)
    pending: _Pending | None = None
    address_proposal: Proposal | None = field(default=None, repr=False)
    screen_offer: tuple[VoiceScope, Presentation] | None = field(default=None, repr=False)
    slot_question: _SlotQuestion | None = field(default=None, repr=False)
    booking_retries: tuple[str, str, int] | None = None
    unresolved_booking_key: str | None = None
    failed_quote_id: str | None = None
    quote_failed_revision: int | None = None
    offered_quote_id: str | None = None
    offered_options: tuple[str, ...] = ()
    declined_places: dict[tuple[str, str], tuple] = field(default_factory=dict, repr=False)
    list_searches: dict[tuple[str, str], tuple[tuple, str]] = field(default_factory=dict, repr=False)
    recalled_candidate: str | None = None
    booking_stopped: bool = False
    optional_question: str | None = None
    rejected_route: str | None = None
    rejected_route_revision: int | None = None
    refused_option_offer: str | None = None
    clarification: tuple[int, str] | None = None
    clarification_count: int = 0
    last_empty_slot: str | None = None
    manual_offered: bool = False
    list_hint_spoken: bool = False
    closed: bool = False
    recent_turns: tuple[dict[str, str], ...] = ()

    def refresh(self, snapshot):
        epoch, revision = snapshot["audio_epoch"], snapshot["context_revision"]
        rider = snapshot["state_snapshot"]["booking_for"]
        if self.epoch != epoch or (self.rider is not None and self.rider != rider):
            self.declined_places.clear()
        if self.rider is not None and self.rider != rider:
            self.selected.clear()
            self.unresolved.clear()
            self.superseded_candidates.clear()
        self.rider = rider
        if self.epoch != epoch or self.revision != revision:
            self.offered_quote_id = None
            self.pending = None
            self.address_proposal = None
            self.screen_offer = None
            self.booking_retries = None
            self.invalidate_slot_proposal("scope_changed")
        else:
            self.expire_slot_proposal()
        if self.revision != revision and self.selected:
            for slot, items in _candidate_sets(snapshot).items():
                if all(item["candidate_id"] != self.selected.get(slot) for item in items):
                    self.selected.pop(slot, None)
        if self.revision != revision:
            self.fare = None
            self.quote_failed_revision = None
            self._refresh_saved_drafts(snapshot)
        if self.prepared_option and self.prepared_option[0] != snapshot["state_snapshot"]["current_confirmation_request_id"]:
            self.prepared_option = None
        if self.failed_quote_id != snapshot["state_snapshot"]["current_quote_id"]:
            self.failed_quote_id = None
        if self.blocked_offer_revision != revision:
            self.blocked_offer_revision = None
        self.epoch, self.revision = epoch, revision

    def _refresh_saved_drafts(self, snapshot):
        current = {}
        for slot in ("pickup", "dropoff"):
            if item := selected_route_candidate(snapshot["state_snapshot"], slot):
                candidate_id = item["candidate_id"]
                current[slot] = candidate_id
                if (candidate_id != self.saved_drafts.get(slot)
                        and candidate_id not in self.superseded_candidates.get(slot, ())):
                    # A committed draft takes priority over a stale in-memory choice or question.
                    if slot in self.unresolved or slot in self.selected:
                        self.selected[slot] = candidate_id
                        self.unresolved.discard(slot)
                    if self.slot_question and not self.slot_question.displaced_confirmation_id:
                        self.slot_question = None
        self.saved_drafts = current

    def usable_quote(self, quote):
        return bool(quote and quote["status"] == "READY" and quote["quote_id"] != self.failed_quote_id)

    def invalidate_slot_proposal(self, reason: _SlotInvalidation) -> None:
        if self.slot_question:
            if self.slot_question.proposal:
                instant(f"graph.slot_proposal.invalidated.{reason}")
            self.slot_question = replace(
                self.slot_question, question=_ASK_ROUTE_ROLES, proposal=None, expires_at=None, slot=None,
            )

    def block_unchanged_offer(self, snapshot) -> None:
        state = snapshot["state_snapshot"]
        if state["route"]["confirmed"] or state["current_quote_id"]:
            self.blocked_offer_revision = snapshot["context_revision"]

    def reset_draft_dialogue(self):
        """Discard dialogue for a draft already invalidated by the backend."""
        self.fare = self.address_proposal = self.pending = self.slot_question = None
        self.rejected_route = self.rejected_route_revision = self.clarification = None
        self.preferred_vehicle = self.offered_quote_id = self.recalled_candidate = None
        self.booking_retries = self.prepared_option = self.optional_question = None
        self.selected.clear()
        self.saved_drafts.clear()
        self.unresolved.clear()
        self.superseded_candidates.clear()
        self.declined_places.clear()
        self.list_searches.clear()
        self.recent_turns = ()

    def retire_address_slots(self, snapshot, slots):
        candidates = _candidate_sets(snapshot)
        for slot in slots:
            self.unresolved.add(slot)
            self.superseded_candidates.setdefault(slot, set()).update(item["candidate_id"] for item in candidates[slot])

    def addresses_for_dialogue(self, snapshot: dict) -> dict:
        """Exclude replaced candidate IDs from speech while retaining the live candidate-set binding."""
        state = snapshot["state_snapshot"]
        sets = dict(state["candidate_sets"])
        route = dict(state["route"])
        for slot, retired in self.superseded_candidates.items():
            if self.selected.get(slot) in retired:
                self.selected.pop(slot)
            current = sets.get(slot)
            if not current:
                continue
            candidates = current["candidates"]
            fresh = [item for item in candidates if item["candidate_id"] not in retired]
            draft = route.get(slot)
            if len(fresh) == len(candidates):
                continue
            sets[slot] = {**current, "candidates": fresh} if fresh else None
            # The stored Address has no ID. Equal addresses alone cannot prove which pin was chosen.
            draft_ids = {item["candidate_id"] for item in candidates if draft and item.get("address") == draft}
            if draft_ids & retired and self.selected.get(slot) not in draft_ids - retired:
                route[slot] = None
        dialogue = {**state, "route": route, "candidate_sets": sets}
        if not route["confirmed"]:
            for slot, choices in sets.items():
                if (choices and choices.get("expires_at") and route.get(slot)
                        and not selected_route_candidate(dialogue, slot)):
                    route[slot] = None
        return {**snapshot, "state_snapshot": dialogue}

    def slot_blocks_screen(self, revision: int, confirmation_id: str) -> bool:
        return self.blocked_offer_revision == revision or self.refused_option_offer == confirmation_id or (
            self.slot_question is not None and self.slot_question.displaced_confirmation_id == confirmation_id
        )

    def expire_slot_proposal(self) -> None:
        if self.slot_question and self.slot_question.expires_at and self.slot_question.expires_at <= now():
            self.pending = None
            self.invalidate_slot_proposal("expired")


class _State(TypedDict, total=False):
    turn: FinalTurn
    call: _Call
    tool: ToolCall
    snapshot: dict
    quote: dict | None
    offer: _BookingOffer | None
    meaning: BookingMeaning | None
    decision: VoiceDecision
    interpretation_rejected: bool
    route_updates: RouteUpdates | None
    address_proposal: Proposal
    recalled_candidate: str
    address_confirmation_id: str
    require_no_confirmation: bool
    verified_addresses: dict[str, list[dict]]
    reply: VoiceReply | None


_DECISIONS = {
    "intent": {"CONTINUE", "BOOK", "FARE", "LOOKUP", "REBOOK", "HANDOFF", "OTHER"},
    "action": {"CONTINUE", "CONFIRM", "REJECT", "UNCLEAR", "RECALL_CHOICES", "ACCEPT_ADDRESS_PROPOSAL", "RETRY_QUOTE"},
    "booking_for": {"SELF", "OTHER"},
    "vehicle": {"CAR", "MOTORBIKE"},
    "dialogue_control": {"CONTINUE", "RESTART", "PAUSE", "STOP", "REJECT_PROPOSAL",
                         "REPEAT_ROUTE", "REPEAT_PICKUP", "REPEAT_DROPOFF", "REPEAT_FARE"},
}
_TEXT_FIELDS = {"evidence": 2000, "pickup": 500, "dropoff": 500, "booking_code": 32}
_SPOKEN_CHOICE_LIMIT = 3
_SLOT_CHECK_OUTCOMES = frozenset({"accept", "repair", "clarify"})
_SLOT_CHECK_REASONS = frozenset({
    "outside_route", "roles_match", "grounded_implicit_pair", "no_explicit_route",
    "explicit_address_over_choice", "role_mismatch", "route_correction", "waypoint",
    "multiple_destinations", "multiple_pickups", "incomplete_route", "tentative_route",
    "unverified_direction", "ambiguous_route_proposal",
})


def _validate_decision(output, text):
    if not isinstance(output, dict) or set(output) - (_DECISIONS.keys() | _TEXT_FIELDS.keys()
                                                      | {"candidate_number", "booking_consent", "vehicle_update",
                                                         "offer_context_edit", "route_updates"}):
        return {"action": "UNCLEAR"}
    for field_name, options in _DECISIONS.items():
        if (value := output.get(field_name)) is not None and (not isinstance(value, str) or value not in options):
            return {"action": "UNCLEAR"}
    for field_name, limit in _TEXT_FIELDS.items():
        if "route_updates" in output and field_name in {"pickup", "dropoff"}:
            continue
        value = output.get(field_name)
        if value is not None and (
            not isinstance(value, str) or not value.strip() or len(value) > limit or value.casefold() not in text.casefold()
        ):
            return {"action": "UNCLEAR"}
    if "route_updates" not in output and (number := output.get("candidate_number")) is not None and type(number) is not int:
        return {"action": "UNCLEAR"}
    if not output.get("evidence"):
        return {"action": "UNCLEAR"}
    return output


def _repeat_target(text):
    match = fullmatch(
        r"(?:(?:da|vang|bac|ban|em|anh|chi|cho toi|cho minh) )*"
        r"(?:noi lai|nhac lai|doc lai|bao lai|nghe lai|lap lai)"
        r"(?: (bao gia|gia cuoc|gia xe|gia|dia chi(?: diem (?:don|den))?|diem don|diem den|chuyen|tuyen))?"
        r"(?: (?:giup|cho)(?: (?:toi|minh|em|bac))?)?(?: mot lan nua)?(?: (?:voi|nhe|di|duoc khong))?(?: a)?"
        r"(?: (?:toi|em|minh) chua nghe ro)?",
        _normalized_name(text),
    )
    return (match[1] or "last") if match else None


def _requests_current_route_again(text):
    # Keep tones and punctuation here: a question, a house address or a mixed instruction is not a bare ordinal.
    words = normalize("NFC", text).strip().casefold()
    ordinal = fullmatch(r"(?:(?:cái |ghim |phương án |lựa chọn )?(?:số |thứ ))?(?:[1-3]|một|hai|ba)[.!]?", words)
    return bool(ordinal or _repeat_target(words.replace("tuyến đường", "tuyến")) == "tuyen")


def _passive_answer(state):
    decision, meaning = state["decision"], state["meaning"]
    updates = state.get("route_updates")
    intent = decision.get("intent")
    return ((intent in {None, "OTHER", "CONTINUE"} or (
                intent == state["call"].intent and decision.get("action") == "UNCLEAR"))
            and decision.get("action") in {None, "UNCLEAR", "CONTINUE"}
            and not any(decision.get(k) for k in ("pickup", "dropoff", "booking_for", "vehicle", "candidate_number", "booking_code"))
            and (not updates or all(u.operation in {"KEEP", "UNCLEAR"} for u in (updates.pickup, updates.dropoff)))
            and (not meaning or (meaning.vehicle.operation in {"KEEP", "UNCLEAR"}
                                 and meaning.consent.act in {"NONE", "UNCLEAR"} and not meaning.context_edit_evidence)))


def _candidate_sets(snapshot):
    current_time = now()
    result = {}
    for slot, candidate_set in snapshot["state_snapshot"]["candidate_sets"].items():
        expires_at = candidate_set.get("expires_at") if candidate_set else None
        active = candidate_set and (not expires_at or datetime.fromisoformat(expires_at) > current_time)
        result[slot] = candidate_set["candidates"] if active else []
    return result


def _inspected_slots(pickup: str | None, dropoff: str | None) -> dict[str, str]:
    return {slot: value for slot, value in (("pickup", pickup), ("dropoff", dropoff))
            if isinstance(value, str) and value.strip() and len(value) <= 500}


def _address_clarification(snapshot, call):
    if call.clarification and call.clarification[0] == snapshot["context_revision"]:
        slot = call.clarification[1]
        if slot in {"pickup", "dropoff"}:
            return slot
    if call.intent == "BOOK":
        return _missing_route_slot(snapshot, call)
    return None


def _missing_route_slot(snapshot, call):
    state = snapshot["state_snapshot"]
    if state["route"]["confirmed"]:
        return None
    known = {slot for slot in ("pickup", "dropoff")
             if slot not in call.unresolved and selected_route_candidate(state, slot)}
    if len(known) == 1:
        return "dropoff" if "pickup" in known else "pickup"
    return None


def _refers_to_saved_gps(transcript, dialogue, decision, update, selected_id):
    if not update or update.operation != "SET" or not update.query:
        return False
    reference = normalize("NFC", update.query).strip().casefold()
    state = dialogue["state_snapshot"]
    pickup = state["route"].get("pickup") or {}
    if (reference not in {"đây", "vị trí hiện tại"} or pickup.get("source") != "DEVICE_LOCATION"
            or state["booking_for"] != "SELF" or decision.get("booking_for") not in (None, "SELF")):
        return False
    # Verify the exact origin phrase. A longer business name or a reference
    # to the destination must not be interpreted as the rider's GPS pickup.
    parsed = check_route_slots(transcript, {})
    if parsed.outcome == "clarify" or not parsed.pickup or normalize("NFC", parsed.pickup).casefold() != reference:
        return False
    return any(
        item.get("address") == pickup and selected_id in (None, item["candidate_id"])
        for item in _candidate_sets(dialogue)["pickup"]
    )


def _device_pickup_candidate(dialogue, booking_for):
    state = dialogue["state_snapshot"]
    if (booking_for or state["booking_for"]) != "SELF" or state["booking_for"] != "SELF":
        return None
    fixes = [item for item in _candidate_sets(dialogue)["pickup"]
             if item["address"].get("source") == "DEVICE_LOCATION" and item["address"].get("location")]
    selected = next((item for item in fixes if item["address"] == state["route"].get("pickup")), None)
    return selected or (fixes[0] if len(fixes) == 1 else None)


def _spoken_label(label):
    # Directional suffixes distinguish map markers on screen. A coordinate
    # difference alone gives the caller no verified street, gate or landmark.
    label = display_address_label(label)
    base, separator, suffix = label.rpartition(PIN_SEPARATOR)
    if separator and fullmatch(r"(?:ghim (?:phía (?:bắc|nam|đông|tây)|ở giữa|[A-Z])|kết quả [A-Z])", suffix):
        label = base
    return " ".join(label.replace(PIN_SEPARATOR, ", ").split())


def _spoken_candidate_route(addresses, candidate_sets=None, *, booking_for="SELF"):
    """Short route names; a place picked from a list keeps the words that set it apart in that list."""
    labels = []
    locations = []
    for slot in ("pickup", "dropoff"):
        item = addresses[slot]
        address = item.get("address", {})
        raw = address.get("display_address", item["label"])
        label = raw if display_address_label(raw) == item["label"] else item["label"]
        if slot == "pickup":
            label = spoken_pickup_label(label, address, booking_for)
        labels.append(_spoken_label(label))
        locations.append(address.get("location"))
    spoken = dict(zip(("pickup", "dropoff"), short_route_labels(*labels, locations=locations), strict=True))
    for slot, item in addresses.items():
        items = (candidate_sets or {}).get(slot) or []
        ids = [candidate["candidate_id"] for candidate in items]
        if len(items) > 1 and item.get("candidate_id") in ids:
            in_list = _short_labels(items)[ids.index(item["candidate_id"])]
            if len(in_list) > len(spoken[slot]):
                spoken[slot] = in_list
    if _normalized_name(spoken["pickup"]) == _normalized_name(spoken["dropoff"]):
        spoken["pickup"], spoken["dropoff"] = spoken_route_labels(*labels, locations=locations)
    for slot, item in addresses.items():
        spoken_address.note(item.get("address"), spoken[slot])
    return spoken["pickup"], spoken["dropoff"]


def _short_labels(items):
    """Spoken names for one candidate list, only as long as needed to tell the candidates apart."""
    if any(display_address_label(item["label"]) != item["label"] for item in items):
        items = distinguish_candidate_labels(items)
    labels = short_place_labels([item["label"] for item in items])
    for item, label in zip(items, labels, strict=True):
        _note_spoken_choice(item, label, items)
    return labels


def _note_spoken_choice(item, label, siblings):
    if not spoken_address.active():
        return
    names = _name_prefixes(item["label"]) | {_normalized_name(label)}
    names = {name for name in names if not any(
        candidate_id != item["candidate_id"] for candidate_id in _matching_candidate_ids(name, siblings)
    )}
    spoken_address.note(item.get("address"), label, menu_aliases=names)


def _spoken_choices(items, *, allow_single=False):
    if len(items) < 2 and not allow_single:
        return []
    choices = []
    occurrences = {}
    for item, label in zip(items, _short_labels(items), strict=True):
        name = _normalized_name(label)
        occurrences[name] = occurrences.get(name, 0) + 1
        choices.append(({**item, "spoken_label": label}, name))
    distinguishable = [item for item, name in choices if name and occurrences[name] == 1]
    return [{**item, "number": number}
            for number, item in enumerate(distinguishable[:_SPOKEN_CHOICE_LIMIT], 1)]


def _explicit_operator_request(text: str) -> bool:
    """Recognize a whole-turn request for an operator when interpretation is rejected."""
    wording = " ".join(normalize("NFC", text).casefold().split())
    return fullmatch(
        r"(?:xin |vui lòng )?(?:(?:cho (?:tôi|mình) )?(?:gặp|nói chuyện với)|"
        r"nối máy với|chuyển (?:tôi|mình) (?:đến|sang)) (?:tổng đài viên|nhân viên hỗ trợ)"
        r"(?: để (?:hỏi|trao đổi) về (?:chuyến này|chuyến đi này))?(?: giúp (?:tôi|mình))?[.!]?",
        wording,
    ) is not None


def _explicit_tentative_route_edit(text: str) -> bool:
    """Accept only an edit request followed by an isolated proposed route."""
    wording = " ".join(normalize("NFC", text).casefold().split())
    edit = fullmatch(
        r"(?:(?:tôi|mình) (?:muốn|cần) |xin )?(?:sửa|đổi) tuyến[.,:]? "
        r"(?:hình như|có lẽ|chắc là|tôi nghĩ là) (?P<route>[^,.!?:;]+)[.!]?",
        wording,
    )
    if edit is None:
        return False
    route = edit["route"]
    compound = search(
        r"\b(?:hoặc|hay|và|rồi|sau đó|cho|đặt|chốt|giữ nguyên|nối máy|tổng đài viên|nhân viên hỗ trợ)\b", route,
    )
    return compound is None and route_consent_veto(route, booking_for="SELF") is None


def _explicit_numbered_choice(text: str, choices: list[dict]) -> int | None:
    """Recognize a spoken number and an optional matching label for an active list."""
    if not choices:
        return None
    match = fullmatch(r"(?:chon )?so (1|2|3|mot|hai|ba)(?: (.+))?", _normalized_name(text))
    if not match:
        return None
    ordinal, suffix = match.groups()
    number = {"1": 1, "mot": 1, "2": 2, "hai": 2, "3": 3, "ba": 3}[ordinal]
    if number > len(choices):
        return None
    if suffix is None:
        return number
    choice = choices[number - 1]
    labels = _name_prefixes(choice["label"]) | {_normalized_name(choice["spoken_label"])}
    return number if suffix in labels else None


def _unqualified_affirmative(text: str, purpose: str, *, booking_for: str | None = None) -> bool:
    veto = route_consent_veto(text, booking_for=booking_for)
    if veto:
        instant(f"graph.consent.{purpose.lower()}_veto.{veto}")
    return veto is None


def _affirmed_endpoint(transcript, snapshot, binding):
    words = " " + _normalized_name(transcript) + " "
    mentions = {}
    for slot, items in _candidate_sets(snapshot).items():
        item = next((item for item in items if item["candidate_id"] == binding.get(f"{slot}_candidate_id")), None)
        if item:
            mentions[slot] = {name for name in _name_prefixes(item["label"]) if f" {name} " in words}
    pickup, dropoff = mentions.get("pickup", set()), mentions.get("dropoff", set())
    if pickup and not dropoff - pickup:
        return "pickup" if pickup - dropoff else "ambiguous"
    if dropoff and not pickup - dropoff:
        return "dropoff"
    return None


def _route_fingerprint(addresses):
    if isinstance(addresses, VoiceReply):
        return None
    return digest({slot: item.get("address", {}).get("location") or _normalized_name(item["label"])
                   for slot, item in addresses.items()})


def _matching_candidate_ids(name: str, candidates: list[dict]) -> list[str]:
    key = _normalized_name(name)
    if not key:
        return []
    return [
        candidate["candidate_id"] for candidate in candidates
        if key in _name_prefixes(candidate["label"])
        or key in _name_prefixes(candidate.get("address", {}).get("display_address", candidate["label"]))
        or key == _normalized_name(_spoken_label(candidate["label"]))
    ]


def _name_prefixes(label):
    label = display_address_label(label)
    parts = label.split(",")
    prefixes = {_normalized_name(",".join(parts[:index])) for index in range(1, len(parts) + 1)}
    for name in tuple(prefixes):
        if fullmatch(r"(?:so )?\d+[a-z]? .+", name):
            prefixes.add(name.removeprefix("so ") if name.startswith("so ") else "so " + name)
    address, separator, pin = label.rpartition(PIN_SEPARATOR)
    if separator and pin.startswith("ghim "):
        prefixes.add(_normalized_name(f"{address.split(',', 1)[0]} {pin}"))
    return prefixes


def _set_identity(candidate_set: dict) -> tuple:
    return (
        candidate_set.get("candidate_set_id"),
        candidate_set.get("expires_at"),
        tuple((item["candidate_id"], item["label"], map_point(item)) for item in candidate_set["candidates"]),
    )


def _active_list(snapshot, call, slot, *, mode=None, general=False, require_playback=True):
    pending = call.pending
    offered = pending.presentation.candidate_list if pending and (pending.list_response_id or not require_playback) else None
    if (offered is None or not offered.choices or (pending.presentation.binding["purpose"] == "GENERAL_PLACE" and not general) or offered.mode != (mode or call.intent) or offered.slot != slot
            or pending.presentation.revision != snapshot["context_revision"]
            or pending.source[0] != snapshot["audio_epoch"]):
        return None
    candidate_set = snapshot["state_snapshot"]["candidate_sets"].get(slot)
    if (not candidate_set or _set_identity(candidate_set) != offered.set_identity
            or not _candidate_sets(snapshot).get(slot)):
        return None
    return offered


def _declines_optional_question(text):
    words = normalize("NFKC", text).casefold().strip()
    if booking_offer_declined(words, heard_offer=True):
        return not search(r"\b(?:đặt|chốt|chuyến)\b", words)
    return bool(fullmatch(r"(?:dạ,? )?(?:không cần(?: đâu)?|khỏi)(?: ạ| nhé)?[.!]?", words))


def _mentions_choice_recall(text):
    words = _normalized_name(text)
    if search(r"\b(?:khong (?:muon|can)|dung|khoi) (?:doc|nhac|noi|nghe|lap) lai\b", words):
        return False
    return bool(search(
        r"\b(?:doc lai|nhac lai|noi lai|nghe lai|lap lai|chua nghe ro|khong nho|quen mat|"
        r"(?:quen|nho nham) (?:dia chi|lua chon|thu tu)|"
        r"(?:lua chon|dia chi|cho|diem) nao|so may|(?:so (?:[123]|mot|hai|ba)) .{0,35}o dau)\b", words,
    ))


def _recall_candidate_list(text, dialogue, call, *, interpreted=False):
    """Answer questions about the last heard list without interpreting them as selections."""
    slot = _address_clarification(dialogue, call)
    offered = _active_list(dialogue, call, slot)
    if not offered:
        return None
    words = _normalized_name(text)
    ordinal = r"(1|2|3|mot|hai|ba)"
    prefix = r"(?:(?:da|vang|bac|ban|em|anh|chi|cho toi|cho minh) )*"
    tail = r"(?: giup(?: toi|minh|em)?)?(?: vay| nhi| voi| nhe| a)*"
    ask_one = fullmatch(
        prefix + r"(?:nhac lai |doc lai )?(?:lua chon |dia chi )?so " + ordinal
        + r"(?: la (?:dia chi nao|diem nao|cho nao|o dau)| o dau)" + tail, words,
    ) or fullmatch(prefix + r"(?:nhac lai|doc lai) (?:dia chi )?so " + ordinal + tail, words)
    ask_list = fullmatch(prefix + r"(?:nhac lai|doc lai|noi lai)"
                         r"(?: (?:danh sach|dia chi|(?:cac|nhung) (?:lua chon|dia chi|dia diem)))?" + tail, words)
    # Scope question/hedge handling to a numbered choice in the current list.
    if not ask_one:
        uncertain = fullmatch(prefix + r"(?:(?:hinh nhu|co le|co phai|chac la) )?(?:chon )?(?:lua chon )?so "
                              + ordinal + r"(?: (?:dung khong|phai khong|hay sao|thi sao|a|ha))?", words)
        if uncertain and (search(r"[?？…]|\.{2,}", text)
                          or search(r"\b(?:hình như|có lẽ|có phải|chắc là|đúng không|phải không|hay sao|thì sao|à|hả)\b",
                                    text.casefold())):
            ask_one = uncertain
    if not ask_one:
        named_question = fullmatch(prefix + r"(?:co phai )?(?:lua chon )?so " + ordinal
                                   + r" la (.+?) (?:phai khong|dung khong|khong|ha|a)" + tail, words)
        if (named_question and any(named_question[2] in _choice_aliases(item) for item in offered.choices)
                and (text.rstrip().endswith(("?", "？")) or
                     search(r"\b(?:phải không|đúng không|à|hả)\b", text.casefold()))):
            ask_one = named_question
    if not (ask_one or ask_list or interpreted):
        return None
    entries = list(enumerate(offered.choices, 1))
    if ask_one:
        number = {"mot": 1, "hai": 2, "ba": 3, "1": 1, "2": 2, "3": 3}[ask_one[1]]
        entries = [entry for entry in entries if entry[0] == number] or entries
    if ask_one and len(entries) == 1:
        call.recalled_candidate = entries[0][1].candidate_id
    if spoken_address.active():
        siblings = _candidate_sets(dialogue)[slot]
        for _, entry in entries:
            for item in siblings:
                if item["candidate_id"] == entry.candidate_id:
                    _note_spoken_choice(item, entry.spoken_label, siblings)
    labels = ". ".join(f"Số {index}, {entry.spoken_label}" for index, entry in entries)
    return VoiceReply(f"{labels}. Bác muốn chọn điểm nào ạ?", call.pending.presentation, clarification=slot)


_ROLE_CUE = {"pickup": r"(?:diem don|don|tu)", "dropoff": r"(?:diem den|den|tra|xuong|toi)"}


def _selection_phrase(transcript, evidence, other_evidence, *, other_role=None):
    whole = transcript
    if not other_evidence:
        return whole
    expected = _normalized_name(evidence or transcript)
    other = _normalized_name(other_evidence)
    if other == expected:
        return whole
    parts = split(r"(?<=[,;.!?])\s*|\b(?:và|còn|nhưng|rồi)\b", transcript.casefold())
    separable = []
    for part in parts:
        normalized = _normalized_name(part)
        if other not in normalized or expected in normalized:
            continue
        if other_role and not search(rf"\b{_ROLE_CUE[other_role]}\b", normalized):
            continue
        separable.append(part)
    if len(separable) == 1:
        parts.remove(separable[0])
        return " ".join(parts)
    return whole


def _choice_aliases(choice):
    spoken = _normalized_name(choice.spoken_label)
    aliases = _name_prefixes(choice.label) | {spoken}
    if fullmatch(r"phia (?:bac|nam|dong|tay)", spoken):
        aliases.update({f"vi tri {spoken}", f"diem {spoken}"})
    return aliases


_CHOICE_PREFIX = r"(?:da |vang )?(?:toi |minh )?(?:(?:chon|lay) )?"
_ORDINAL = r"(?:(?:cai |ghim |phuong an |lua chon )?(?:so |thu ))?(\d+|mot|hai|ba)"


def _other_clause_evidence(update):
    return update.evidence if update and update.operation in {"SET", "UNCLEAR"} else None


def _list_reference_as_address(transcript, update, other_update, candidates):
    other_evidence = other_update.evidence if other_update and other_update.operation != "KEEP" else None
    phrase = _normalized_name(_selection_phrase(transcript, update.evidence, other_evidence))
    if (edit := search(r"\b(?:doi|sua|thay|tim lai) (?:diem don|diem den|dia chi)\b", phrase)):
        if _normalized_name(update.query) in phrase[edit.end():]:
            return False
    if _matching_candidate_ids(update.query, candidates):
        return not search(r"\b(?:doi|sua|thay|tim lai|dia chi khac)\b", phrase)
    ordinal = fullmatch(_CHOICE_PREFIX + _ORDINAL + r"(?: (.+))?", phrase)
    if ordinal:
        tail = ordinal[2]
        if (not tail or phrase.startswith(("chon ", "cai ", "phuong an ", "lua chon ", "thu "))
                or _matching_candidate_ids(tail, candidates)):
            return True
        if not ordinal[1].isdecimal() and phrase.startswith(ordinal[1] + " "):
            return False
        if fullmatch(r"(?:pho|duong|ngo|ngach|hem|to|thon|ap|khu) .+", tail):
            return False
        # Preserve a literal full house address even when the customer omits "street".
        return not (ordinal[1].isdecimal() and phrase.startswith("so ")
                    and _normalized_name(update.query) == phrase and len(tail.split()) >= 2)
    return False


def _bind_structured_choice(update, offered):
    """Bind Interpret's reference by position in the validated current list."""
    number = update.menu_number if update.menu_number is not None else update.number
    if number is None or not 1 <= number <= len(offered.choices):
        return None
    if update.number not in (None, number):
        return None
    return number, offered.choices[number - 1]


def _resolve_spoken_choice(transcript, update, other_update, offered, candidates):
    other_evidence = _other_clause_evidence(other_update)
    other_slot = "dropoff" if offered.slot == "pickup" else "pickup"
    phrase = _selection_phrase(transcript, update.evidence, other_evidence, other_role=other_slot)
    if (search(r"[?？…]|\.{2,}", phrase) or search(r"\b(?:hình như|có lẽ|chắc là)\b", phrase.casefold())
            or search(r"\b(?:à|hả)[.! ]*$", phrase.casefold())):
        return None
    phrase = _normalized_name(phrase.removeprefix("À,").removeprefix("à,"))
    # Match a complete spoken name before stripping a role cue or parsing an ordinal.
    named = fullmatch(_CHOICE_PREFIX + r"(.+?)(?: nhe| a)?", phrase)
    if named:
        ids = _matching_candidate_ids(named[1], candidates)
        if ids and not fullmatch(_ORDINAL, named[1]):
            if len(ids) != 1:
                return None
            return next(((i, item) for i, item in enumerate(offered.choices, 1)
                         if item.candidate_id == ids[0]), None)
    # Scope a short response, including any name the model omitted from its excerpt.
    role = rf"(?:{_ROLE_CUE[offered.slot]} (?:la |tai |o )?)?"
    phrase = fullmatch(_CHOICE_PREFIX + role + r"(.+?)(?: nhe| a)?", phrase)
    if not phrase:
        return None
    spoken = phrase[1]
    ordinal = fullmatch(_ORDINAL + r"(?: (?:la )?(.+))?", spoken)
    number = None
    if ordinal:
        term = ordinal[1]
        number = int(term) if term.isdecimal() else {"mot": 1, "hai": 2, "ba": 3}[term]
        spoken = ordinal[2]
    if update.number is not None and update.number != number:
        return None
    if number is not None and not 1 <= number <= len(offered.choices):
        return None
    if spoken is None:
        return (number, offered.choices[number - 1]) if update.name is None else None
    names = [spoken, *([_normalized_name(update.name)] if update.name else [])]
    match = None
    for name in names:
        ids = set(_matching_candidate_ids(name, candidates))
        ids.update(choice.candidate_id for choice in offered.choices if name in _choice_aliases(choice))
        if len(ids) != 1 or (match is not None and match not in ids):
            return None
        match = ids.pop()
    return next(
        ((index, choice) for index, choice in enumerate(offered.choices, 1)
         if choice.candidate_id == match and (number is None or index == number)),
        None,
    )


def _explicit_played_choice(text, offered, candidates):
    """Ground an entire selection command using the ordinary list resolver."""
    if not fullmatch(r"(?:(?:tôi|mình) )?(?:chọn|lấy) [\w ,–—-]+[.!]?", normalize("NFC", text).strip().casefold()):
        return None
    selection = AddressUpdate("SELECT", None, None, None, text)
    if not _resolve_spoken_choice(text, selection, None, offered, candidates):
        return None
    keep = AddressUpdate("KEEP", None, None, None, None)
    return RouteUpdates(selection, keep) if offered.slot == "pickup" else RouteUpdates(keep, selection)


def _asks_about_proposal(transcript):
    return fullmatch(
        r"(?:(?:em|bác) )?vừa đề xuất (?:chỗ|điểm|địa điểm) nào"
        r"(?:[?？,.]?\s+(?:đọc|nhắc|nói) lại(?: nhé| ạ)?)?[.!?？]?",
        normalize("NFC", transcript).strip().casefold(),
    )


def _place_key(address):
    point = address.get("location") or {}
    return (address["place_ref"],) if address.get("place_ref") else (address["display_address"], point.get("lat"), point.get("lng"))


def _general_candidate(items):
    if len(items) < 2 or not all(map_point(item) for item in items):
        return None
    labels = {normalize("NFC", item["address"].get("display_address") or "").casefold() for item in items}
    return items[0] if len(labels) == 1 and "" not in labels else None


_TERMINAL_CODE = r"\bt ?([1-9][0-9]?)\b"
_TERMINAL_WORDS = dict(zip("mot hai ba bon nam sau bay tam chin".split(), range(1, 10)))


def _airport_terminal_number(text):
    terminal = fullmatch(r"(?:nha ga |ga )?t(?:e)? ?([1-9][0-9]?|mot|hai|ba|bon|nam|sau|bay|tam|chin)",
                         _normalized_name(text))
    if terminal:
        return terminal[1] if terminal[1].isdecimal() else str(_TERMINAL_WORDS[terminal[1]])


def _airport_check_uses_current_venue(transcript, terminal_phrase, venue):
    airport = rf"(?:(?:san bay|cang hang khong)(?: quoc te)? )?{escape(_airport_name(venue))}"
    detail = escape(_normalized_name(terminal_phrase))
    return fullmatch(
        rf"(?:da |vang )?(?:co |tim |kiem tra |(?:cho |giup )?(?:minh |toi )?(?:tim|kiem tra) )?"
        rf"(?:{airport} )?{detail}(?: (?:o |tai |cua )?{airport})?"
        r"(?: khong| duoc khong)?(?: a| nhe| nha)?",
        _normalized_name(transcript),
    ) is not None


def _airport_name(label):
    words = _normalized_name(label.split(",", 1)[0])
    if search(rf"{_TERMINAL_CODE}|\b(?:nha ga|duong|pho|cong|loi vao|san do|bai do)\b", words.replace("cang hang khong", "")):
        return None
    name = fullmatch(r"(?:san bay|cang hang khong)(?: quoc te)? (.+)", words)
    return name[1] if name else None


def _airport_context(snapshot, call):
    slot = _address_clarification(snapshot, call)
    offered = _active_list(snapshot, call, slot)
    remembered = call.list_searches.get((call.intent, slot))
    if not offered or not remembered or remembered[0] != offered.set_identity:
        return None
    query = remembered[1]
    if not (name := _airport_name(query)):
        return None
    for item in _candidate_sets(snapshot)[slot]:
        if not map_point(item):
            continue
        label = item["address"]["display_address"]
        label_name = _airport_name(label)
        if label_name == name:
            return {"role": slot, "venue": label}
        if fullmatch(rf"{escape(name)} [a-z]{{3}}", label_name or ""):
            # Use the spoken airport name, with the locality of the verified airport pin.
            return {"role": slot, "venue": query.split(",", 1)[0] + label[len(label.split(",", 1)[0]):]}
    return None


def _exact_airport_terminal(addresses, venue, number):
    name = _airport_name(venue)
    matches = []
    for address in addresses:
        label = _normalized_name(address["display_address"].split(",", 1)[0])
        if search(rf"\b{escape(name)}\b", label) and set(findall(_TERMINAL_CODE, label)) == {number}:
            matches.append(address)
    return distinct_verified_places(matches)


def _general_place(snapshot, mode, slot, item, declined):
    address = item["address"]
    if (declined or {}).get((mode, slot)) == _place_key(address):
        return _different_address(snapshot, mode, slot)
    label = address["display_address"]
    _note_spoken_choice(item, label, _candidate_sets(snapshot)[slot])
    point = "đón" if slot == "pickup" else "đến"
    offered = CandidateList(uuid4(), mode, slot, _set_identity(snapshot["state_snapshot"]["candidate_sets"][slot]),
                            (SpokenChoice(item["candidate_id"], label, label),))
    question = f"Bản đồ có nhiều vị trí cùng tên. Bác có muốn chọn vị trí em đề xuất tại {label} làm điểm {point} không ạ?"
    return VoiceReply(question,
                      Presentation(snapshot["context_revision"], {"purpose": "GENERAL_PLACE"},
                                   candidate_list=offered, question=question),
                      clarification=slot)


def _different_address(snapshot, mode, slot):
    point = "đón" if slot == "pickup" else "đến"
    help_text = venue_help(mode, slot, snapshot["state_snapshot"]["booking_for"])
    return VoiceReply(f"{help_text} Bác cho em xin địa chỉ khác hoặc một mốc gần điểm {point} nhé.", clarification=slot)


def _general_place_answer(transcript, dialogue, call, repeat):
    pending = call.pending
    if not pending or pending.presentation.binding["purpose"] != "GENERAL_PLACE":
        return None
    offered = pending.presentation.candidate_list
    slot = offered.slot
    active = _active_list(dialogue, call, slot, general=True, require_playback=False)
    words = _proposal_words(transcript)
    if not active:
        return {"reply": VoiceReply(_EXPIRED, clarification=slot)} if words in _CHOOSE else None
    item = next(item for item in _candidate_sets(dialogue)[slot] if item["candidate_id"] == active.choices[0].candidate_id)
    semantic = isinstance(pending.presentation, _SemanticAddressQuestion)
    assent = words in _CHOOSE
    if assent and pending.list_response_id:
        return {"decision": {"intent": "CONTINUE"}, "recalled_candidate": item["candidate_id"]}
    if words in _DECLINE or venue_detail_response(transcript):
        call.declined_places[(call.intent, slot)] = _place_key(item["address"])
        (call.fare.unresolved if call.intent == "FARE" else call.unresolved).add(slot)
        return {"reply": _different_address(dialogue, call.intent, slot)}
    if (repeat in {"last", "dia chi", "diem don" if slot == "pickup" else "diem den"}
            or _asks_about_proposal(transcript) or assent or words is None):
        if semantic:
            return {"reply": VoiceReply(pending.presentation.question, pending.presentation, clarification=slot)}
        return {"reply": _general_place(dialogue, call.intent, slot, item, call.declined_places)}
    return None


def _read_only_context(snapshot, call, quote, offer, *, requote=False, structured=False):
    slot_question = call.slot_question
    clarification = (slot_question.slot or "route_slots") if slot_question else _address_clarification(snapshot, call)
    context_only = bool(structured and call.pending and call.pending.context_only)
    offered = _active_list(snapshot, call, clarification, require_playback=not context_only)
    choices = offered.choices if offered else ()
    options = (quote or {}).get("options", [])
    offered_options = list(call.offered_options) if quote and call.offered_quote_id == quote["quote_id"] else []
    option_fields = ("option_id", "service_name", "vehicle_category")
    if structured:
        option_fields += ("fare_vnd", "eta_s", "fare_basis")
    if slot_question:
        waiting_for = "ROUTE_SLOTS"
    elif call.pending and call.pending.presentation.candidate_list is None:
        waiting_for = call.pending.presentation.binding["purpose"]
    elif offered:
        waiting_for = "CANDIDATE_LIST"
    elif (call.intent == "BOOK" and call.quote_failed_revision == snapshot["context_revision"]
          and not call.usable_quote(quote)) or (call.intent == "FARE" and call.fare and call.fare.failed_estimate):
        waiting_for = "QUOTE_RECOVERY"
    elif requote and call.intent == "BOOK":
        waiting_for = "REQUOTE"
    elif call.intent == "BOOK" and (quote or {}).get("status") == "READY" and (
        snapshot["state_snapshot"]["current_confirmation_request_id"]
        and snapshot["context_revision"] != call.blocked_offer_revision
    ):
        # The current offer is conversational context even if its playback proof was consumed or canceled.
        waiting_for = "BOOKING"
    elif structured and offered_options:
        waiting_for = "VEHICLE"
    elif call.optional_question:
        waiting_for = "OPTIONAL_QUESTION"
    else:
        waiting_for = None
    questions = {"ROUTE": _ROUTE_QUESTION, "BOOKING": _BOOKING_QUESTION, "REQUOTE": _REQUOTE_QUESTION,
                 "QUOTE_RECOVERY": _QUOTE_RECOVERY_QUESTION}
    question = (slot_question.question if slot_question else
                call.optional_question if waiting_for == "OPTIONAL_QUESTION" else questions.get(waiting_for))
    if not slot_question and call.pending and call.pending.presentation.question:
        question = call.pending.presentation.question
    return {
        "intent": call.intent,
        "booking_for": snapshot["state_snapshot"]["booking_for"],
        "waiting_for": waiting_for,
        "question": question,
        "clarification": clarification,
        "current_offer": {
            key: offer.option[key] for key in ("option_id", "vehicle_category", "service_name")
        } if offer and offer.option else None,
        "candidate_choices": [
            {"number": number, "spoken_label": item.spoken_label, "label": item.label}
            for number, item in enumerate(choices, 1)
        ],
        "options": [{key: option[key] for key in option_fields if key in option} for option in options],
        "offered_option_ids": offered_options,
    }


def _vehicle_matches(option, update):
    return ((update.category is None or option["vehicle_category"] == update.category)
            and (update.option_id is None or option["option_id"] == update.option_id))


_SEAT_WORDS = {"hai": 2, "bốn": 4, "tư": 4, "năm": 5, "bảy": 7, "tám": 8, "chín": 9}
_SPOKEN_SEATS = re.compile(r"\b(\d{1,2}|hai|bốn|tư|năm|bảy|tám|chín)\s*chỗ\b", re.IGNORECASE)


def _requested_options(options, update, *, structured=False):
    """Validate the selected option ID, with seat matching kept for legacy dialogue.

    The legacy interpreter may report only the category ("ô tô") for "ô tô bốn chỗ". The seat count is read from the grounded
    evidence and kept only when it names exactly one offered class, so an unclear request still gets the list.
    """
    if structured and update.option_id is None:
        return []
    matches = [option for option in options if _vehicle_matches(option, update)]
    if len(matches) < 2 or update.option_id is not None or not update.evidence:
        return matches
    if search(r"\b(?:hay|hoặc)\b", update.evidence.casefold()):
        return matches  # "bốn hay năm chỗ" is undecided: keep asking.
    said = {int(word) if word.isdigit() else _SEAT_WORDS[word.casefold()]
            for word in _SPOKEN_SEATS.findall(normalize("NFC", update.evidence))}
    if len(said) != 1:
        return matches
    seats = re.compile(rf"\b{said.pop()}\s*chỗ\b", re.IGNORECASE)
    narrowed = [option for option in matches
                if seats.search(vehicle_service_label(option["vehicle_category"], option.get("service_name") or ""))]
    return narrowed if len(narrowed) == 1 else matches


def _unique_option(quote, update, *, structured=False):
    matches = _requested_options(quote["options"], update, structured=structured)
    return matches[0] if len(matches) == 1 else None


def _addresses_booking_offer(offer: _BookingOffer | None, meaning: BookingMeaning | None) -> bool:
    return offer is not None and meaning is not None and (
        meaning.consent.target == "BOOKING_OFFER"
        or meaning.vehicle.operation in {"SET", "UNCLEAR"}
        or meaning.context_edit_evidence is not None
    )


def _address_replacement_command(slot, query):
    role = "đón" if slot == "pickup" else "(?:đến|trả)"
    return rf"(?:(?:tôi|mình) (?:muốn )?)?(?:đổi|sửa|thay) điểm {role} (?:sang|thành) {escape(query.casefold())}"


def _explicit_address_replacement(transcript, slot, update):
    wording = normalize("NFC", transcript).casefold()
    command = _address_replacement_command(slot, update.query)
    return (search(r"(?:^|[,;.!]\s*)" + command + r"(?!\w)", wording) is not None
            and supports_route_query(transcript, slot, update.query, update.evidence or update.query))


def _offer_edit_has_competing_meaning(wording: str) -> bool:
    # Route consent treats a single named endpoint as insufficient before checking polarity.
    wording = " ".join(normalize("NFKC", wording).casefold().split())
    for role in ("đón", "đến", "trả"):
        wording = wording.replace(f"điểm {role}", role)
    return route_consent_veto(wording, booking_for="SELF") not in {None, "edit", "non_substantive"}


def _offer_role_mentioned(slot, wording):
    # Folding “tôi” to “toi” would turn a pronoun into a destination cue.
    words = _normalized_name(" ".join(split(r"\btôi\b", normalize("NFC", wording).casefold())))
    return search(rf"\b{_ROLE_CUE[slot]}\b", words) is not None


def _without_address_spans(wording, addresses):
    for address in sorted(addresses, key=len, reverse=True):
        wording = " ".join(split(rf"(?<!\w){escape(address.casefold())}(?!\w)", wording))
    return wording


def _matching_offer_place(query, candidates):
    """A fuzzy hit proves the spoken span only at a complete canonical address component."""
    if len(candidates) != 1:
        return None
    candidate = candidates[0]
    address = candidate.get("address") or {}
    if (address.get("provider") != "VIETMAP" or address.get("source") != "TEXT_SEARCH"
            or not map_point(candidate) or not address.get("place_ref")):
        return None
    spoken = normalize("NFC", query).casefold().replace(",", " ").split()
    prefix = []
    for component in normalize("NFC", address.get("display_address") or "").casefold().split(","):
        prefix.extend(component.split())
        if prefix and spoken == prefix:
            return address
    return None


def _interrupted_address_instruction(transcript, decision, meaning):
    # A detached “Khoan,” can interrupt the offer before a separate address instruction.
    pause, comma, instruction = transcript.partition(",")
    if not comma or pause.strip().casefold() != "khoan" or not meaning or meaning.consent.act != "NONE":
        return None
    if meaning.vehicle.operation != "KEEP" or any(decision.get(k) for k in ("vehicle", "booking_for", "booking_code")):
        return None
    instruction = instruction.strip()
    evidence = meaning.context_edit_evidence
    if not evidence or evidence.casefold() not in {instruction.casefold(), transcript.strip().casefold()}:
        return None
    slots = [slot for slot in ("pickup", "dropoff") if decision.get(slot)]
    if len(slots) != 1 or check_route_slots(instruction, decision).reason != "roles_match":
        return None
    slot = slots[0]
    query = decision[slot]
    command = _address_replacement_command(slot, query)
    if not fullmatch(command + r"(?:,? (?:nhé|nha|ạ))?[.!]?", instruction.casefold()):
        return None
    return instruction, slot


def _safe_offer_edit_speech(transcript, decision, meaning, edits, *, focused=None, retained_role=None):
    """Return the relevant speech and its non-address wording when the edit is safe to apply."""
    if decision.get("action") != "CONTINUE":
        return None
    edit = transcript.strip()
    if (meaning.consent.act, meaning.consent.target) == ("CONDITIONAL", "BOOKING_OFFER"):
        parts = split(r"\b(?:nhưng|mà)\b", edit, maxsplit=1, flags=2)
        if len(parts) != 2 or not parts[0].strip(" ,") or _offer_edit_has_competing_meaning(parts[0]):
            return None
        edit = parts[1].strip(" ,")
    elif meaning.consent.act != "NONE":
        return None

    if retained_role:
        role = "đón" if retained_role == "pickup" else "đến"
        keep = rf"(?:điểm {role} giữ nguyên|giữ nguyên điểm {role})"
        # Exempt an explicit KEEP clause for the other role, never negation or a question.
        edit = sub(rf"^{keep}[,;]? +|[,;]? +{keep}[.!]?$", "", edit, count=1, flags=2).strip(" ,;")

    spoken = " ".join(normalize("NFC", edit).casefold().split())
    # The route checker recognizes correction polarity but a bare “không phải X” can
    # still support X as an excerpt. Bind all edited queries to the affirmative clause.
    rival = ""
    if contrast := fullmatch(r"không phải (.+?)\s*[,;:.–—]\s*(?:cứ|chuyển sang) (.+)", spoken):
        rival, spoken = contrast.groups()
    elif contrast := fullmatch(r"(.+?)\s*[,;–—]?\s*\bchứ không phải (.+)", spoken):
        spoken, rival = contrast.groups()
    if rival and (_offer_edit_has_competing_meaning("ở " + rival)
                  or search(r"[,;:!?]|\b(?:đặt|chốt|xác nhận|đồng ý|và|rồi|ghé)\b", rival)):
        return None

    addresses = []
    for slot, update in edits:
        if update.operation != "SET" or not update.evidence:
            return None
        query = " ".join(normalize("NFC", update.query).casefold().split())
        span = rf"(?<!\w){escape(query)}(?!\w)"
        if (not search(span, spoken) or search(span, rival)
                or search(r"[.!?？;:]|\b(?:và|rồi|hoặc|hay|nếu|nhưng|còn|đặt|chốt|hủy|huỷ|chọn|tổng đài viên|không phải)\b",
                          query)
                or fullmatch(r"(?:(?:chỗ|điểm|địa chỉ|vị trí) )?(?:đây|này|đó|đấy|ấy|kia)|vị trí hiện tại", query)
                or fullmatch(_ORDINAL, _normalized_name(query))
                or not supports_route_query(transcript, slot, update.query, update.evidence)):
            return None
        addresses.append(query)

    wording = _without_address_spans(spoken, addresses)
    if (_offer_edit_has_competing_meaning(wording)
            or search(r"\b(?:đồng ý|xác nhận|giữ nguyên)\b|\b(?:và|rồi)\s+(?:đặt|chốt)\b", wording)
            or (not decision.get("booking_for") and search(r"\b(?:đặt|chốt)\b", wording))):
        return None
    if len(edits) == 1 and not rival and edits[0][0] != focused and fullmatch(
        r"\s*(?:(?:dạ|vâng)[, ]+)?\s*(?:(?:nhé|ạ|nha)\s*)?[.!]?", wording,
    ):
        return None
    return edit, wording


def _grounded_offer_route_edit(edit, wording, decision, edits):
    """Recover an explicit single address role when offer-context evidence is missing."""
    if len(edits) != 1:
        return False
    check = check_route_slots(edit, decision)
    slot, update = edits[0]
    wording = wording.rstrip(".!")
    if search(r"[.!?;]|\b(?:thì|chứ|rồi|hoặc|hay|và|nhưng|mà)\b", wording):
        return False
    if check.reason == "roles_match":
        return True
    other = "dropoff" if slot == "pickup" else "pickup"
    if check.reason == "role_mismatch":
        # The local parser can include the closing courtesy word in the location.
        return getattr(check, other) is None and getattr(check, slot) == f"{update.query} giúp"
    return (check.reason in {"no_explicit_route", "route_correction"}
            and _offer_role_mentioned(slot, wording) and not _offer_role_mentioned(other, wording))


def _retry_address(transcript: str, snapshot: dict, call: _Call) -> VoiceDecision | None:
    state = snapshot["state_snapshot"]
    if state["current_booking_id"]:
        return None
    restated = explicit_address_restatement(transcript)
    if not restated:
        return None
    slot = next(iter(restated))
    previous = state["candidate_sets"].get(slot)
    if (_address_clarification(snapshot, call) != slot and call.slot_question is None
            and (not previous or previous["candidates"])):
        return None
    return {"intent": "CONTINUE", "action": "CONTINUE",
            "pickup": restated.get("pickup"), "dropoff": restated.get("dropoff")}


_BOOKING_REQUOTE_ERRORS = {"QUOTE_EXPIRED", "QUOTE_INVALIDATED", "NO_VEHICLE"}


def _quote_lookup_failed(code):
    return code.startswith("PROVIDER_") or code in {"NO_VEHICLE", "NO_ROUTE", "OUTSIDE_SERVICE_AREA", "OUTSIDE_VIETNAM",
                                                         "LOCATION_UNVERIFIED", "FLEET_UNAVAILABLE"}


def _quote_recovery(code=None):
    if code is None:
        return VoiceReply("Em vẫn giữ hai địa chỉ bác đã chọn. Bác có thể đổi địa chỉ, yêu cầu tra lại giá "
                          "hoặc gặp tổng đài viên khi muốn tiếp tục.")
    reasons = {
        "NO_VEHICLE": "Hiện chưa có xe phù hợp cho tuyến này.",
        "NO_ROUTE": "Em chưa tính được đường đi giữa hai địa chỉ này.",
        "OUTSIDE_SERVICE_AREA": "Tuyến này ngoài vùng phục vụ.",
        "OUTSIDE_VIETNAM": "Tuyến này ngoài vùng phục vụ.",
        "LOCATION_UNVERIFIED": "Em chưa xác minh được vị trí trên tuyến này.",
    }
    return VoiceReply(f"{reasons.get(code, 'Em chưa lấy được báo giá cho tuyến này.')} {_QUOTE_RECOVERY_QUESTION}")


def _address_assessment_failed(slot):
    role = {"pickup": "điểm đón", "dropoff": "điểm đến", "addresses": "hai địa chỉ"}[slot]
    return VoiceReply(f"Em chưa xác minh được {role} trên bản đồ lúc này. "
                      "Bác có thể cho em một địa chỉ khác hoặc yêu cầu gặp tổng đài viên.", clarification=slot)


_ADDRESS_WORKERS = ThreadPoolExecutor(max_workers=4, thread_name_prefix="gsm-address")
_RELATIVE_ADDRESS = (
    r"\b(?:đây|đó|kia|chỗ cũ|điểm cũ|như trên|điểm đón|điểm đến|điểm trả|"
    r"đối diện|bên cạnh|kế bên|sát bên|phía trước|phía sau|bên trong|bên ngoài|lân cận|"
    r"cùng (?:đường|phố|phường|quận|huyện|thành phố|tỉnh|khu vực|tòa nhà|toà nhà|địa chỉ))\b"
)

_BOOKED_REPLY = "Đã ghi nhận chuyến. Mã chuyến đang hiện trên màn hình, bạn có thể kiểm tra và theo dõi chuyến ở đó."


def _short_error(code):
    if code == INTERPRETATION_UNAVAILABLE:
        instant("graph.reply.interpretation_unavailable")
        return VoiceReply("Em chưa xử lý được lời bác lúc này. Bác nói lại giúp em hoặc yêu cầu gặp tổng đài viên nhé.")
    if code == NLU_LIMIT_CODE:
        instant("graph.reply.llm_request_limit_fallback")
        return VoiceReply("Hệ thống trả lời tự động đang tạm dừng. Bạn có thể nhập tay trên màn hình hoặc chờ tổng đài viên.")
    if code == "ADDRESS_NUMBER_UNVERIFIED":
        instant("graph.reply.address_number_unverified")
        return VoiceReply("Tôi chưa xác minh được số nhà. Bạn đọc lại số nhà, tên đường và cho tôi biết thêm phường, xã hoặc khu vực nhé.")
    if code.startswith("PROVIDER_"):
        instant("graph.address_lookup.unavailable")
        return VoiceReply("Em chưa tra được bản đồ lúc này. Bác thử lại sau ít phút nhé.")
    if code in {"TOOL_UNAVAILABLE", "OUTSIDE_SERVICE_AREA", "OUTSIDE_VIETNAM", "LOCATION_UNVERIFIED", "NO_ROUTE"}:
        instant("graph.reply.provider_unavailable")
        return VoiceReply("Em chưa tìm được địa chỉ hoặc tuyến phù hợp. Bác có thể nói lại hoặc yêu cầu hỗ trợ.")
    if code in _BOOKING_REQUOTE_ERRORS | {"FLEET_UNAVAILABLE", "NO_VEHICLE_AVAILABLE"}:
        instant("graph.reply.quote_or_vehicle_unavailable")
        reason = {"QUOTE_EXPIRED": "Báo giá trước đã hết hạn.",
                  "QUOTE_INVALIDATED": "Báo giá trước không còn hiệu lực."}.get(code, "Hiện không có xe phù hợp.")
        return _OptionalQuestion(f"{reason} {_REQUOTE_QUESTION}")
    if code == "REBOOK_REQUIRES_REAL_ADDRESS":
        instant("graph.reply.rebook_needs_addresses")
        return VoiceReply("Bác cho em xin lại điểm đón và điểm đến của chuyến này nhé.")
    if code == "OPERATION_OUTCOME_UNKNOWN":
        instant("graph.reply.operation_pending")
        return VoiceReply("Hệ thống đang kiểm tra kết quả đặt xe.")
    if code == "BOOKING_OPERATION_FAILED":
        return _OptionalQuestion("Yêu cầu đặt chuyến vừa rồi không thành công. Bác muốn em kiểm tra lại chuyến không ạ?")
    if code == "BOOKING_SUBMISSION_UNAVAILABLE":
        return VoiceReply("Em chưa gửi được xác nhận bằng giọng nói. Bác có thể kiểm tra chuyến hoặc thử lại.")
    if code in {"CALL_NOT_ACTIVE", "UNAUTHORIZED", "FORBIDDEN"}:
        instant("graph.reply.inactive")
        return None
    instant("graph.reply.context_changed")
    return VoiceReply("Trạng thái phiên đã thay đổi. Bác muốn em hỗ trợ gì tiếp theo ạ?")


class VoiceBookingGraph:
    """One bounded graph invocation per final, with no saved transcript or address."""

    _RECONNECT_BOOKING_LIMIT = 128

    def __init__(
        self,
        interpret: Callable[[str, dict], VoiceDecision],
        backend: BookingVoiceBackend,
        *,
        bind_tools: Callable[[FinalTurn], ToolCall] = _bind_tools,
        verify_booking_consent: Callable[[str, dict[str, str | None]], str] | None = None,
        verify_route_consent: Callable[[str, dict[str, str | None]], str] | None = None,
        address_lookup: Callable[[str, str, str], tuple[list[dict], dict | None]] | None = None,
        parallel_address_lookup: Callable[[str, str, str], tuple[list[dict], dict | None]] | None = None,
        audit: voice_audit.VoiceAuditLog | None = None,
        structured_dialogue: bool = False,
    ):
        self._interpret = voice_audit.counted(interpret, "nlu_calls")
        self._backend = backend
        self._bind_tools = bind_tools
        self._verify_booking_consent = voice_audit.counted(verify_booking_consent, "verifier_calls")
        self._verify_route_consent = voice_audit.counted(verify_route_consent, "verifier_calls")
        self._address_lookup = voice_audit.counted(address_lookup, "address_judge_calls")
        self._parallel_address_lookup = voice_audit.counted(parallel_address_lookup, "address_judge_calls")
        self._audit = audit
        self._structured_dialogue = structured_dialogue
        self._calls: dict[UUID, _Call] = {}
        self._disconnected_bookings: OrderedDict[tuple[UUID, UUID], str] = OrderedDict()
        self._guard = Lock()
        graph = StateGraph(_State)
        graph.add_node("read_call", observe_node("read_call", self._read_call))
        graph.add_node("interpret", observe_node("interpret", self._interpret_turn))
        graph.add_node("booking", observe_node("booking", self._booking))
        graph.add_node("history", observe_node("history", self._history))
        graph.add_node("handoff", observe_node("handoff", self._handoff))
        graph.add_edge(START, "read_call")
        graph.add_edge("read_call", "interpret")
        graph.add_conditional_edges("interpret", self._observed_next, ["booking", "history", "handoff"])
        for node in ("booking", "history", "handoff"):
            graph.add_edge(node, END)
        self._graph = graph.compile()

    def _call_for(self, scope: VoiceScope) -> _Call:
        with self._guard:
            call = self._calls.get(scope.call_id)
            if call is None:
                key = self._disconnected_bookings.pop((scope.call_id, scope.customer_id), None)
                call = self._calls[scope.call_id] = _Call(unresolved_booking_key=key)
            return call

    def run(self, turn: FinalTurn) -> VoiceReply | None:
        """Ignore duplicate finals and synthesize only the resulting reply; audit every final."""
        turn_note: dict = {}
        token = voice_audit.TURN_NOTE.set(turn_note)
        call_token = NLU_CALL_REF.set(voice_audit.sha256(str(turn.call_id))[:16])
        reply = None
        render_token = spoken_address.begin(turn.customer_id, transcript=turn.transcript)
        try:
            reply = self._run(turn, turn_note)
            return spoken_address.render(reply)
        finally:
            spoken_address.end(render_token)
            NLU_CALL_REF.reset(call_token)
            voice_audit.TURN_NOTE.reset(token)
            if self._audit is not None:
                self._audit.record(turn, turn_note, reply)

    def _run(self, turn: FinalTurn, turn_note: dict) -> VoiceReply | None:
        if not turn.transcript.strip() or len(turn.transcript) > 2000:
            turn_note["outcome"] = "REJECTED_INPUT"
            return VoiceReply("Bác nói lại ngắn gọn hơn giúp em nhé.")
        call = self._call_for(turn)
        with call.lock:
            if call.closed or turn.turn_id in call.seen:
                turn_note["outcome"] = "CALL_CLOSED" if call.closed else "DUPLICATE_IGNORED"
                return None
            if len(call.seen) >= 4096:
                turn_note["outcome"] = "SESSION_TURN_LIMIT"
                return VoiceReply("Phiên thoại đã dài. Bác vui lòng kết thúc và bắt đầu cuộc gọi mới nhé.")
            call.seen.add(turn.turn_id)
            call.screen_offer = None
            try:
                with tracing_context(enabled=False):
                    result = self._graph.invoke({"turn": turn, "call": call, "tool": self._bind_tools(turn)})
                meaning = result.get("meaning")
                turn_note.update(outcome="OK", decision=result.get("decision"),
                                 consent_act=meaning.consent.act if meaning else None)
                reply = self._offer_manual(turn, call, result.get("reply"))
                if reply and reply.clarification in {"pickup", "dropoff", "addresses", "route_slots"}:
                    reply = replace(reply, route_prompt_revision=call.revision)
                # Replace previous eligibility even if the new turn did not need a presentation.
                call.pending = (
                    _Pending((turn.audio_epoch, turn.turn_id), reply.presentation)
                    if reply and reply.presentation else None
                )
            except GsmError as error:
                code = error.data["code"]
                turn_note.update(outcome="HANDLED_ERROR", error_code=code)
                if code == INTERPRETATION_UNAVAILABLE or code.startswith("PROVIDER_"):
                    # Keep search context without carrying consent proof across the failed turn.
                    if call.pending and call.pending.presentation.candidate_list is None:
                        call.pending = None
                    elif call.pending and call.pending.presentation.binding["purpose"] != "CANDIDATE_LIST":
                        call.pending.list_response_id = None
                    return _short_error(code)
                call.pending = None
                call.address_proposal = None
                call.invalidate_slot_proposal("processing_error")
                if code == NLU_LIMIT_CODE:
                    return self._llm_limit_reply(turn, call)
                reply = _short_error(code)
            call.optional_question = reply.text if isinstance(reply, _OptionalQuestion) else None
            if self._structured_dialogue and reply:
                call.recent_turns = (*call.recent_turns[-1:], {
                    "customer": turn.transcript[:600], "assistant": reply.text[:600],
                })
            return reply

    def _llm_limit_reply(self, turn, call):
        """Past the LLM request cap, stop calling the model and hand the call to a person."""
        instant("graph.reply.llm_request_limit")
        try:
            tool = self._bind_tools(turn)
            revision = tool("read_call", {})["context_revision"]
            if not call.manual_offered:
                self._backend.allow_manual(turn, revision)
                call.manual_offered = True
            return self._queue_operator(call, tool, revision, "TOOL_FAILURE")
        except GsmError:
            return _short_error(NLU_LIMIT_CODE)

    def _offer_manual(self, turn, call, reply):
        if reply and call.pending and reply.presentation is call.pending.presentation and reply.presentation.candidate_list:
            return reply
        key = (call.revision, reply.clarification) if reply and reply.clarification else None
        empty_slot = reply.clarification if reply and reply.address_not_found else None
        repeated = key is not None and not _repeat_target(turn.transcript) and (key == call.clarification or
                                        (empty_slot is not None and empty_slot == call.last_empty_slot))
        instant("graph.reply_state", has_reply=reply is not None, handoff=bool(reply and reply.handoff),
                repeated=repeated)
        call.clarification, call.last_empty_slot = key, empty_slot
        if not repeated or (reply and reply.presentation and reply.presentation.binding["purpose"] == "GENERAL_PLACE"):
            call.clarification_count = 0
            return reply
        call.clarification_count = min(2, call.clarification_count + 1)
        if call.clarification_count < 2:
            return reply
        if call.intent == "FARE":
            return reply
        if not call.manual_offered:
            try:
                self._backend.allow_manual(turn, call.revision)
            except GsmError:
                instant("graph.manual_fallback.unavailable")
                return reply
            call.manual_offered = True
            instant("graph.manual_fallback")
        return replace(reply, text=reply.text + " Bác có thể nhập tay hoặc yêu cầu gặp tổng đài viên.")

    def playback_finished(self, turn: FinalTurn, response_id: UUID, presentation: Presentation | None) -> bool:
        """Record one matching presentation after the host verifies playback."""
        if presentation is None or (call := self._calls.get(turn.call_id)) is None:
            return False
        with call.lock:
            pending = call.pending
            if (call.closed or pending is None or pending.receipt is not None or pending.slot_question_played
                    or pending.list_response_id is not None
                    or pending.source != (turn.audio_epoch, turn.turn_id)
                    or pending.presentation is not presentation):
                return False
            if presentation.binding["purpose"] == "ADDRESS_RECOVERY":
                proposal = call.address_proposal
                if not proposal or not proposal.current(turn) or proposal.presentation is not presentation:
                    return False
                pending.list_response_id = response_id
                return True
            if offered := presentation.candidate_list:
                expires_at = offered.set_identity[1]
                if expires_at and datetime.fromisoformat(expires_at) <= now():
                    call.pending = None
                    return False
                pending.list_response_id = response_id
                return True
            if presentation.binding["purpose"] == "ROUTE_SLOTS":
                question = call.slot_question
                if question is None or question.expires_at is None or question.expires_at <= now():
                    call.pending = None
                    call.invalidate_slot_proposal("expired")
                    return False
                pending.slot_question_played = True
                return True
            try:
                pending.receipt = self._backend.present(turn, response_id, presentation)
            except GsmError:
                call.pending = None
                return False
            return True

    def screen_booking_reply(self, scope: VoiceScope, revision: int, confirmation_id: str) -> VoiceReply | None:
        """Prepare and render the exact current screen readback."""
        token = spoken_address.begin(scope.customer_id)
        try:
            return spoken_address.render(self._screen_booking_reply(scope, revision, confirmation_id))
        finally:
            spoken_address.end(token)

    def _screen_booking_reply(self, scope, revision, confirmation_id):
        call = self._call_for(scope)
        with call.lock:
            if call.closed or call.unresolved_booking_key or call.slot_blocks_screen(revision, confirmation_id):
                return None
            try:
                confirmation = self._backend.screen_booking_confirmation(scope, revision, confirmation_id)
            except GsmError:
                return None
            if confirmation["quote_id"] == call.failed_quote_id:
                return None
            pending = call.pending
            offered = call.screen_offer
            for presentation in (
                pending.presentation if pending and pending.source[0] == scope.audio_epoch else None,
                offered[1] if offered and offered[0] == scope else None,
            ):
                if (presentation and presentation.revision == revision and
                        presentation.binding.get("confirmation_request_id") == confirmation_id and
                        presentation.binding.get("summary_hash") == confirmation["summary_hash"]):
                    return None
            reply = self._booking_question({"context_revision": revision}, confirmation)
            assert reply.presentation is not None
            call.screen_offer = (scope, reply.presentation)
            return reply

    def discard_screen_booking_offer(self, scope: VoiceScope, presentation: Presentation | None) -> None:
        """Release an exact readback that the host could not schedule."""
        if presentation is None or (call := self._calls.get(scope.call_id)) is None:
            return
        with call.lock:
            offered = call.screen_offer
            if offered and offered[0] == scope and offered[1] is presentation:
                call.screen_offer = None

    def screen_booking_playback_finished(
        self, scope: VoiceScope, response_id: UUID, presentation: Presentation | None,
    ) -> bool:
        """Arm consent after the host drains the exact current screen readback."""
        if presentation is None or (call := self._calls.get(scope.call_id)) is None:
            return False
        with call.lock:
            offered = call.screen_offer
            if (call.closed or offered is None or offered[0] != scope or offered[1] is not presentation
                    or call.slot_blocks_screen(presentation.revision, presentation.binding["confirmation_request_id"])):
                return False
            call.screen_offer = None
            try:
                receipt = self._backend.present(scope, response_id, presentation)
            except GsmError:
                return False
            call.optional_question = None
            if (call.epoch, call.revision) != (scope.audio_epoch, presentation.revision):
                call.selected.clear()
                call.booking_retries = None
            call.epoch, call.revision = scope.audio_epoch, presentation.revision
            call.intent, call.preferred_vehicle = "BOOK", None
            call.clarification, call.clarification_count = None, 0
            call.slot_question = None
            call.pending = _Pending((scope.audio_epoch, None), presentation, receipt)
            return True

    def discard_playback(self, call_id: UUID, *, preserve_context: bool = False) -> None:
        """Invalidate playback proofs, optionally retaining the question for interpretation."""
        if (call := self._calls.get(call_id)) is not None:
            with call.lock:
                call.screen_offer = None
                if preserve_context and (pending := call.pending) is not None:
                    # Drop the originating turn and every receipt. A late ACK for
                    # the interrupted audio cannot reactivate this presentation.
                    call.pending = _Pending((pending.source[0], None), pending.presentation)
                else:
                    call.pending = None
                    call.invalidate_slot_proposal("playback_discarded")

    def close(self, call_id: UUID, *, reconnect_customer_id: UUID | None = None) -> None:
        """Release socket dialogue state, retaining an unresolved key for a possible reconnect."""
        with self._guard:
            if (call := self._calls.pop(call_id, None)) is not None:
                with call.lock:
                    if reconnect_customer_id is not None and call.unresolved_booking_key:
                        self._disconnected_bookings[(call_id, reconnect_customer_id)] = call.unresolved_booking_key
                        if len(self._disconnected_bookings) > self._RECONNECT_BOOKING_LIMIT:
                            self._disconnected_bookings.popitem(last=False)
                    call.closed = True
                    call.pending = None
                    call.screen_offer = None
                    call.slot_question = None

    @staticmethod
    def _read_call(state: _State):
        snapshot = state["tool"]("read_call", {})
        if snapshot["status"] != "ACTIVE" or snapshot["audio_epoch"] != state["turn"].audio_epoch:
            raise GsmError(409, "CALL_NOT_ACTIVE", "Voice turn is stale.")
        state["call"].refresh(snapshot)
        return {"snapshot": state["call"].addresses_for_dialogue(snapshot)}

    def _judge_booking_addresses(self, snapshot) -> bool:
        return self._address_lookup is not None and snapshot.get("voice_mode") == "LIVE"

    @staticmethod
    def _offer_address(state, slot, query, address, companion=None, *, booking_for=None, lookup_miss=False, mode="BOOK", lookup_match=False):
        snapshot, call = state["snapshot"], state["call"]
        previous = state.get("address_proposal")
        rider = booking_for or (previous.booking_for if previous else None)
        if address and call.declined_places.get((mode, slot)) == _place_key(address):
            address = None
        if mode == "BOOK":
            call.block_unchanged_offer(snapshot)
        call.address_proposal, reply = new_proposal(
            slot, query, address, state["turn"], snapshot["context_revision"], companion,
            booking_for=rider, lookup_miss=lookup_miss, mode=mode, lookup_match=lookup_match,
        )
        return reply

    @staticmethod
    def _played_address_proposal(call, proposal):
        pending = call.pending
        return bool(proposal.address and pending and pending.list_response_id
                    and pending.presentation is proposal.presentation)

    @staticmethod
    def _accept_address_proposal(turn, proposal):
        fields = {proposal.role: (proposal.address["display_address"], [proposal.address])}
        if proposal.companion:
            role, query, addresses = proposal.companion
            fields[role] = (query, addresses)
        updates = dict.fromkeys(("pickup", "dropoff"), AddressUpdate("KEEP", None, None, None, None))
        for role, (query, _) in fields.items():
            updates[role] = AddressUpdate("SET", query, None, None, turn.transcript)
        return {
            "route_updates": RouteUpdates(**updates),
            "verified_addresses": {role: pair[1] for role, pair in fields.items()},
            "decision": {"intent": proposal.mode, "action": "CONTINUE", "booking_for": proposal.booking_for,
                         **{role: pair[0] for role, pair in fields.items()}},
            "meaning": BookingMeaning(BookingConsent("NONE", None, None), VehicleUpdate("KEEP", None, None, None),
                                      turn.transcript),
        }

    def _address_response(self, state):
        """Consume a proposal only within its authenticated call and played response."""
        turn, snapshot, call = state["turn"], state["snapshot"], state["call"]
        proposal, call.address_proposal = call.address_proposal, None
        if proposal is None or call.unresolved_booking_key or not self._judge_booking_addresses(snapshot):
            return {}
        words = _proposal_words(turn.transcript)
        if proposal.mode != call.intent or not proposal.current(turn, snapshot):
            return {"reply": VoiceReply(_EXPIRED)} if words in _CHOOSE else {}
        detail_response = venue_detail_response(turn.transcript)
        if proposal.address and detail_response == "unknown":
            call.address_proposal = proposal
            reply = proposal.reply()
            return {"reply": replace(reply, text=reply.text + " Bác cũng có thể nói “gặp tổng đài viên” nhé.")}
        if not proposal.address and (detail_response or _normalized_name(turn.transcript) == "dung vi tri hien tai"):
            call.address_proposal = proposal
            help_text = venue_help(proposal.mode, proposal.role, proposal.booking_for or snapshot["state_snapshot"]["booking_for"])
            return {"reply": VoiceReply(f"Em chưa xác định được {proposal.query}. " + help_text)}
        heard = self._played_address_proposal(call, proposal)
        if (heard and _asks_about_proposal(turn.transcript)) or (proposal.address and words and _normalized_name(words) in {
            "doc lai", "nhac lai", "noi lai",
        }):
            call.address_proposal = proposal
            return {"reply": proposal.reply()}
        if heard and words is None:
            call.address_proposal = proposal
            return {"reply": VoiceReply("Nếu muốn dùng địa điểm em vừa đọc, bác nói “chọn điểm này” giúp em nhé.",
                                        proposal.presentation)}
        if heard and words in _CHOOSE:
            return self._accept_address_proposal(turn, proposal)
        if words is not None and words not in _CHOOSE | _DECLINE and detail_response != "declined":
            return {"address_proposal": proposal}
        declined = words in _DECLINE or detail_response == "declined"
        if declined and proposal.address:
            call.declined_places[(proposal.mode, proposal.role)] = _place_key(proposal.address)
        return {"reply": self._offer_address(state, proposal.role, proposal.query, None if declined else proposal.address,
                                             proposal.companion, booking_for=proposal.booking_for, mode=proposal.mode,
                                             lookup_match=proposal.lookup_match and not declined)}

    def _check_airport_terminal(self, state, airport, updates, decision, meaning, offer):
        slot = airport["role"] if airport else None
        if not slot or offer or state["call"].slot_question or state["call"].unresolved_booking_key or (
            state["call"].booking_stopped or state["snapshot"]["state_snapshot"]["current_booking_id"]
        ):
            return VoiceReply("Bác cho em xin tên sân bay và nhà ga bác muốn kiểm tra nhé.")
        other = "dropoff" if slot == "pickup" else "pickup"
        update = getattr(updates, slot)
        if (decision.get("intent") != "CONTINUE" or decision.get("action") != "CONTINUE" or decision.get("booking_for")
                or not meaning or meaning.consent.act != "NONE" or meaning.vehicle.operation != "KEEP"
                or meaning.context_edit_evidence or update.operation != "CHECK" or getattr(updates, other).operation != "KEEP"
                or other in explicit_address_restatement(state["turn"].transcript)
                or not (number := _airport_terminal_number(update.query))):
            return VoiceReply("Bác muốn em kiểm tra nhà ga nào ạ?", clarification=slot)
        venue = airport["venue"]
        if not _airport_check_uses_current_venue(state["turn"].transcript, update.query, venue):
            return VoiceReply("Bác cho em xin tên sân bay và nhà ga bác muốn kiểm tra nhé.", clarification=slot)
        query = f"Nhà ga T{number} {venue}"
        role = "Đón" if slot == "pickup" else "Trả khách"
        exact, _ = self._address_lookup(f"{role} tại {query}.", slot, query)
        matches = _exact_airport_terminal(exact, venue, number)
        if len(matches) == 1:
            return self._offer_address(state, slot, query, matches[0], mode=state["call"].intent, lookup_match=True)
        message = (f"Em tìm thấy nhiều điểm tại nhà ga T{number}. " if matches
                   else f"Em chưa xác minh được nhà ga T{number} trên bản đồ. ")
        return VoiceReply(message + "Bác cho em xin tên sảnh hoặc điểm hẹn cụ thể nhé.", clarification=slot)

    def _can_recover_candidate_menu(self, state, offer):
        call, snapshot = state["call"], state["snapshot"]
        route = snapshot["state_snapshot"]
        return (call.intent == "BOOK" and self._judge_booking_addresses(snapshot)
                and not (offer or call.slot_question or call.unresolved_booking_key or call.booking_stopped
                         or route["current_booking_id"] or route["current_confirmation_request_id"]))

    def _menu_recovery_reply(self, state, dialogue, previous, offer):
        if not self._can_recover_candidate_menu(state, offer):
            return None
        turn, snapshot, call = state["turn"], state["snapshot"], state["call"]
        if previous:
            if previous.rejected_menu_places is None:
                return None
            call.address_proposal = previous
            return VoiceReply(
                "Bác có thể cho em một mốc dễ nhận ra, như tên cổng hoặc tòa nhà gần đó.",
                clarification=previous.role,
            )

        slot = _address_clarification(dialogue, call)
        offered = _active_list(dialogue, call, slot)
        if not offered:
            return None
        remembered = call.list_searches.get(("BOOK", slot))
        query = remembered[1] if remembered and remembered[0] == offered.set_identity else ""
        # Only an explicit rejection starts recovery from a played menu.
        draft = snapshot["state_snapshot"]["route"].get(slot)
        candidates = _candidate_sets(dialogue)[slot]
        played_ids = {choice.candidate_id for choice in offered.choices}
        rejected = [item for item in candidates if item["candidate_id"] in played_ids
                    and item["candidate_id"] != call.selected.get(slot) and (not draft or item.get("address") != draft)]
        call.superseded_candidates.setdefault(slot, set()).update(item["candidate_id"] for item in rejected)
        rejected_places = frozenset(
            _place_key(address) for item in rejected if (address := item.get("address"))
            and address.get("display_address")
        )
        call.address_proposal, _ = new_proposal(
            slot, query, None, turn, snapshot["context_revision"], rejected_menu_places=rejected_places,
        )
        point = "đón" if slot == "pickup" else "đến"
        return VoiceReply(f"Bác muốn tìm điểm {point} ở đường hoặc địa danh nào khác ạ?", clarification=slot)

    def _search_address(self, state, dialogue, updates, decision, meaning, offer, previous):
        """Look up an alternative without committing the current draft."""
        turn, snapshot, call = state["turn"], state["snapshot"], state["call"]
        # A validated search names its target role. A menu or unresolved query
        # provides an anchor for refinement, not permission to search.
        slot = "pickup" if updates.pickup.operation == "SEARCH" else "dropoff"
        update = getattr(updates, slot)
        other = "dropoff" if slot == "pickup" else "pickup"
        if previous:
            call.address_proposal = previous
        if (not self._can_recover_candidate_menu(state, offer)
                or (decision.get("intent"), decision.get("action")) != ("CONTINUE", "CONTINUE")
                or decision.get("dialogue_control") != "CONTINUE"
                or decision.get("booking_for") or decision.get("booking_code")
                or not meaning or meaning.consent.act != "NONE" or meaning.vehicle.operation != "KEEP"
                or meaning.context_edit_evidence or update.operation != "SEARCH"
                or getattr(updates, other).operation != "KEEP"):
            return VoiceReply("Bác nói rõ thêm địa điểm muốn tìm giúp em nhé.",
                              clarification=_address_clarification(dialogue, call))

        query, transcript, anchor = update.query, turn.transcript, None
        unresolved = previous if previous and previous.role == slot and not previous.address else None
        rejected = unresolved.rejected_menu_places if unresolved else None
        if update.resolution == "REFINE":
            context_only = bool(call.pending and call.pending.context_only)
            offered = _active_list(dialogue, call, slot, require_playback=not context_only)
            remembered = call.list_searches.get(("BOOK", slot))
            if unresolved:
                anchor = unresolved.query
            elif offered and remembered and remembered[0] == offered.set_identity:
                anchor = remembered[1]
            if not anchor:
                return VoiceReply("Bác cho em xin tên hoặc địa chỉ đầy đủ của địa điểm muốn tìm nhé.",
                                  clarification=slot)
            query = f"{anchor}, {query}"
            if len(query) > 500:
                return VoiceReply("Bác cho em xin tên địa điểm ngắn gọn hơn nhé.", clarification=slot)
            transcript = f"{anchor}. {transcript}"

        call.address_proposal, _ = new_proposal(
            slot, query, None, turn, snapshot["context_revision"],
            rejected_menu_places=rejected,
        )
        exact, _ = self._address_lookup(transcript, slot, query)
        matches = distinct_verified_places(exact)
        if anchor:
            # A geography-only result cannot substitute for the named place being refined.
            venue = _normalized_name(anchor.partition(",")[0])
            matches = [address for address in matches if venue and (
                _normalized_name(address["display_address"].partition(",")[0]) + " "
            ).startswith(venue + " ") and (rejected is None or _place_key(address) not in rejected)]
        if len(matches) != 1:
            lead = ("Em tìm được nhiều địa điểm." if matches else
                    f"Em chưa xác minh được địa điểm theo {query}.")
            return VoiceReply(lead + " Bác cho em xin tên đường hoặc một mốc gần đó nhé.", clarification=slot)
        current = self._quote_snapshot(turn, state["tool"], call, snapshot["context_revision"])
        if current["state_snapshot"]["current_confirmation_request_id"]:
            raise GsmError(409, "CONTEXT_CHANGED", "An offer started during address search.", "RESYNC")
        call.address_proposal, reply = new_proposal(
            slot, query, matches[0], turn, snapshot["context_revision"], lookup_match=True,
        )
        return reply

    def _semantic_menu_proposal(self, turn, snapshot, call, updates, decision, meaning, offer):
        slot = _address_clarification(snapshot, call)
        context_only = bool(self._structured_dialogue and call.pending and call.pending.context_only)
        offered = _active_list(snapshot, call, slot, require_playback=not context_only)
        if (not offered or offer or call.slot_question or call.unresolved_booking_key or call.booking_stopped
                or snapshot["state_snapshot"]["current_booking_id"] or not meaning
                or decision.get("intent") != "CONTINUE" or decision.get("action") != "CONTINUE"
                or decision.get("booking_for") or meaning.consent.act != "NONE"
                or meaning.vehicle.operation != "KEEP" or meaning.context_edit_evidence):
            return None
        other = "dropoff" if slot == "pickup" else "pickup"
        update = getattr(updates, slot)
        if update.operation != "SELECT" or getattr(updates, other).operation != "KEEP":
            return None
        if self._structured_dialogue:
            resolved = _bind_structured_choice(update, offered)
            if resolved:
                # An interrupted menu is context only. A new scoped question
                # must be played before the choice can be committed.
                if context_only:
                    return self._candidate_question(snapshot, slot, offered, resolved[1])
            elif not context_only:
                role = "điểm đón" if slot == "pickup" else "điểm đến"
                return VoiceReply(f"Bác nói rõ tên hoặc số của {role} muốn chọn giúp em nhé.",
                                  call.pending.presentation, clarification=slot)
            return None

        hint = update.menu_number
        if (not hint or hint > len(offered.choices)
                or other in explicit_address_restatement(turn.transcript)
                or search(r"[?？…]|\b(?:không|đừng|hình như|có lẽ|nếu)\b", turn.transcript.casefold())):
            return None
        spoken = _normalized_name(turn.transcript)
        spoken_tail = ()
        if update.number is not None:
            # A spoken ordinal plus a name is only a proposal when Interpret's number and menu hint agree with it.
            ordinal = fullmatch(_CHOICE_PREFIX + _ORDINAL + r"(?: (.+))?", spoken)
            if not ordinal or not (ordinal[2] and update.name):
                return None
            term = ordinal[1]
            number = int(term) if term.isdecimal() else {"mot": 1, "hai": 2, "ba": 3}[term]
            head = spoken[:len(spoken) - len(ordinal[2])].split()
            if not ({"so", "thu"} & set(head)) or not update.number == number == hint:
                return None
            spoken = ordinal[2]
            if (route_consent_veto(turn.transcript, booking_for=snapshot["state_snapshot"]["booking_for"])
                    or {"hay", "hoac"} & set(spoken.split())):
                return None
            spoken_tail = (spoken,)
        elif search(r"\b(?:so|thu) (?:[123]|mot|hai|ba)\b", spoken):
            return None
        choice = offered.choices[hint - 1]
        if spoken_tail:
            # The whole spoken tail must be the model's name and an ordered abbreviation of the chosen label.
            label_words = iter(_normalized_name(choice.label).split())
            if spoken != _normalized_name(update.name) or not all(word in label_words for word in spoken.split()):
                return None
        candidates = _candidate_sets(snapshot)[slot]
        if _resolve_spoken_choice(turn.transcript, update, getattr(updates, other), offered, candidates):
            return None
        for name in (turn.transcript, update.name, *spoken_tail):
            known = _matching_candidate_ids(name, candidates) if name else []
            if known and known != [choice.candidate_id]:
                return None
        label = _normalized_name(choice.label)
        patterns = (_TERMINAL_CODE, r"\b(?:cong chinh|khuon vien|(?:cot|cua|cong) [a-z]\b)", r"\b\d+[a-z]?\b")
        for pattern in patterns:
            source, destination = spoken, label
            if pattern == patterns[-1]:
                source, destination = sub(_TERMINAL_CODE, "", source), sub(_TERMINAL_CODE, "", destination)
            if set(findall(pattern, source)) - set(findall(pattern, destination)):
                return None
        gate = access_point(turn.transcript)
        candidate_gate = access_point(choice.label)
        if gate and (not candidate_gate or gate[0] != candidate_gate[0]):
            return None
        return self._candidate_question(snapshot, slot, offered, choice)

    @staticmethod
    def _candidate_question(snapshot, slot, offered, choice):
        role = "đón ở" if slot == "pickup" else "đến"
        if spoken_address.active():
            siblings = _candidate_sets(snapshot)[slot]
            item = next((item for item in siblings if item["candidate_id"] == choice.candidate_id), None)
            if item:
                _note_spoken_choice(item, choice.spoken_label, siblings)
        question = f"Bác muốn {role} {choice.spoken_label}, đúng không ạ?"
        scoped = replace(offered, list_id=uuid4(), choices=(choice,))
        return VoiceReply(question, _SemanticAddressQuestion(snapshot["context_revision"], {"purpose": "GENERAL_PLACE"},
                                                 question=question, candidate_list=scoped), clarification=slot)

    def _structured_control(self, state, decision, updates, meaning, recovery, quote, offer):
        control = decision.get("dialogue_control")
        if control in (None, "CONTINUE") or updates is None or meaning is None:
            return None
        turn, snapshot, call = state["turn"], state["snapshot"], state["call"]
        if call.unresolved_booking_key or meaning.consent.act != "NONE":
            return None
        if control in {"STOP", "RESTART", "REJECT_PROPOSAL"} and (
            normalize("NFC", decision["evidence"]).strip().casefold()
            != normalize("NFC", turn.transcript).strip().casefold()
        ):
            return {"reply": VoiceReply("Bác nói rõ thêm giúp em bác muốn thay đổi gì nhé.")}
        route = snapshot["state_snapshot"]
        edits = (updates.pickup, updates.dropoff)
        if control == "RESTART" and decision.get("intent") == "BOOK" and decision.get("action") == "CONTINUE":
            if route["current_booking_id"]:
                return {"reply": VoiceReply(_BOOKED_REPLY)}
            if meaning.context_edit_evidence or decision.get("booking_code") or any(
                update.operation != "KEEP" and not (update.operation == "SET" and update.resolution == "REPLACE")
                for update in edits
            ):
                return {"reply": VoiceReply("Bác nói rõ giúp em điểm đón và điểm đến cho yêu cầu mới nhé.")}
            try:
                revision = self._backend.reset_draft(turn, snapshot["context_revision"])
            except GsmError as error:
                if error.data["code"] == "BOOKING_ALREADY_CREATED":
                    return {"reply": VoiceReply(_BOOKED_REPLY)}
                raise
            call.reset_draft_dialogue()
            return {"snapshot": self._quote_snapshot(turn, state["tool"], call, revision)}
        if (decision.get("intent"), decision.get("action")) != ("CONTINUE", "CONTINUE") or (
            any(update.operation != "KEEP" for update in edits) or meaning.vehicle.operation != "KEEP"
            or meaning.context_edit_evidence or decision.get("booking_for") or decision.get("booking_code")
        ):
            return None
        if control == "PAUSE":
            return {"reply": VoiceReply("Dạ, em chờ bác. Khi nào muốn tiếp tục, bác cho em biết nhé.")}
        if control == "STOP" and not route["current_booking_id"]:
            return {"reply": self._stop_request(turn, snapshot, call, offer, abandon_draft=True)}
        if control == "REJECT_PROPOSAL" and (proposal := recovery.get("address_proposal")) and proposal.address:
            if not self._played_address_proposal(call, proposal):
                call.address_proposal = proposal
                return {"reply": proposal.reply()}
            call.declined_places[(proposal.mode, proposal.role)] = _place_key(proposal.address)
            return {"reply": self._offer_address(
                {**state, **recovery}, proposal.role, proposal.query, None, proposal.companion, mode=proposal.mode,
            )}
        if control == "REJECT_PROPOSAL":
            if reply := self._menu_recovery_reply(state, snapshot, recovery.get("address_proposal"), offer):
                return {"reply": reply}
        if target := {
            "REPEAT_ROUTE": "tuyen", "REPEAT_PICKUP": "diem don", "REPEAT_DROPOFF": "diem den",
            "REPEAT_FARE": "gia",
        }.get(control):
            if proposal := recovery.get("address_proposal"):
                call.address_proposal = proposal
                return {"reply": proposal.reply()}
            if reply := self._repeat_detail(target, snapshot, call, quote, offer):
                return {"reply": reply}
        return None

    def _interpret_turn(self, state: _State):
        turn, snapshot, call = state["turn"], state["snapshot"], state["call"]
        recalled = call.recalled_candidate
        if not self._structured_dialogue:
            call.recalled_candidate = None
        pending_purpose = call.pending.presentation.binding["purpose"] if call.pending else None
        handoff = (not self._structured_dialogue and not call.unresolved_booking_key and _explicit_operator_request(turn.transcript)
                   and (call.address_proposal or pending_purpose == "GENERAL_PLACE"))
        decline_optional = (not self._structured_dialogue and not handoff and call.optional_question and not call.unresolved_booking_key
                            and _declines_optional_question(turn.transcript))
        quote_id = snapshot["state_snapshot"]["current_quote_id"]
        quote = current_quote = offer = None
        # A pending booking still needs the normal stale-quote cleanup.
        if not (handoff or decline_optional) or pending_purpose == "BOOKING":
            quote = self._backend.quote(turn, quote_id) if quote_id else None
            current_quote = quote if call.usable_quote(quote) else None
            if quote is not None and current_quote is None and pending_purpose == "BOOKING":
                call.pending = None
            offer = self._current_offer(turn, call, snapshot, current_quote)
        dialogue = call.fare.snapshot(snapshot) if call.fare else snapshot
        if self._structured_dialogue:
            proposal = call.address_proposal
            recovery = {"address_proposal": proposal} if (
                proposal and proposal.mode == call.intent and proposal.current(turn, snapshot)
            ) else {}
        else:
            if handoff:
                return {"quote": quote, "offer": offer, "decision": {"intent": "HANDOFF", "action": "CONTINUE"},
                        "meaning": None, "interpretation_rejected": False}
            if decline_optional:
                return {"quote": quote, "offer": offer, "decision": {}, "meaning": None, "interpretation_rejected": False,
                        "reply": VoiceReply("Dạ, khi cần em hỗ trợ tiếp, bác cứ cho em biết nhé.")}
            if (not call.unresolved_booking_key and not snapshot["state_snapshot"]["current_booking_id"]
                    and booking_offer_declined(turn.transcript, heard_offer=False)):
                return {"quote": quote, "offer": offer, "decision": {}, "interpretation_rejected": False, "meaning": None,
                        "reply": self._stop_request(turn, snapshot, call, offer)}
            can_pause = not quote_id or current_quote and (offer or call.offered_quote_id == quote_id)
            if can_pause and not call.unresolved_booking_key and not snapshot["state_snapshot"]["current_booking_id"] and fullmatch(
                r"(?:(?:dạ|vâng),? )?(?:khoan(?: đặt(?: xe)?| đã)?|(?:chờ|đợi) (?:tôi|mình)(?: một chút)?)"
                r"(?: ạ)?[.!]?", turn.transcript.casefold().strip()
            ):
                return {"quote": quote, "offer": offer, "decision": {}, "meaning": None, "interpretation_rejected": False,
                        "reply": VoiceReply("Dạ, em chờ bác. Khi nào muốn tiếp tục, bác cho em biết nhé.")}
            if (not call.unresolved_booking_key and not call.booking_stopped and not snapshot["state_snapshot"]["current_booking_id"]
                    and (call.rejected_route or call.rejected_route_revision is not None) and fullmatch(r"(?:à không,? |(?:tôi|bác) nhầm,? )?(?:tuyến (?:đó|này)|cả hai điểm) "
                                  r"đúng(?: rồi)?(?: ạ)?[.!]?", turn.transcript.casefold().strip())):
                call.rejected_route = call.rejected_route_revision = call.slot_question = None
                return {"quote": quote, "offer": offer, "decision": {}, "meaning": None, "interpretation_rejected": False,
                        "reply": self._route_question(snapshot, call)}
            repeat = _repeat_target(turn.transcript)
            if not (offer or call.slot_question or call.unresolved_booking_key or call.booking_stopped):
                pending = call.pending
                if (call.intent == "BOOK" and not quote_id and not call.address_proposal and pending and pending.receipt
                        and pending.presentation.binding["purpose"] == "ROUTE" and not call.rejected_route
                        and not snapshot["state_snapshot"]["current_booking_id"] and not snapshot["state_snapshot"]["route"]["confirmed"]
                        and _requests_current_route_again(turn.transcript)):
                    reply = self._route_question(snapshot, call)
                    if reply.presentation == pending.presentation:
                        return {"quote": quote, "offer": None, "meaning": None, "decision": {},
                                "interpretation_rejected": False, "reply": reply}
                if answer := _general_place_answer(turn.transcript, dialogue, call, repeat):
                    return {"quote": quote, "offer": offer, "meaning": None, "interpretation_rejected": False,
                            "decision": {}, **answer}
            if (repeat and not call.unresolved_booking_key and not call.slot_question and not call.address_proposal
                    and not call.booking_stopped):
                replay = self._repeat_detail(repeat, snapshot, call, current_quote, offer)
                if replay:
                    return {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                            "interpretation_rejected": False, "reply": replay}
            recovery = self._address_response(state)
            if "reply" in recovery or "verified_addresses" in recovery:
                return {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                        "interpretation_rejected": False, **recovery}
            if (offer and not recovery and call.intent == "BOOK" and not call.unresolved_booking_key
                    and self._has_booking_playback(turn, snapshot, call.pending, offer.confirmation)):
                preference = fullmatch(r"(?:(?:tôi|mình) )?muốn đi (ô tô|xe máy)(?: nhé| ạ)?[.!]?",
                                       normalize("NFC", turn.transcript).strip().casefold())
                if preference and offer.option:
                    category = "CAR" if preference[1] == "ô tô" else "MOTORBIKE"
                    vehicle = VehicleUpdate("SET", category, None, turn.transcript)
                    if category != offer.option["vehicle_category"] and _unique_option(current_quote, vehicle):
                        return {"quote": quote, "offer": offer, "interpretation_rejected": False,
                                "decision": {"intent": "CONTINUE", "action": "CONTINUE"},
                                "meaning": BookingMeaning(BookingConsent("NONE", None, None), vehicle, None)}
            if offer is None and not call.unresolved_booking_key:
                slot = _address_clarification(dialogue, call)
                listed = _active_list(dialogue, call, slot)
                deictic = fullmatch(r"(?:dạ,? )?(?:lấy|chọn) chỗ đó(?: nhé| ạ)?([.!?？]?)",
                                    turn.transcript.casefold().strip())
                if deictic:
                    if (listed and deictic[1] not in {"?", "？"} and recalled
                            and any(item.candidate_id == recalled for item in listed.choices)):
                        return {"quote": quote, "offer": None, "meaning": None, "interpretation_rejected": False,
                                "decision": {"intent": "CONTINUE"}, "recalled_candidate": recalled}
                    return {"quote": quote, "offer": None, "meaning": None, "interpretation_rejected": False,
                            "decision": {}, "reply": (_recall_candidate_list(turn.transcript, dialogue, call, interpreted=True)
                                                      or VoiceReply("Bác cho em xin lại tên hoặc số của điểm bác muốn chọn nhé.",
                                                                    clarification=slot))}
                if listed and not recovery and not call.slot_question and not call.booking_stopped:
                    selection = _explicit_played_choice(turn.transcript, listed, _candidate_sets(dialogue)[slot])
                    if selection:
                        return {"quote": quote, "offer": None, "meaning": None, "interpretation_rejected": False,
                                "decision": {"intent": "CONTINUE", "action": "CONTINUE"}, "route_updates": selection}
                replay = _recall_candidate_list(turn.transcript, dialogue, call)
                if replay:
                    return {"quote": quote, "offer": None, "decision": {}, "meaning": None,
                            "interpretation_rejected": False, "reply": replay}
        context = _read_only_context(dialogue, call,
                                     current_quote if call.intent != "FARE" and not call.slot_question else None,
                                     offer if call.intent != "FARE" else None,
                                     requote=quote is not None and current_quote is None,
                                     structured=self._structured_dialogue)
        previous = None
        if self._structured_dialogue:
            route = dialogue["state_snapshot"]["route"]
            context.update(
                structured_dialogue=True,
                recent_turns=list(call.recent_turns),
                established={role: (route.get(role) or {}).get("display_address")
                             for role in ("pickup", "dropoff")},
                route_confirmed=route["confirmed"],
                missing_roles=[role for role in ("pickup", "dropoff")
                               if not route.get(role) or role in call.unresolved],
            )
        if previous := recovery.get("address_proposal"):
            context["clarification"] = previous.role
            if previous.address:
                context["waiting_for"] = "ADDRESS_PROPOSAL"
                context["question"] = previous.reply().text
                context["address_proposal"] = {
                    "role": previous.role,
                    "label": previous.address["display_address"],
                    "played": self._played_address_proposal(call, previous),
                }
            else:
                context.update(waiting_for="ADDRESS_DETAIL", question=previous.reply().text,
                               address_detail={"role": previous.role, "query": previous.query,
                                               "last_detail": previous.last_detail})
                if previous.rejected_menu_places is not None:
                    context["address_detail"]["menu_recovery"] = True
        airport = _airport_context(dialogue, call) if self._judge_booking_addresses(snapshot) and offer is None else None
        if airport:
            context["airport_context"] = airport
        general = None
        pending = call.pending
        if not previous and pending and pending.presentation.binding["purpose"] == "GENERAL_PLACE":
            slot = pending.presentation.candidate_list.slot
            general = _active_list(dialogue, call, slot, general=True, require_playback=False)
            if general:
                context.update(waiting_for="ADDRESS_PROPOSAL", clarification=slot,
                               address_proposal={"role": slot, "label": general.choices[0].label,
                                                 "played": pending.list_response_id is not None})
        if recalled and (menu := _active_list(dialogue, call, context["clarification"])):
            context["recalled_choice"] = next((choice.label for choice in menu.choices if choice.candidate_id == recalled), None)
        booking_for = context["booking_for"] if context["booking_for"] in ("SELF", "OTHER") else "ABSENT"
        preferred_vehicle = call.preferred_vehicle if call.preferred_vehicle in ("CAR", "MOTORBIKE") else "ABSENT"
        detail("graph.state_detail", intent=call.intent, booking_for=booking_for,
               waiting_for=context["waiting_for"] or "ABSENT", clarification=context["clarification"] or "ABSENT",
               preferred_vehicle=preferred_vehicle, route_confirmed=bool(snapshot["state_snapshot"]["route"]["confirmed"]),
               offered_count=len(context["candidate_choices"]))
        local_recovery = not self._structured_dialogue and (offer is None or call.intent == "FARE")
        number = _explicit_numbered_choice(turn.transcript, context["candidate_choices"]) if local_recovery else None
        retry = _retry_address(turn.transcript, dialogue, call) if local_recovery else None
        focused = context["clarification"]
        named_choice = False
        if local_recovery and focused in {"pickup", "dropoff"} and (listed := _active_list(dialogue, call, focused)):
            ids = _matching_candidate_ids(turn.transcript, _candidate_sets(dialogue)[focused])
            named_choice = len(ids) == 1 and any(choice.candidate_id == ids[0] for choice in listed.choices)
        try:
            raw = self._interpret(turn.transcript, context)
        except GsmError as error:
            if error.data["code"] != INTERPRETATION_UNAVAILABLE:
                raise
            if _explicit_operator_request(turn.transcript):
                return {"quote": quote, "offer": offer, "meaning": None, "interpretation_rejected": False,
                        "decision": {"intent": "HANDOFF", "action": "CONTINUE"}}
            if self._structured_dialogue:
                if not call.unresolved_booking_key:
                    raise
            elif general:
                return {"quote": quote, "offer": offer, "meaning": None, "interpretation_rejected": False,
                        "decision": {}, "reply": VoiceReply(context["question"], pending.presentation,
                                                            clarification=general.slot)}
            elif previous and previous.address and retry is None:
                current = previous.current(turn, snapshot)
                if current:
                    call.address_proposal = previous
                return {"quote": quote, "offer": offer, "meaning": None, "interpretation_rejected": False,
                        "decision": {}, "reply": previous.reply() if current else VoiceReply(_EXPIRED)}
            elif offer is None and retry is None and number is None and not named_choice and not call.unresolved_booking_key:
                if (focused not in {"pickup", "dropoff"} and not (current_quote and call.offered_quote_id == quote_id)
                        and not (call.fare and call.fare.estimate_given)):
                    raise
                return {"quote": quote, "offer": None, "meaning": None, "interpretation_rejected": False,
                        "decision": {"intent": "CONTINUE", "action": "UNCLEAR"}, "route_updates": None}
            instant("graph.reply.interpretation_unavailable")
            raw = None
        else:
            if self._structured_dialogue:
                call.address_proposal = None
                call.recalled_candidate = None
        if self._structured_dialogue and isinstance(raw, dict) and raw.get("action") == "SELECT":
            updates = decode_route_updates(raw, turn.transcript, judged=True, structured=True)
            if updates:
                operations = {updates.pickup.operation, updates.dropoff.operation}
                vehicle = decode_vehicle_update(raw.get("vehicle_update"), turn.transcript)
                selecting_vehicle = (operations == {"KEEP"} and raw.get("intent") in ("CONTINUE", "BOOK")
                                     and vehicle and vehicle.operation in {"SET", "UNCLEAR"})
                if "SELECT" in operations or selecting_vehicle:
                    raw = {**raw, "action": "CONTINUE"}
        if recording_address_diagnostics() and focused and context["candidate_choices"]:
            if offered := _active_list(dialogue, call, focused):
                raw_updates = raw.get("route_updates") if isinstance(raw, dict) else None
                candidate_selection_input(
                    focused, offered.list_id, raw_updates.get(focused) if isinstance(raw_updates, dict) else None,
                )
        decision = _validate_decision(raw, turn.transcript)
        meaning = decode_booking_meaning(raw, turn.transcript)
        recovering_menu = previous is not None and previous.rejected_menu_places is not None
        if (recovering_menu and self._structured_dialogue and decision is raw and decision.get("intent") == "CONTINUE"
                and meaning and meaning.consent.act == "NONE" and meaning.vehicle.operation == "KEEP"
                and not meaning.context_edit_evidence and not decision.get("booking_for") and not decision.get("booking_code")
                and decision.get("dialogue_control") == "CONTINUE"):
            updates = decode_route_updates(raw, turn.transcript, judged=True, structured=True)
            slot = previous.role
            if updates and slot in {"pickup", "dropoff"}:
                update = getattr(updates, slot)
                other = getattr(updates, "pickup" if slot == "dropoff" else "dropoff")
                if other.operation == "KEEP" and update.operation in {"KEEP", "UNCLEAR", "SELECT"}:
                    reply = None
                    if (decision.get("action") == "RECALL_CHOICES"
                            and self._can_recover_candidate_menu(state, offer)
                            and _candidate_sets(dialogue)[slot]):
                        # Only a fresh spoken presentation can make remaining choices selectable again.
                        reply = self._route_question(dialogue, call)
                    if reply is None:
                        reply = self._menu_recovery_reply(state, dialogue, previous, offer)
                    if reply:
                        return {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                                "interpretation_rejected": False, "reply": reply}
        if decision.get("action") == "ACCEPT_ADDRESS_PROPOSAL" and decision.get("intent") != "HANDOFF":
            result = {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                      "interpretation_rejected": False}
            if not (previous and previous.address) and not general:
                return {**result, "decision": {"action": "UNCLEAR"}}
            if previous and not previous.current(turn, snapshot):
                return {**result, "reply": VoiceReply(_EXPIRED)}
            if previous:
                eligible = self._played_address_proposal(call, previous)
            else:
                eligible = pending.list_response_id is not None or (
                    self._structured_dialogue and native_route_session.get() is not None
                    and isinstance(pending.presentation, _SemanticAddressQuestion)
                    and offer is None and pending.source[1] != turn.turn_id
                )
            updates = decode_route_updates(raw, turn.transcript, judged=True, structured=self._structured_dialogue)
            if (eligible and decision.get("intent") == "CONTINUE"
                    and decision["evidence"] == turn.transcript and decision.get("booking_for") is None
                    and decision.get("booking_code") is None and decision.get("candidate_number") is None
                    and meaning and meaning.consent.act == "NONE" and meaning.vehicle.operation == "KEEP"
                    and meaning.context_edit_evidence is None and updates
                    and updates.pickup.operation == updates.dropoff.operation == "KEEP"):
                if previous:
                    return {**result, **self._accept_address_proposal(turn, previous)}
                return {**result, "decision": {"intent": "CONTINUE"},
                        "recalled_candidate": general.choices[0].candidate_id}
            if previous:
                call.address_proposal = previous
                return {**result, "reply": previous.reply()}
            return {**result, "reply": VoiceReply(context["question"], pending.presentation, clarification=general.slot)}
        if (previous and previous.address and previous.current(turn, snapshot)
                and decision.get("intent") in {None, "CONTINUE", "OTHER"}
                and decision.get("action") in {None, "UNCLEAR"}
                and retry is None and (meaning is None or meaning.vehicle.operation == "KEEP")
                and not decision.get("booking_for") and not (decision.get("pickup") or decision.get("dropoff"))):
            updates = decode_route_updates(raw, turn.transcript, judged=True, structured=self._structured_dialogue)
            if updates is None or all(update.operation in {"KEEP", "UNCLEAR"} for update in
                                      (updates.pickup, updates.dropoff)):
                call.address_proposal = previous
                return {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                        "interpretation_rejected": decision is not raw, "reply": previous.reply()}
        if decision.get("action") == "RECALL_CHOICES":
            if decision.get("intent") == "HANDOFF":
                return {"quote": quote, "offer": offer, "meaning": None, "interpretation_rejected": False,
                        "decision": {"intent": "HANDOFF", "action": "CONTINUE"}}
            replay = None
            if offer is None and not call.unresolved_booking_key:
                previous = recovery.get("address_proposal")
                if previous and previous.address and previous.current(turn, snapshot):
                    call.address_proposal = previous
                    replay = previous.reply()
                elif _mentions_choice_recall(turn.transcript):
                    replay = _recall_candidate_list(turn.transcript, dialogue, call, interpreted=True)
                elif focused in {"pickup", "dropoff"} and _active_list(dialogue, call, focused):
                    role = "điểm đón" if focused == "pickup" else "điểm đến"
                    replay = VoiceReply(f"Bác chọn {role} số mấy ạ?", call.pending.presentation, clarification=focused)
            return {"quote": quote, "offer": offer, "decision": {"intent": "CONTINUE", "action": "UNCLEAR"},
                    "meaning": None, "interpretation_rejected": False, "reply": replay}
        if named_choice and decision.get("intent") in {None, "OTHER", "CONTINUE"} and (
            decision.get("intent") == "OTHER" or decision.get("action") == "UNCLEAR"
        ):
            select = AddressUpdate("SELECT", None, None, turn.transcript, turn.transcript)
            keep = AddressUpdate("KEEP", None, None, None, None)
            updates = RouteUpdates(select, keep) if focused == "pickup" else RouteUpdates(keep, select)
            instant("graph.decision.local_address_name")
            return {"quote": quote, "offer": offer, "meaning": None, "interpretation_rejected": False,
                    "decision": {"intent": "CONTINUE", "action": "CONTINUE"}, "route_updates": updates}
        interpretation_rejected = isinstance(raw, dict) and decision is not raw
        route_state = {}
        search_requested = False
        if isinstance(raw, dict) and "route_updates" in raw:
            raw_updates = raw["route_updates"]
            search_requested = self._structured_dialogue and isinstance(raw_updates, dict) and any(
                isinstance(update, dict) and update.get("operation") == "SEARCH" for update in raw_updates.values()
            )
            use_judge = self._judge_booking_addresses(snapshot) and (
                raw.get("intent") == "BOOK" or (raw.get("intent") == "CONTINUE" and call.intent == "BOOK")
            )
            updates = (
                decode_route_updates(raw, turn.transcript, judged=use_judge, structured=self._structured_dialogue)
                if not interpretation_rejected else None
            )
            route_state["route_updates"] = updates
            decision = {key: value for key, value in decision.items()
                        if key not in {"pickup", "dropoff", "candidate_number", "route_updates"}}
            if updates is not None:
                for slot in ("pickup", "dropoff"):
                    update = getattr(updates, slot)
                    if update.operation == "SET":
                        decision[slot] = update.query
        if search_requested:
            result = {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                      "interpretation_rejected": False}
            if decision.get("intent") == "HANDOFF":
                return {**result, "decision": {"intent": "HANDOFF"}}
            if call.unresolved_booking_key:
                return result
            if updates := route_state.get("route_updates"):
                reply = self._search_address(state, dialogue, updates, decision, meaning, offer, previous)
            else:
                reply = VoiceReply("Bác nói rõ thêm địa điểm muốn tìm giúp em nhé.")
            return {**result, "reply": reply}
        if self._structured_dialogue and not interpretation_rejected:
            control = self._structured_control(state, decision, route_state.get("route_updates"), meaning,
                                               recovery, current_quote, offer)
            if control:
                if "reply" in control:
                    return {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                            "interpretation_rejected": False, **control}
                state = {**state, **control}
                route_state.update(control)
                dialogue = state["snapshot"]
                offer = quote = None
                recovery = {}
        if decision.get("intent") == "CONTINUE" and (updates := route_state.get("route_updates")):
            if "CHECK" in {updates.pickup.operation, updates.dropoff.operation}:
                reply = self._check_airport_terminal(state, airport, updates, decision, meaning, offer)
            else:
                reply = self._semantic_menu_proposal(turn, dialogue, call, updates, decision, meaning, offer)
            if reply:
                return {"quote": quote, "offer": offer, "decision": {}, "meaning": None,
                        "interpretation_rejected": False, "reply": reply}
        if interpretation_rejected and _explicit_operator_request(turn.transcript):
            decision = {"intent": "HANDOFF", "action": "CONTINUE", "evidence": turn.transcript}
            meaning = None
            instant("graph.decision.local_operator_request")
        elif _addresses_booking_offer(offer, meaning):
            # Track a competing legacy goal independently of fields it cannot authorize.
            goal = raw.get("intent")
            if goal == "HANDOFF" and decision.get("intent") != "HANDOFF":
                # An invalid handoff classification cannot enqueue support or authorize the booking.
                meaning = None
            elif isinstance(goal, str) and goal in _DECISIONS["intent"] and goal != decision.get("intent"):
                decision = {**decision, "intent": goal}
        elif (number is not None and route_state and offer is None
              and decision.get("intent") in {None, "BOOK", "CONTINUE", "OTHER"}
              and fullmatch(r"(?:chon )?so (?:[123]|mot|hai|ba)", _normalized_name(turn.transcript))):
            # A standalone ordinal has a single meaning within a played, current list.
            route_state.clear()
            meaning = None
            decision = {"intent": "CONTINUE", "action": "CONTINUE", "candidate_number": number}
        elif not route_state and number is not None and decision.get("intent") != "HANDOFF":
            decision = {"intent": "CONTINUE", "action": "CONTINUE", "candidate_number": number}
        elif (
            retry and offer is None and (updates := route_state.get("route_updates")) is not None
            and decision.get("intent") in {None, "CONTINUE", "OTHER"}
            and decision.get("action") in {None, "CONTINUE", "UNCLEAR"}
            and decision.get("booking_for") is None
            and (meaning is None or (
                meaning.consent.act == "NONE" and meaning.vehicle.operation == "KEEP"
                and meaning.context_edit_evidence is None
            ))
            and all(update.operation in {"KEEP", "UNCLEAR"} for update in (updates.pickup, updates.dropoff))
        ):
            # A clearly labeled correction can recover the requested slot when the model omitted it.
            slot = "pickup" if retry.get("pickup") else "dropoff"
            correction = AddressUpdate("SET", retry[slot], None, None, turn.transcript)
            keep = AddressUpdate("KEEP", None, None, None, None)
            route_state["route_updates"] = (
                RouteUpdates(correction, keep) if slot == "pickup" else RouteUpdates(keep, correction)
            )
            decision = retry
            instant("graph.decision.local_address_retry")
        elif not route_state and retry and decision.get("intent") != "HANDOFF" and (
            decision.get("intent") == "OTHER" or decision.get("action") == "UNCLEAR"
        ):
            decision = retry
            instant("graph.decision.local_address_retry")
        intent, action = decision.get("intent") or "ABSENT", decision.get("action") or "ABSENT"
        instant(f"graph.decision.{intent}.{action}", accepted=decision is raw,
                has_pickup=bool(decision.get("pickup")), has_dropoff=bool(decision.get("dropoff")),
                choice_requested=decision.get("candidate_number") is not None)
        details: dict[str, str | int | bool] = {
            "intent": intent, "action": action, "accepted": decision is raw,
            **_inspected_slots(decision.get("pickup"), decision.get("dropoff")),
        }
        for field_name in ("booking_for", "vehicle"):
            if (value := decision.get(field_name)) is not None:
                details[field_name] = value
        number = decision.get("candidate_number")
        if number in range(1, _SPOKEN_CHOICE_LIMIT + 1):
            details["candidate_number"] = number
        detail("graph.decision_detail", **details)
        if offer:
            if meaning is None:
                instant("graph.booking_meaning.invalid")
            else:
                target = meaning.consent.target or "ABSENT"
                instant(f"graph.booking_meaning.{meaning.consent.act}.{target}.{meaning.vehicle.operation}",
                        context_edit=meaning.context_edit_evidence is not None)
        return {"quote": quote, "decision": decision, "offer": offer, "meaning": meaning,
                "interpretation_rejected": interpretation_rejected, **route_state, **recovery}

    def _current_offer(self, turn, call, snapshot, quote):
        confirmation_id = snapshot["state_snapshot"]["current_confirmation_request_id"]
        if (call.slot_question or not confirmation_id or call.slot_blocks_screen(snapshot["context_revision"], confirmation_id)
                or (quote or {}).get("status") != "READY"):
            return None
        confirmation = self._backend.confirmation(turn, confirmation_id)
        if (confirmation["status"] != "PENDING" or confirmation["confirmation_request_id"] != confirmation_id
                or confirmation["quote_id"] != quote["quote_id"]
                or confirmation["context_revision"] != snapshot["context_revision"]):
            return None
        options = quote["options"]
        if call.prepared_option:
            option = next((item for item in options if item["option_id"] == call.prepared_option[1]), None)
        else:
            # An externally selected option is unambiguous only when one option exists.
            option = options[0] if len(options) == 1 else None
        return _BookingOffer(confirmation, option)

    @staticmethod
    def _next(state: _State):
        if state["decision"].get("intent") == "HANDOFF":
            return "handoff", "explicit_handoff"
        if state["call"].unresolved_booking_key:
            return "booking", "unresolved_booking"
        if _addresses_booking_offer(state["offer"], state["meaning"]):
            return "booking", "booking_offer"
        match state["decision"].get("intent"):
            case "LOOKUP" | "REBOOK":
                return "history", "history_intent"
            case _:
                return "booking", "default_booking"

    def _observed_next(self, state: _State):
        edge, reason = self._next(state)
        decision = state["decision"]
        graph_decision(edge, decision.get("intent"), decision.get("action"), reason=reason)
        return edge

    @staticmethod
    def _handoff(state: _State):
        return {"reply": VoiceBookingGraph._queue_operator(
            state["call"], state["tool"], state["snapshot"]["context_revision"], "CUSTOMER_REQUEST",
        )}

    @staticmethod
    def _queue_operator(call, tool, revision, reason):
        tool("request_operator", {"reason_code": reason, "expected_context_revision": revision})
        call.slot_question = None
        call.booking_retries = None
        instant("graph.reply.handoff")
        return VoiceReply("", handoff=True)

    def _history(self, state: _State):
        decision, tool, call = state["decision"], state["tool"], state["call"]
        call.slot_question = None
        items = tool("lookup_bookings", {"booking_code": decision.get("booking_code")})["items"]
        if not items:
            instant("graph.reply.history_empty")
            return {"reply": VoiceReply("Không tìm thấy chuyến phù hợp trong lịch sử của bác.")}
        if decision["intent"] == "LOOKUP":
            instant("graph.reply.history_found")
            codes = ", ".join(item["booking_code"] for item in items[:3])
            return {"reply": VoiceReply(f"Mã chuyến trong lịch sử của bác: {codes}.")}
        if len(items) != 1:
            instant("graph.reply.history_needs_code")
            return {"reply": VoiceReply("Bác muốn đặt lại chuyến nào ạ? Bác đọc mã chuyến giúp em nhé.")}
        tool("rebook_ride", {
            "booking_id": items[0]["booking_id"], "expected_context_revision": state["snapshot"]["context_revision"],
        })
        snapshot = tool("read_call", {})
        call.refresh(snapshot)
        call.intent = "BOOK"
        call.booking_stopped = False
        call.fare = None
        call.preferred_vehicle = None
        return {"reply": self._route_question(snapshot, call)}

    @staticmethod
    def _slot_reply(snapshot: dict, question: _SlotQuestion, reason: str) -> VoiceReply:
        instant(f"graph.reply.{reason}")
        presentation = Presentation(snapshot["context_revision"], {"purpose": "ROUTE_SLOTS"}) if question.proposal else None
        return VoiceReply(question.question, presentation, clarification=question.slot or "route_slots")

    def _ask_route_pair(self, snapshot, call, pickup, dropoff, *, booking_for=None, changing_offer=False):
        call.pending = None
        prefix = "Bác muốn đổi tuyến để đón ở" if changing_offer else "Ý bác là đón ở"
        prompt = f"{prefix} {pickup} và đến {dropoff}, đúng không ạ?"
        proposal: VoiceDecision = {"pickup": pickup, "dropoff": dropoff}
        if booking_for:
            proposal["booking_for"] = booking_for
        displaced = snapshot["state_snapshot"]["current_confirmation_request_id"]
        call.slot_question = _SlotQuestion(prompt, proposal, now() + _SLOT_PROPOSAL_TTL, displaced)
        return self._slot_reply(snapshot, call.slot_question, "slot_proposal")

    def _ask_route_roles(self, snapshot, call, question=_ASK_ROUTE_ROLES, *, slot=None, verify_place=False):
        call.pending = None
        displaced = snapshot["state_snapshot"]["current_confirmation_request_id"]
        missing = False
        if not slot and not displaced and call.intent == "BOOK" and question == _ASK_ROUTE_ROLES:
            slot = _missing_route_slot(snapshot, call)
            missing = slot is not None
        if slot:
            role = "điểm đón" if slot == "pickup" else "điểm đến"
            question = f"Bác cho em xin {role}{'' if missing else ' mới'} ạ."
        call.slot_question = _SlotQuestion(question, displaced_confirmation_id=displaced, slot=slot, verify_place=verify_place)
        return self._slot_reply(snapshot, call.slot_question, "slot_roles_needed")

    def _tentative_route_proposal(self, turn, snapshot, call, decision):
        with span("graph.route_slot_check"):
            check = check_route_slots(turn.transcript, decision)
        if check.outcome == "clarify" and check.reason == "tentative_route" and check.pickup and check.dropoff:
            return self._ask_route_pair(snapshot, call, check.pickup, check.dropoff, changing_offer=True)
        return None

    def _clarify_incomplete_route_edit(self, turn, snapshot, call, decision, question=_ASK_ROUTE_ROLES):
        if proposal := self._tentative_route_proposal(turn, snapshot, call, decision):
            return proposal
        return self._ask_route_roles(snapshot, call, question)

    def _check_route_slots(self, state: _State) -> tuple[VoiceDecision, VoiceReply | None, bool]:
        """Return the decision, a clarification if needed, and whether only stored proposal fields apply."""
        turn, call, decision = state["turn"], state["call"], state["decision"]
        question = call.slot_question
        if question and question.slot:
            snapshot, meaning = state["snapshot"], state.get("meaning")
            edits = [(slot, update) for slot, update in self._address_updates(state, snapshot, decision, False).items()
                     if update.operation != "KEEP"]
            if (self._structured_dialogue and question.displaced_confirmation_id is None and not question.verify_place
                    and meaning and meaning.consent.act in {"NONE", "REJECT"}
                    and any(update.operation in {"SET", "USE_DEVICE_LOCATION"} for _, update in edits)
                    and all(update.operation in {"SET", "USE_DEVICE_LOCATION", "UNCLEAR"} for _, update in edits)):
                call.slot_question = call.pending = None
                return decision, None, False
            role = "đón" if question.slot == "pickup" else "(?:đến|trả)"
            if (not edits and meaning and meaning.consent.act == "NONE"
                    and meaning.vehicle.operation == "KEEP" and decision.get("booking_for") is None
                    and decision.get("action") in {"REJECT", "CONTINUE"}
                    and fullmatch(rf"(?:thôi,? )?giữ nguyên điểm {role}(?: cũ)?(?: nhé| ạ)?[.!]?",
                                  turn.transcript.strip().casefold())):
                call.slot_question = call.pending = None
                return decision, self._route_question(snapshot, call), False
            if (meaning and meaning.consent.act == "NONE" and meaning.vehicle.operation in {"KEEP", "SET"}
                    and (edits or decision.get("booking_for") or (
                        meaning.vehicle.operation == "SET" and meaning.vehicle.category and meaning.vehicle.option_id is None
                    ))
                    and _safe_offer_edit_speech(turn.transcript, decision, meaning, edits, focused=question.slot)):
                if question.verify_place:
                    if len(edits) != 1 or edits[0][0] != question.slot or meaning.vehicle.operation != "KEEP" or decision.get("booking_for"):
                        return decision, self._slot_reply(snapshot, question, "slot_roles_needed"), False
                    query = edits[0][1].query
                    command = _address_replacement_command(question.slot, query)
                    if (not fullmatch(rf"(?:{escape(query.casefold())}|{command})(?:,? (?:nhé|nha|ạ))?[.!]?",
                                      turn.transcript.strip().casefold())
                            or not self._verify_offer_place(state, question.slot, query, question.displaced_confirmation_id)):
                        return decision, self._slot_reply(snapshot, question, "slot_roles_needed"), False
                call.slot_question = call.pending = None
                return decision, None, False
            return decision, self._slot_reply(snapshot, question, "slot_roles_needed"), False
        if "route_updates" in state:
            updates = state["route_updates"]
            if (updates is None or call.slot_question is None
                    or any(getattr(updates, slot).operation != "KEEP" for slot in ("pickup", "dropoff"))):
                if call.slot_question is not None and updates is not None and any(
                    getattr(updates, slot).operation == "SET" for slot in ("pickup", "dropoff")
                ):
                    call.slot_question = call.pending = None
                return decision, None, False
        effective: VoiceDecision = {**decision, "intent": call.intent}
        call.expire_slot_proposal()
        with span("graph.route_slot_check"):
            check = check_route_slots(turn.transcript, effective)
        outcome = check.outcome if check.outcome in _SLOT_CHECK_OUTCOMES else "unknown"
        reason = check.reason if check.reason in _SLOT_CHECK_REASONS else "unknown"
        instant(f"graph.slot_check.{outcome}.{reason}", has_proposal=outcome == "clarify" and bool(check.pickup and check.dropoff))
        detail("graph.slot_detail", outcome=outcome, reason=reason,
               **_inspected_slots(check.pickup, check.dropoff))

        has_slots = decision.get("pickup") or decision.get("dropoff") or check.pickup or check.dropoff
        if call.slot_question and decision.get("action") == "REJECT" and not has_slots:
            call.invalidate_slot_proposal("declined")
            return decision, self._ask_route_roles(state["snapshot"], call), False
        if check.outcome == "clarify":
            snapshot = state["snapshot"]
            if check.pickup and check.dropoff:
                reply = self._ask_route_pair(snapshot, call, check.pickup, check.dropoff,
                                             booking_for=decision.get("booking_for"))
            else:
                reply = self._ask_route_roles(snapshot, call, check.question or _ASK_ROUTE_ROLES)
            return decision, reply, False

        if check.outcome == "repair":
            decision = {**decision, "pickup": check.pickup, "dropoff": check.dropoff, "candidate_number": None}
        question = call.slot_question
        if question and not (decision.get("pickup") or decision.get("dropoff")):
            spoken = _normalized_name(turn.transcript)
            denied = spoken in _SLOT_DENIALS
            meaning = state.get("meaning")
            rider_field_present = decision.get("booking_for") is not None
            vehicle_edit_labeled = bool(meaning and meaning.vehicle.operation in {"SET", "UNCLEAR"})
            competing_edit = rider_field_present or vehicle_edit_labeled or (
                call.intent == "FARE" and decision.get("vehicle") is not None
            )
            pending, call.pending = call.pending, None
            playback_ack = bool(pending and pending.slot_question_played
                                and pending.presentation.binding["purpose"] == "ROUTE_SLOTS"
                                and pending.presentation.revision == state["snapshot"]["context_revision"]
                                and pending.source[0] == turn.audio_epoch and pending.source[1] != turn.turn_id)
            proposal_present = question.proposal is not None
            confirms_slots = (decision.get("action") == "CONFIRM" and decision.get("candidate_number") is None
                              and (not self._structured_dialogue or (meaning and
                                   (meaning.consent.act, meaning.consent.target) == ("AFFIRM", "ROUTE_SLOTS")))
                              and _unqualified_affirmative(turn.transcript, "ROUTE_SLOTS"))
            scoped_conflict = bool(call.intent == "BOOK" and meaning and meaning.consent.target == "ROUTE_SLOTS"
                                   and meaning.consent.act in {"REJECT", "CONDITIONAL"})
            if meaning and meaning.consent.target in {"FARE", "VEHICLE"}:
                scoped_conflict = True
            # A bare answer to this question cannot also update the rider or vehicle.
            ignored_unrelated_fields = (competing_edit and proposal_present and call.intent == "BOOK"
                                        and confirms_slots and spoken in _ROUTE_CONTINUE_AFFIRMATIVES)
            if denied or (competing_edit and not ignored_unrelated_fields):
                call.invalidate_slot_proposal("declined" if denied else "competing_edit")
                question = call.slot_question
            eligible = bool(question.proposal and playback_ack and confirms_slots and not scoped_conflict)
            instant("graph.slot_proposal.answer", proposal_present=proposal_present, playback_ack=playback_ack,
                    rider_field_present=rider_field_present, vehicle_edit_labeled=vehicle_edit_labeled,
                    ignored_unrelated_fields=ignored_unrelated_fields, scoped_conflict=scoped_conflict, eligible=eligible)
            if eligible:
                call.slot_question = None
                instant("graph.slot_proposal.confirmed_for_lookup")
                detail("graph.slot_detail", outcome="accept", reason="proposal_confirmed_for_lookup",
                       **_inspected_slots(question.proposal.get("pickup"), question.proposal.get("dropoff")))
                if call.intent == "BOOK":
                    return {**question.proposal, "action": "CONTINUE"}, None, True
                return {**decision, **question.proposal, "action": "CONTINUE"}, None, False
            if not question.proposal:
                reply_reason = "slot_roles_needed"
            elif playback_ack:
                reply_reason = "slot_requires_affirmation"
            else:
                reply_reason = "slot_requires_playback"
            return decision, self._slot_reply(state["snapshot"], question, reply_reason), False

        if question:
            call.slot_question = call.pending = None
        return decision, None, False

    def _fare(self, state: _State) -> VoiceReply:
        turn, call, snapshot = state["turn"], state["call"], state["snapshot"]
        if call.intent != "FARE" or call.fare is None:
            if call.intent != "FARE":
                call.slot_question = None
            call.fare = _FareInquiry(selected=dict(call.selected))
        call.intent = "FARE"
        inquiry = call.fare
        inquiry.estimate_given = False
        decision, clarification, _ = self._check_route_slots(state)
        if clarification is not None:
            return clarification
        if decision.get("action") == "REJECT":
            call.fare, call.intent = None, "BOOK"
            return VoiceReply("Đã dừng tra giá.")
        vehicle_update = decode_vehicle_update(decision.get("vehicle_update"), turn.transcript)
        category = vehicle_update.category if vehicle_update and vehicle_update.operation == "SET" else None
        if vehicle := category or decision.get("vehicle"):
            inquiry.vehicle = vehicle
        result = self._apply_address_updates(state, snapshot, decision, inquiry=inquiry)
        if isinstance(result, VoiceReply):
            return result
        quote = state.get("quote")
        route = snapshot["state_snapshot"]["route"]
        use_current_quote = (
            call.usable_quote(quote) and route["confirmed"] and not inquiry.candidate_sets
            and not inquiry.unresolved and all(route.get(slot) and not decision.get(slot) for slot in ("pickup", "dropoff"))
        )
        if use_current_quote:
            addresses = {slot: {"label": route[slot]["display_address"], "address": route[slot]}
                         for slot in ("pickup", "dropoff")}
        else:
            addresses = self._route_addresses(
                inquiry.snapshot(snapshot), inquiry.selected, inquiry.unresolved, "FARE",
                call.declined_places, hint=not call.list_hint_spoken,
            )
            if isinstance(addresses, VoiceReply):
                call.list_hint_spoken |= addresses.presentation is not None and bool(addresses.presentation.candidate_list)
                return addresses
        route_key = _route_fingerprint(addresses)
        if (call.rejected_route and call.rejected_route == route_key
                or (call.rejected_route_revision == snapshot["context_revision"] and not inquiry.candidate_sets)):
            return self._ask_route_roles(snapshot, call, "Bác muốn sửa điểm đón hay điểm đến ạ?")
        if use_current_quote:
            options = [option for option in quote["options"]
                       if not inquiry.vehicle or option["vehicle_category"] == inquiry.vehicle]
        else:
            estimate_key = (route_key, inquiry.vehicle)
            if inquiry.failed_estimate == estimate_key and decision.get("action") != "RETRY_QUOTE":
                return _quote_recovery()
            try:
                options = self._backend.fare_estimate(
                    turn, snapshot["context_revision"], addresses["pickup"]["address"], addresses["dropoff"]["address"],
                    inquiry.vehicle,
                )
            except GsmError as error:
                if not _quote_lookup_failed(error.data["code"]):
                    raise
                inquiry.failed_estimate = estimate_key
                return _quote_recovery(error.data["code"])
        inquiry.failed_estimate = None
        if not options:
            return VoiceReply("Báo giá hiện tại chưa có phương án cho loại xe này.")
        pickup, dropoff = _spoken_candidate_route(addresses, booking_for=snapshot["state_snapshot"]["booking_for"])
        prices = " ".join(
            f"{spoken_vehicle(option['vehicle_category'], option['service_name'])} khoảng "
            f"{spoken_fare_approx(option['fare_vnd'])}." for option in options
        )
        categories = ",".join(sorted({option["vehicle_category"] for option in options}))
        instant("graph.reply.fare", option_count=len(options))
        detail("graph.fare.vehicles", vehicle_category=inquiry.vehicle, offered_vehicle_categories=categories)
        inquiry.spoken_prices = prices
        inquiry.estimate_given = True
        prefix = "Báo giá hiện tại" if use_current_quote else "Giá tham khảo"
        return VoiceReply(f"{prefix} từ {pickup} đến {dropoff}. {prices}")

    @staticmethod
    def _address_updates(state, snapshot, decision, use_stored_route_fields):
        if "route_updates" in state and not use_stored_route_fields:
            updates = state["route_updates"]
            if updates is None:
                slot = _address_clarification(snapshot, state["call"])
                return dict.fromkeys(
                    (slot,) if slot else ("pickup", "dropoff"), AddressUpdate("UNCLEAR", None, None, None, None),
                )
            roles = {slot: getattr(updates, slot) for slot in ("pickup", "dropoff")}
            call = state["call"]
            if (call.intent == "BOOK" and all(update.operation == "UNCLEAR" for update in roles.values())
                    and (missing := _missing_route_slot(snapshot, call))):
                kept = "pickup" if missing == "dropoff" else "dropoff"
                roles[kept] = AddressUpdate("KEEP", None, None, None, None)
            return roles

        call, turn = state["call"], state["turn"]
        focused = _address_clarification(snapshot, call)
        active = _candidate_sets(snapshot).get(focused, [])
        number = decision.get("candidate_number")
        updates = {}
        for slot in ("pickup", "dropoff"):
            query = decision.get(slot)
            named = query and _matching_candidate_ids(query, active)
            if slot == focused and (number is not None or named):
                updates[slot] = AddressUpdate(
                    "SELECT", None, number, query, decision.get("evidence") or turn.transcript,
                )
            elif query:
                updates[slot] = AddressUpdate("SET", query, None, None, query)
        return updates

    def _checked_address(self, turn, slot, update, previous):
        query = update.query
        refine = update.resolution == "REFINE" if self._structured_dialogue else (
            slot not in explicit_address_restatement(turn.transcript)
            and not _explicit_address_replacement(turn.transcript, slot, update)
        )
        if (refine and previous and not previous.address and slot == previous.role and query != previous.query):
            gate = access_point(previous.query)
            anchor = gate[1] if gate else previous.query
            if previous.last_detail and _normalized_name(previous.last_detail) == _normalized_name(query):
                return previous.query, [], None, query
            name, *locality = split(r"(?i)(,|\s+(?:ở|tại|tai|in)\s+)", anchor, maxsplit=1)
            combined = f"{name.rstrip()} {query}{''.join(locality)}".strip()
            refined = self._address_lookup(f"{anchor}. {turn.transcript}", slot, combined)[0] if len(combined) <= 500 else []
            alternative = refined[0] if len(refined) == 1 else None
            if alternative and gate and not same_named_venue(anchor, alternative["display_address"]):
                alternative = None
            return previous.query, [], alternative, query
        exact, alternative = self._address_lookup(turn.transcript, slot, query)
        return query, exact, alternative, None

    def _resolve_address_read(self, turn, slot, update, previous, *, parallel=False):
        with span(f"graph.address_resolution.{slot}"):
            try:
                if parallel:
                    exact, alternative = self._parallel_address_lookup(turn.transcript, slot, update.query)
                    result = (update.query, exact, alternative, None)
                else:
                    result = self._checked_address(turn, slot, update, previous)
            except GsmError:
                instant(f"graph.address_resolution.{slot}.error")
                raise
        if not result[1]:
            instant(f"graph.address_resolution.{slot}.unresolved")
        return result

    def _can_resolve_addresses_in_parallel(self, turn, snapshot, updates, previous, booking_for):
        draft = snapshot["state_snapshot"]
        if (self._parallel_address_lookup is None or previous or set(updates) != {"pickup", "dropoff"}
                or draft["current_confirmation_request_id"]
                or booking_for not in {None, draft["booking_for"]}):
            return False
        locations = {slot: update.query for slot, update in updates.items()}
        pickup, dropoff = (locations[role].casefold() for role in ("pickup", "dropoff"))
        if pickup in dropoff or dropoff in pickup or any(search(_RELATIVE_ADDRESS, query) for query in (pickup, dropoff)):
            return False
        check = check_route_slots(turn.transcript, {"intent": "BOOK", **locations})
        return check.reason == "roles_match" and all(
            supports_route_query(turn.transcript, slot, update.query, update.evidence or update.query)
            for slot, update in updates.items()
        )

    def _parallel_address_reads(self, state, updates):
        turn, snapshot = state["turn"], state["snapshot"]
        with span("graph.address_resolution.parallel"):
            results = {
                slot: _ADDRESS_WORKERS.submit(
                    copy_context().run, self._resolve_address_read, turn, slot, update, None, parallel=True,
                )
                for slot, update in updates.items()
            }
            wait(results.values())
        exact = sum(not result.exception() and bool(result.result()[1]) for result in results.values())
        if exact == 1:
            instant("graph.address_resolution.partial")
        # Workers only read providers. Revalidate before using returned pins or making a proposal.
        latest = state["tool"]("read_call", {})
        if (latest["status"] != "ACTIVE" or latest["audio_epoch"] != turn.audio_epoch
                or latest["context_revision"] != snapshot["context_revision"]):
            state["call"].refresh(latest)
            raise GsmError(409, "STALE_CONTEXT", "Call changed while resolving addresses.", "RESYNC")
        return results

    @staticmethod
    def _landmark_miss(call, previous, landmark, companion):
        call.address_proposal = replace(previous, last_detail=landmark, companion=companion)
        return call.address_proposal.reply()

    def _verify_offer_place(self, state, slot, query, confirmation_id):
        snapshot = state["snapshot"]
        if (snapshot.get("voice_mode") != "LIVE"
                or confirmation_id != snapshot["state_snapshot"]["current_confirmation_request_id"]):
            return False
        try:
            candidates = self._backend.fare_candidates(state["turn"], snapshot["context_revision"], query)
        except GsmError as error:
            code = error.data["code"]
            if code.startswith("PROVIDER_") or code in {
                "TOOL_UNAVAILABLE", "CANDIDATE_INVALID", "OUTSIDE_SERVICE_AREA", "OUTSIDE_VIETNAM", "LOCATION_UNVERIFIED",
            }:
                return False
            raise
        address = _matching_offer_place(query, candidates)
        if address is None:
            return False
        state["verified_addresses"] = {slot: [address]}
        if confirmation_id is None:
            state["require_no_confirmation"] = True
        else:
            state["address_confirmation_id"] = confirmation_id
        return True

    def _preflight_addresses(self, state, updates, decision):
        if verified := state.get("verified_addresses"):
            return verified
        turn, call, snapshot = state["turn"], state["call"], state["snapshot"]
        previous = state.get("address_proposal")
        booking_for = decision.get("booking_for")
        unclear = [slot for slot, update in updates.items() if update.operation == "UNCLEAR"]
        if (len(unclear) == 1 and decision.get("action") != "REJECT"
                and all(update.operation in {"KEEP", "UNCLEAR"} for update in updates.values())):
            slot = unclear[0]
            if self._structured_dialogue and not previous:
                call.block_unchanged_offer(snapshot)
                call.retire_address_slots(snapshot, unclear)
                return self._ask_route_roles(snapshot, call, slot=slot)
            candidates = _candidate_sets(snapshot)[slot]
            current = candidates[0] if len(candidates) == 1 else next(
                (item for item in candidates if item["candidate_id"] == call.selected.get(slot)), None,
            )
            if previous and previous.role == slot:
                if previous.last_detail:
                    return self._landmark_miss(call, previous, previous.last_detail, previous.companion)
                return self._offer_address(state, slot, previous.query, None, previous.companion,
                                           booking_for=booking_for)
            if current:
                anchor = current.get("address", {}).get("display_address") or current["label"]
                return self._offer_address(state, slot, anchor, None, booking_for=booking_for)

        checked, queries, missing = {}, {}, []
        retained = previous.companion if previous else None
        lookups = {slot: update for slot, update in updates.items() if update.operation == "SET" and update.query}
        if not lookups:
            return checked
        parallel = self._can_resolve_addresses_in_parallel(turn, snapshot, lookups, previous, booking_for)
        futures = self._parallel_address_reads(state, lookups) if parallel else None
        with span("graph.address_resolution.results" if parallel else "graph.address_resolution.sequential"):
            for slot, update in lookups.items():
                try:
                    query, exact, alternative, landmark = (
                        futures[slot].result() if futures is not None else self._resolve_address_read(turn, slot, update, previous)
                    )
                except GsmError as error:
                    if not parallel and checked:
                        instant("graph.address_resolution.partial")
                    if error.data["code"] != "ADDRESS_JUDGE_INVALID_FORMAT":
                        raise
                    call.block_unchanged_offer(snapshot)
                    # A failed batch leaves the old draft intact. Its superseded slots still need fresh input.
                    for role, edit in updates.items():
                        if edit.operation == "SET":
                            call.unresolved.add(role)
                            if candidates := _candidate_sets(snapshot)[role]:
                                call.superseded_candidates.setdefault(role, set()).update(item["candidate_id"] for item in candidates)
                    other = "dropoff" if slot == "pickup" else "pickup"
                    other_update = updates.get(other)
                    other_kept = other not in call.unresolved and (other_update is None or other_update.operation == "KEEP")
                    if other_kept and (snapshot["state_snapshot"]["route"].get(other) or _candidate_sets(snapshot)[other]):
                        return _address_assessment_failed(slot)
                    return _address_assessment_failed("addresses")
                if exact:
                    checked[slot] = distinct_verified_places(exact)
                    queries[slot] = query
                else:
                    missing.append((slot, query, alternative, landmark))
        if not parallel and checked and missing:
            instant("graph.address_resolution.partial")
        if len(missing) > 1:
            call.block_unchanged_offer(snapshot)
            if self._structured_dialogue:
                call.retire_address_slots(snapshot, lookups)
            return VoiceReply("Em chưa tìm được cả hai điểm. Bác nói lại điểm đón và điểm đến, "
                              "kèm tên đường hoặc địa danh gần mỗi điểm nhé.",
                              clarification="addresses", address_not_found=True)
        if missing:
            slot, query, alternative, landmark = missing[0]
            other = "dropoff" if slot == "pickup" else "pickup"
            companion = (other, queries[other], checked[other]) if other in checked else retained
            if landmark and alternative is None:
                return self._landmark_miss(call, previous, landmark, companion)
            if (not self._structured_dialogue and alternative is None and previous is None
                    and all(update.operation == "KEEP" for role, update in updates.items() if role != slot)
                    and booking_for in {None, snapshot["state_snapshot"]["booking_for"]}
                    and _active_list(snapshot, call, slot, mode="BOOK")):
                return self._route_question(snapshot, call)
            if self._structured_dialogue:
                call.retire_address_slots(snapshot, (slot,))
            return self._offer_address(state, slot, query, alternative, companion,
                                       booking_for=booking_for, lookup_miss=alternative is None)
        if retained and previous.role in checked:
            slot, query, addresses = retained
            updates[slot] = AddressUpdate("SET", query, None, None, None)
            checked[slot] = addresses
        return checked

    @staticmethod
    def _blocked_address_edits(turn, dialogue, call, updates):
        focused = _address_clarification(dialogue, call)
        blocked = {}
        for slot, update in updates.items():
            if update.operation != "SET":
                continue
            if (focused and focused != slot and update.query == update.evidence
                    and fullmatch(rf"(?:da |vang )?{escape(_normalized_name(update.query))}(?: nhe| a)?",
                                  _normalized_name(turn.transcript))):
                blocked[slot] = focused
                continue
            other = updates.get("dropoff" if slot == "pickup" else "pickup")
            candidates = _candidate_sets(dialogue).get(slot, [])
            choices = candidates if focused == slot else []
            if (len(update.query.strip()) < 2
                    or _list_reference_as_address(turn.transcript, update, other, choices if len(choices) >= 2 else [])):
                blocked[slot] = slot
        return blocked

    def _apply_address_updates(self, state, snapshot, decision, *, inquiry=None, use_stored_route_fields=False):
        turn, call, tool = state["turn"], state["call"], state["tool"]
        dialogue = inquiry.snapshot(snapshot) if inquiry else snapshot
        selected = inquiry.selected if inquiry else call.selected
        unresolved = inquiry.unresolved if inquiry else call.unresolved
        updates = self._address_updates(state, dialogue, decision, use_stored_route_fields)
        use_device = (pickup := updates.get("pickup")) is not None and pickup.operation == "USE_DEVICE_LOCATION"
        device_pickup = _device_pickup_candidate(snapshot, decision.get("booking_for")) if use_device else None
        request_device = (use_device and device_pickup is None and not inquiry and native_route_session.get() is not None
                          and (decision.get("booking_for") or snapshot["state_snapshot"]["booking_for"]) == "SELF")
        if use_device:
            updates["pickup"] = AddressUpdate("KEEP" if device_pickup else "UNCLEAR", None, None, None, None)
            if not inquiry:
                call.pending = None
            if device_pickup:
                unresolved.discard("pickup")
                if inquiry:
                    inquiry.candidate_sets["pickup"] = snapshot["state_snapshot"]["candidate_sets"]["pickup"]
                    selected["pickup"] = device_pickup["candidate_id"]
        if not self._structured_dialogue and _refers_to_saved_gps(turn.transcript, dialogue, decision, updates.get("pickup"), selected.get("pickup")):
            updates["pickup"] = AddressUpdate("KEEP", None, None, None, None)
        if (len(updates) == 2 and all(update.operation == "UNCLEAR" for update in updates.values())
                and venue_detail_response(turn.transcript) == "unknown"):
            # Uncertainty about which pin to choose does not reopen a uniquely bound companion.
            sets = _candidate_sets(dialogue)
            for slot, other in (("pickup", "dropoff"), ("dropoff", "pickup")):
                pinned = sets[slot]
                draft = dialogue["state_snapshot"]["route"].get(slot)
                if (len(pinned) == 1 and draft and pinned[0].get("address") == draft
                        and _general_candidate(distinct_places(sets[other]))):
                    updates[slot] = AddressUpdate("KEEP", None, None, None, None)
        mode = "FARE" if inquiry else "BOOK"
        revision = snapshot["context_revision"]
        focused = _address_clarification(dialogue, call)
        if focused and state.get("recalled_candidate"):
            updates[focused] = AddressUpdate("SELECT", None, None, None, turn.transcript)
        if not self._structured_dialogue and focused and (update := updates.get(focused)) and update.operation == "SET":
            other = updates.get("dropoff" if focused == "pickup" else "pickup")
            candidates = _candidate_sets(dialogue)[focused]
            if (_active_list(dialogue, call, focused, mode=mode)
                    and _matching_candidate_ids(update.query, candidates)
                    and _list_reference_as_address(turn.transcript, update, other, candidates)):
                # Treat an exact name that the model tagged SET as a selection.
                # The same revision, playback and utterance checks apply as for SELECT.
                updates[focused] = AddressUpdate("SELECT", None, None, update.query, update.evidence)
        judged = not inquiry and (bool(state.get("verified_addresses")) or self._judge_booking_addresses(snapshot))
        blocked_edits = {} if self._structured_dialogue else self._blocked_address_edits(turn, dialogue, call, updates)
        rider = decision.get("booking_for") if not inquiry else None
        rider_in_batch = None
        if judged:
            previous = state.get("address_proposal")
            if previous and previous.companion:
                companion_edit = updates.get(previous.companion[0])
                if companion_edit and companion_edit.operation != "KEEP":
                    state["address_proposal"] = replace(previous, companion=None)
            try:
                eligible = {slot: update for slot, update in updates.items()
                            if slot not in blocked_edits and not (request_device and slot == "pickup")}
                checked = self._preflight_addresses(state, eligible, decision)
            except GsmError as error:
                if error.data["code"] in {"CALL_NOT_ACTIVE", "STALE_CONTEXT"}:
                    raise
                call.block_unchanged_offer(snapshot)
                if error.data["code"].startswith("PROVIDER_") and previous and previous.address is None:
                    call.address_proposal = state.get("address_proposal")
                raise
            if isinstance(checked, VoiceReply):
                return checked
            updates.update(eligible)
            if checked:
                rider = rider or (previous.booking_for if previous else None)
                if rider != snapshot["state_snapshot"]["booking_for"]:
                    rider_in_batch = rider
        to_store, to_select = {}, {}
        if any(update.operation == "SELECT" for update in updates.values()):
            latest = tool("read_call", {})
            if (latest["context_revision"] != revision or latest["audio_epoch"] != turn.audio_epoch
                    or latest["status"] != "ACTIVE"):
                call.refresh(latest)
                raise GsmError(409, "STALE_CONTEXT", "Call changed before selecting a voice candidate.", "RESYNC")
            latest = call.addresses_for_dialogue(latest)
            dialogue = inquiry.snapshot(latest) if inquiry else latest
        if rider and not rider_in_batch and rider != snapshot["state_snapshot"]["booking_for"]:
            result = tool("set_booking_for", {"booking_for": rider, "expected_context_revision": revision})
            revision = result["data"]["context_revision"]
            selected.clear()
            unresolved.clear()
            call.pending = None

        chosen = {}
        if not inquiry and device_pickup and device_pickup["address"] != dialogue["state_snapshot"]["route"].get("pickup"):
            chosen["pickup"] = device_pickup["candidate_id"]
            selected["pickup"] = device_pickup["candidate_id"]
        batch_selection = judged and (bool(checked) or "address_confirmation_id" in state)

        if recording_address_diagnostics() and focused:
            focused_update = updates.get(focused)
            if (focused_update is None or focused_update.operation != "SELECT") and (
                active := _active_list(dialogue, call, focused, mode=mode)
            ):
                candidate_list_event("skipped", focused, list_id=active.list_id, reason="no_select")

        for slot, update in updates.items():
            if update.operation == "UNCLEAR":
                unresolved.add(slot)
            if update.operation != "SELECT":
                continue
            recalled = state.get("recalled_candidate")
            semantic_confirmation = bool(recalled and call.pending and self._structured_dialogue
                                         and native_route_session.get() is not None
                                         and isinstance(call.pending.presentation, _SemanticAddressQuestion))
            offered = _active_list(dialogue, call, slot, mode=mode, general=bool(recalled),
                                   require_playback=not semantic_confirmation)
            choice = None
            if offered and not rider_in_batch and revision == snapshot["context_revision"]:
                candidates = _candidate_sets(dialogue)[slot]
                choice = (
                    _bind_structured_choice(update, offered) if self._structured_dialogue else
                    _resolve_spoken_choice(
                        turn.transcript, update, updates.get("dropoff" if slot == "pickup" else "pickup"),
                        offered, candidates,
                    )
                )
            if offered and recalled:
                choice = next(((number, item) for number, item in enumerate(offered.choices, 1)
                               if item.candidate_id == recalled), None)
            if choice is None:
                unresolved.add(slot)
                rejection = "list_unavailable"
                if offered:
                    rejection = "scope_changed" if rider_in_batch or revision != snapshot["context_revision"] else "invalid_reference"
                candidate_list_event("rejected", slot, list_id=offered.list_id if offered else None,
                                     reason=rejection)
                detail("graph.candidate_list.rejected", mode=mode, slot=slot,
                       reason="invalid_reference" if offered else "list_unavailable")
                continue
            ordinal, item = choice
            if batch_selection:
                to_select[slot] = item.candidate_id
            else:
                selected[slot] = item.candidate_id
                chosen[slot] = item.candidate_id
                unresolved.discard(slot)
            metrics = dict(ordinal=ordinal, offered_count=len(offered.choices), context_revision=revision)
            with trace_binding(response_id=call.pending.list_response_id):
                candidate_list_event("accepted", slot, list_id=offered.list_id,
                                     candidates=[item.candidate_id], ordinal=ordinal)
                instant("graph.candidate_list.accepted", **metrics)
                detail("graph.candidate_list.accepted", mode=mode, slot=slot, **metrics,
                       offered_ids=",".join(entry.candidate_id for entry in offered.choices),
                       list_id=str(offered.list_id), selected_id=item.candidate_id)
        if chosen and not inquiry:
            # Commit the spoken choice to the route draft, like a tap on the screen, so the map shows it now.
            try:
                revision = self._backend.select_address_candidates(turn, revision, chosen)
            except GsmError:
                call.block_unchanged_offer(snapshot)
                raise

        if inquiry:
            # Hide superseded fare pins, including booking pins inherited by the inquiry.
            for slot, update in updates.items():
                if update.operation == "SET" and slot not in blocked_edits:
                    inquiry.candidate_sets[slot] = None
                    selected.pop(slot, None)
        fare_miss = None
        invalid_fare_slots = []
        for slot, update in updates.items():
            if update.operation != "SET":
                continue
            if blocked := blocked_edits.get(slot):
                unresolved.add(blocked)
                continue
            detail("graph.address_lookup", mode=mode, slot=slot, query=update.query)
            try:
                if inquiry:
                    verified = state.get("verified_addresses", {}).get(slot)
                    previous = state.get("address_proposal")
                    if (verified is None and self._judge_booking_addresses(snapshot)
                            and (access_point(update.query) or (previous and previous.role == slot))):
                        query, verified, alternative, landmark = self._checked_address(turn, slot, update, previous)
                        if not verified:
                            fare_miss = (slot, query, alternative, previous, landmark)
                    candidates = (self._backend.fare_candidates(turn, revision, update.query) if verified is None else [
                        {"candidate_id": str(uuid4()), "address": address, "label": address["display_address"]}
                        for address in distinct_verified_places(verified)
                    ])
                    inquiry.candidate_sets[slot] = {
                        "candidate_set_id": str(uuid4()),
                        "candidates": candidates,
                        "expires_at": (now() + timedelta(minutes=5)).isoformat(),
                    }
                elif judged:
                    to_store[slot] = checked[slot]
                    continue
                else:
                    result = tool("search_address", {
                        "slot": slot.upper(), "query": update.query, "expected_context_revision": revision,
                    })
                    revision = result["data"]["context_revision"]
            except GsmError as error:
                unresolved.add(slot)
                selected.pop(slot, None)
                if inquiry and error.data["code"] == "ADDRESS_JUDGE_INVALID_FORMAT":
                    invalid_fare_slots.append(slot)
                    continue
                if not inquiry:
                    call.block_unchanged_offer(snapshot)
                raise
            selected.pop(slot, None)
            unresolved.discard(slot)
        if invalid_fare_slots:
            slot = invalid_fare_slots[0]
            other = "dropoff" if slot == "pickup" else "pickup"
            if other not in unresolved and _candidate_sets(inquiry.snapshot(snapshot))[other]:
                return _address_assessment_failed(slot)
            return _address_assessment_failed("addresses")
        if fare_miss:
            slot, query, alternative, previous, landmark = fare_miss
            if landmark and alternative is None:
                return self._landmark_miss(call, previous, landmark, previous.companion)
            return self._offer_address(state, slot, query, alternative, lookup_miss=alternative is None, mode="FARE")
        if to_store or to_select:
            try:
                revision = self._backend.store_address_candidates(
                    turn, revision, to_store, booking_for=rider_in_batch, selections=to_select,
                    confirmation_id=state.get("address_confirmation_id"),
                    require_no_confirmation=state.get("require_no_confirmation", False),
                )
            except GsmError:
                call.block_unchanged_offer(snapshot)
                raise
            selected.update(to_select)
            unresolved.difference_update(to_select)
            for slot in to_store:
                selected.pop(slot, None)
                unresolved.discard(slot)
        if not inquiry and unresolved:
            call.block_unchanged_offer(snapshot)
        if request_device:
            call.retire_address_slots(snapshot, ("pickup",))
        if inquiry:
            for slot, candidate_set in inquiry.candidate_sets.items():
                update = updates.get(slot)
                if candidate_set and update and update.operation == "SET" and slot not in blocked_edits:
                    call.list_searches[mode, slot] = (_set_identity(candidate_set), update.query)
        missing_location = (VoiceReply("Em chưa lấy được vị trí hiện tại. Bác cho em xin địa chỉ đón nhé.",
                                       clarification="pickup") if use_device and device_pickup is None else None)
        if request_device:
            missing_location = VoiceReply(
                "Em sẽ thử lấy vị trí trên thiết bị. Nếu chưa được, bác nói địa chỉ đón giúp em nhé.",
                clarification="pickup", device_location_revision=revision,
            )
        if revision == snapshot["context_revision"]:
            return missing_location or snapshot
        updated = tool("read_call", {})
        call.refresh(updated)
        if (updated["context_revision"] != revision or updated["audio_epoch"] != turn.audio_epoch
                or updated["status"] != "ACTIVE"):
            raise GsmError(409, "STALE_CONTEXT", "Call changed while applying the voice turn.", "RESYNC")
        updated = call.addresses_for_dialogue(updated)
        for slot in to_store:
            candidate_set = updated["state_snapshot"]["candidate_sets"].get(slot)
            if candidate_set and updates[slot].query:
                call.list_searches[mode, slot] = (_set_identity(candidate_set), updates[slot].query)
        return missing_location or updated

    def _booking(self, state: _State):
        turn, call, decision = state["turn"], state["call"], state["decision"]
        if state.get("reply") is not None:
            return {"reply": state["reply"]}
        if call.unresolved_booking_key:
            try:
                result = self._backend.reconcile_booking(turn, call.unresolved_booking_key)
            except GsmError as error:
                if error.data["code"] == "BOOKING_OPERATION_FAILED":
                    call.unresolved_booking_key = None
                raise
            return {"reply": self._booking_result(call, result)}
        tool, snapshot = state["tool"], state["snapshot"]
        quote, offer, meaning = state["quote"], state["offer"], state["meaning"]
        intent = decision.get("intent")
        if (not self._structured_dialogue and call.intent == "FARE" and intent == "CONTINUE" and call.usable_quote(quote)
                and meaning and not state["interpretation_rejected"] and meaning.vehicle.operation == "SET"
                and meaning.consent.act == "NONE" and not meaning.context_edit_evidence
                and fullmatch(r"(?:chon|doi sang|lay) (?:xe may|o to|xe [457] cho)(?: giup (?:toi|bac))?",
                              _normalized_name(turn.transcript))):
            intent = "BOOK"
            decision = {**decision, "intent": intent}
        continuing_fare = call.intent == "FARE" and intent in {None, "CONTINUE"}
        fare_request = intent == "FARE" or continuing_fare
        if call.booking_stopped and not snapshot["state_snapshot"]["current_booking_id"]:
            if (intent not in {"BOOK", "REBOOK", "FARE"} or (decision.get("action") == "CONFIRM"
                                                             and not decision.get("pickup") and not decision.get("dropoff"))):
                return {"reply": VoiceReply("Em đã dừng đặt chuyến. Khi cần đặt lại, bác cho em biết nhé.")}
            call.booking_stopped = False
        booking_scope = _addresses_booking_offer(offer, meaning)
        if booking_scope and (fare_request or intent in {"LOOKUP", "REBOOK"}):
            # A category on a price inquiry filters estimates without editing the booking offer.
            fare_filter = (
                fare_request and not state["interpretation_rejected"] and meaning.consent.target != "BOOKING_OFFER"
                and meaning.context_edit_evidence is None and meaning.vehicle.operation == "SET"
                and meaning.vehicle.category is not None and meaning.vehicle.option_id is None
            )
            if fare_filter:
                return {"reply": self._fare(state)}
            if fare_request and call.intent == "FARE":
                instant("graph.reply.fare_booking_conflict")
                return {"reply": VoiceReply("Bác muốn tiếp tục hỏi giá hay quay lại đặt xe ạ?")}
            instant("graph.booking_retry.conflicting_intent")
            return {"reply": self._clarify_booking(turn, snapshot, call, offer.confirmation,
                                                   prefix="Em nghe bác cũng đang hỏi việc khác.")}
        pending = call.pending
        if (pending and pending.presentation.binding["purpose"] == "ROUTE" and not offer and meaning
                and (meaning.consent.act, meaning.consent.target) == ("AFFIRM", "FARE")
                and meaning.vehicle.operation == "KEEP" and not decision.get("pickup") and not decision.get("dropoff")):
            return {"reply": self._route_question(snapshot, call)}
        if pending and pending.presentation.binding["purpose"] == "ROUTE" and not fare_request and not offer:
            refusal = meaning and meaning.consent.act == "REJECT" and meaning.consent.target == "ROUTE"
            words = _normalized_name(turn.transcript)
            legacy_refusal = not self._structured_dialogue and (
                (words in _SLOT_DENIALS and not turn.transcript.rstrip().endswith(("?", "？"))) or words in {
                    "sai tuyen", "sai tuyen roi", "tuyen sai", "tuyen nay sai", "khong dung tuyen", "khong dung tuyen roi"
                }
            )
            if refusal or legacy_refusal:
                call.rejected_route = _route_fingerprint(self._route_addresses(snapshot, call.selected, call.unresolved, "BOOK"))
                if not decision.get("pickup") and not decision.get("dropoff"):
                    updates = state.get("route_updates")
                    if self._structured_dialogue and updates:
                        roles = [role for role in ("pickup", "dropoff")
                                 if getattr(updates, role).operation == "UNCLEAR"]
                        if len(roles) == 1:
                            call.retire_address_slots(snapshot, roles)
                            return {"reply": self._ask_route_roles(snapshot, call, slot=roles[0])}
                    return {"reply": self._ask_route_roles(snapshot, call, "Bác muốn sửa điểm đón hay điểm đến ạ?")}
        if (_passive_answer(state) and not call.slot_question and not state.get("recalled_candidate")
                and (not offer or self._structured_dialogue and not _explicit_tentative_route_edit(turn.transcript))):
            if offer:
                return {"reply": self._clarify_booking(turn, snapshot, call, offer.confirmation)}
            repeat = _repeat_target(turn.transcript)
            if (call.intent == "BOOK" and quote and call.usable_quote(quote) and call.offered_quote_id == quote["quote_id"]
                    and call.clarification == (snapshot["context_revision"], "vehicle")):
                if repeat:
                    return {"reply": self._repeat_vehicles(call, quote)}
                return {"reply": VoiceReply("Bác nói lại giúp em loại xe bác muốn chọn nhé.", clarification="vehicle")}
            if call.intent == "FARE" and call.fare and call.fare.estimate_given:
                vehicle = decode_vehicle_update(decision.get("vehicle_update"), turn.transcript)
                if repeat or (vehicle and vehicle.operation == "SET" and vehicle.category):
                    return {"reply": self._fare(state)}
                return {"reply": VoiceReply("Bác nói rõ hơn giúp em bác muốn hỏi gì nhé.")}
            pending = call.pending
            if call.intent == "BOOK" and pending:
                slot = _address_clarification(snapshot, call)
                context_only = self._structured_dialogue and pending.context_only
                listed = _active_list(snapshot, call, slot, require_playback=not context_only)
                if listed:
                    reply = self._route_question(snapshot, call)
                    fresh = reply.presentation.candidate_list if reply.presentation else None
                    if (not context_only and not repeat and fresh and fresh.slot == listed.slot
                            and fresh.set_identity == listed.set_identity
                            and fresh.choices == listed.choices):
                        role = "điểm đón" if slot == "pickup" else "điểm đến"
                        reply = replace(reply, text=f"Bác chọn {role} số mấy ạ?")
                    return {"reply": reply}
                if ((pending.receipt or context_only) and pending.presentation.binding["purpose"] == "ROUTE"
                        and pending.source[0] == snapshot["audio_epoch"]
                        and pending.presentation.revision == snapshot["context_revision"]
                        and (self._structured_dialogue
                             or _normalized_name(turn.transcript) not in _ROUTE_CONTINUE_AFFIRMATIVES)):
                    if self._structured_dialogue and not repeat:
                        return {"reply": VoiceReply(_ROUTE_CORRECTION_QUESTION)}
                    reply = self._route_question(snapshot, call)
                    if (pending.receipt and not repeat and reply.presentation
                            and reply.presentation.binding == pending.presentation.binding):
                        reply = replace(reply, text="Điểm đón và điểm đến em vừa đọc đúng chưa ạ?")
                    return {"reply": reply}
            route_state = snapshot["state_snapshot"]
            updates = state.get("route_updates")
            if (self._structured_dialogue and route_state["route"]["confirmed"] and not call.unresolved
                    and not route_state["current_booking_id"]
                    and (decision.get("action") == "UNCLEAR"
                         or updates and any(update.operation == "UNCLEAR" for update in (updates.pickup, updates.dropoff)))):
                current_quote = quote if call.usable_quote(quote) else None
                return {"reply": self._repeat_detail("tuyen", snapshot, call, current_quote, None)}
        if fare_request:
            return {"reply": self._fare(state)}
        if intent == "BOOK":
            call.fare = None
            if call.intent != intent and call.slot_question:
                call.invalidate_slot_proposal("service_changed")
                call.pending = None
            call.intent = intent
        if intent == "OTHER" and not booking_scope and not call.slot_question:
            if call.intent == "BOOK" and offer and not snapshot["state_snapshot"]["current_booking_id"]:
                instant("graph.booking_retry.inconsistent_decision")
                return {"reply": self._clarify_booking(turn, snapshot, call, offer.confirmation)}
            instant("graph.reply.other_intent")
            if _active_list(snapshot, call, _address_clarification(snapshot, call), mode="BOOK"):
                return {"reply": self._route_question(snapshot, call)}
            return {"reply": VoiceReply("Em có thể hỗ trợ hỏi giá, đặt xe, tra chuyến hoặc gặp tổng đài viên.")}
        if snapshot["state_snapshot"]["current_booking_id"]:
            call.slot_question = None
            instant("graph.reply.booking_already_recorded")
            return {"reply": VoiceReply("Chuyến này đã được ghi nhận. Bác có thể tra cứu mã chuyến.")}
        if offer:
            if (state["interpretation_rejected"] and call.intent == "BOOK" and intent is None
                    and meaning is not None and meaning.consent.act == "NONE" and meaning.vehicle.operation == "KEEP"
                    and meaning.context_edit_evidence is None and _explicit_tentative_route_edit(turn.transcript)):
                if proposal := self._tentative_route_proposal(turn, snapshot, call, decision):
                    instant("graph.decision.local_route_edit")
                    return {"reply": proposal}
            updates = state.get("route_updates")
            edits = [(slot, update) for slot, update in (("pickup", updates.pickup), ("dropoff", updates.dropoff))
                     if update.operation != "KEEP"] if updates else []
            edit_text = turn.transcript
            interrupted = _interrupted_address_instruction(edit_text, decision, meaning)
            if interrupted and (edits or "route_updates" not in state):
                edit_text, slot = interrupted
                if not edits:
                    # Validate legacy singleton fields through the same offer identity and speech guards.
                    edits = [(slot, AddressUpdate("SET", decision[slot], None, None, edit_text))]
                    decision = {"action": "CONTINUE", **decision}
                    intent = intent or "CONTINUE"
                elif len(edits) == 1:
                    role, update = edits[0]
                    # The full-turn excerpt and the command it contains ground the same address.
                    if update.evidence == turn.transcript.strip():
                        edits = [(role, replace(update, evidence=edit_text))]
            if edits:
                address_intent = (
                    call.intent == "BOOK" and intent in {"BOOK", "CONTINUE"}
                    and meaning is not None and meaning.vehicle.operation == "KEEP"
                    and all(decision.get(field) is None for field in ("booking_for", "vehicle", "booking_code"))
                )
                if (address_intent and len(edits) == 1 and decision.get("action") in {"CONTINUE", "UNCLEAR"}
                        and meaning.consent.act in {"NONE", "CONDITIONAL", "UNCLEAR"}):
                    slot, update = edits[0]
                    if (update.operation == "UNCLEAR" and update.evidence
                            and _offer_role_mentioned(slot, update.evidence)):
                        # Keep the draft while the caller supplies only the unresolved endpoint.
                        # Displace the old consent question so a bare yes cannot use it.
                        call.block_unchanged_offer(snapshot)
                        return {"reply": self._ask_route_roles(snapshot, call, slot=slot)}
                evidence_backed = meaning is not None and meaning.context_edit_evidence is not None
                # A correction can interrupt an offer, but an existing receipt must match the offer it heard.
                booking_receipt = pending and pending.receipt and pending.presentation.binding.get("purpose") == "BOOKING"
                can_edit = self._has_booking_playback(turn, snapshot, pending, offer.confirmation) or (
                    evidence_backed and not booking_receipt
                )
                edit_intent = address_intent or (
                    evidence_backed and call.intent == "BOOK" and intent in {"BOOK", "CONTINUE"}
                    and meaning.vehicle.operation in {"KEEP", "SET"} and decision.get("booking_code") is None
                )
                retained_role = None
                if self._structured_dialogue and updates and len(edits) == 1:
                    other = "dropoff" if edits[0][0] == "pickup" else "pickup"
                    if getattr(updates, other).operation == "KEEP":
                        retained_role = other
                speech = (_safe_offer_edit_speech(edit_text, decision, meaning, edits, retained_role=retained_role)
                          if edit_intent and can_edit else None)
                if not (speech and (evidence_backed or _grounded_offer_route_edit(*speech, decision, edits))):
                    call.block_unchanged_offer(snapshot)
                    if interrupted:
                        return {"reply": self._ask_route_roles(snapshot, call, slot=interrupted[1], verify_place=True)}
                    return {"reply": self._clarify_incomplete_route_edit(turn, snapshot, call, decision)}
                latest = tool("read_call", {})
                latest_state = latest["state_snapshot"]
                if (latest["status"] != "ACTIVE" or latest["audio_epoch"] != turn.audio_epoch
                        or latest["context_revision"] != snapshot["context_revision"]
                        or latest_state["current_booking_id"]
                        or latest_state["current_quote_id"] != offer.confirmation["quote_id"]
                        or latest_state["current_confirmation_request_id"] != offer.confirmation["confirmation_request_id"]):
                    call.refresh(latest)
                    return {"reply": _short_error("CONTEXT_CHANGED")}
                call.block_unchanged_offer(snapshot)
                confirmation = offer.confirmation
                if self._judge_booking_addresses(snapshot) or (interrupted and snapshot.get("voice_mode") == "LIVE"):
                    # Withdraw the heard or explicitly displaced offer before calling the map provider.
                    result = self._backend.decline_booking(turn, snapshot["context_revision"],
                                                           confirmation["confirmation_request_id"], confirmation["summary_hash"])
                    if result is not None:
                        return {"reply": self._booking_result(call, result)}
                    snapshot = {**snapshot, "state_snapshot": {
                        **snapshot["state_snapshot"], "current_confirmation_request_id": None,
                    }}
                    state["snapshot"], state["require_no_confirmation"] = snapshot, True
                    call.pending = call.screen_offer = None
                    offer = None
                if interrupted:
                    _, slot = interrupted
                    if not self._verify_offer_place(state, slot, decision[slot],
                                                    snapshot["state_snapshot"]["current_confirmation_request_id"]):
                        return {"reply": self._ask_route_roles(snapshot, call, slot=slot, verify_place=True)}
                instant("graph.decision.grounded_offer_route_edit")
            elif meaning is None or meaning.context_edit_evidence is None:
                pickup, dropoff = (decision.get(field, "") or "" for field in ("pickup", "dropoff"))
                if (meaning is not None and intent in {"BOOK", "CONTINUE"}
                        and meaning.consent.act in {"NONE", "UNCLEAR", "AFFIRM"}
                        and meaning.consent.target in {None, "UNKNOWN", "BOOKING_OFFER"}
                        and meaning.vehicle.operation == "KEEP" and len(pickup.strip()) >= 2 and len(dropoff.strip()) >= 2):
                    instant("graph.booking_retry.unverified_route_pair")
                    return {"reply": self._clarify_incomplete_route_edit(
                        turn, snapshot, call, decision, "Bác muốn đổi tuyến ạ? " + _ASK_ROUTE_ROLES,
                    )}
                if "route_updates" in state and updates is None:
                    call.block_unchanged_offer(snapshot)
                    return {"reply": self._clarify_incomplete_route_edit(turn, snapshot, call, decision)}
                return {"reply": self._respond_to_offer(turn, tool, snapshot, call, quote, offer, meaning)}
            else:
                addresses = [decision[field].strip() for field in ("pickup", "dropoff") if decision.get(field)]
                if (any(len(address) < 2 for address in addresses)
                        or (not addresses and not decision.get("booking_for"))
                        or (addresses and _offer_edit_has_competing_meaning(
                            _without_address_spans(turn.transcript.casefold(), addresses),
                        ))):
                    if "route_updates" in state:
                        call.block_unchanged_offer(snapshot)
                    instant("graph.booking_retry.unresolved_context_edit")
                    return {"reply": self._clarify_incomplete_route_edit(turn, snapshot, call, decision)}
        scoped_edit = call.slot_question is not None and call.slot_question.slot is not None
        decision, clarification, use_stored_route_fields = self._check_route_slots(state)
        if clarification is not None:
            return {"reply": clarification}
        vehicle = meaning.vehicle if meaning and not use_stored_route_fields else None
        if (vehicle and vehicle.operation == "SET" and vehicle.category and vehicle.option_id is None
                and not snapshot["state_snapshot"]["route"]["confirmed"]):
            call.preferred_vehicle = vehicle.category
        selected_before = dict(call.selected)
        updated = self._apply_address_updates(
            state, snapshot, decision, use_stored_route_fields=use_stored_route_fields,
        )
        if isinstance(updated, VoiceReply):
            return {"reply": updated}
        changed = updated["context_revision"] != snapshot["context_revision"]
        snapshot = updated
        newly_selected = next((slot for slot in call.selected if call.selected[slot] != selected_before.get(slot)), None)
        if not changed and not newly_selected and (previous := state.get("address_proposal")):
            return {"reply": self._offer_address(state, previous.role, previous.query, previous.address,
                                                 previous.companion, booking_for=decision.get("booking_for"))}
        if changed or newly_selected or call.unresolved or scoped_edit:
            if ((changed or scoped_edit) and vehicle and vehicle.operation == "SET"
                    and vehicle.category and vehicle.option_id is None):
                call.preferred_vehicle = vehicle.category
            reply = self._route_question(snapshot, call)
            if newly_selected and reply.clarification in {"pickup", "dropoff"} and reply.clarification != newly_selected:
                items = _candidate_sets(snapshot)[newly_selected]
                index = next(index for index, item in enumerate(items)
                             if item["candidate_id"] == call.selected[newly_selected])
                role = "điểm đón" if newly_selected == "pickup" else "điểm đến"
                reply = replace(reply, text=f"Đã chọn {role} {_short_labels(items)[index]}. {reply.text}")
            return {"reply": reply}
        if offer:
            instant("graph.booking_retry.same_context_edit")
            return {"reply": self._booking_question(snapshot, offer.confirmation)}
        route_refused = meaning and (meaning.consent.act, meaning.consent.target) == ("REJECT", "ROUTE")
        if (decision.get("action") == "REJECT" or route_refused) and (vehicle is None or vehicle.operation != "SET"):
            if call.pending and call.pending.presentation.binding["purpose"] == "ROUTE":
                if meaning and meaning.consent.target not in {None, "ROUTE"}:
                    return {"reply": self._route_question(snapshot, call)}
                call.rejected_route = _route_fingerprint(self._route_addresses(snapshot, call.selected, call.unresolved, "BOOK"))
                return {"reply": self._ask_route_roles(snapshot, call, "Bác muốn sửa điểm đón hay điểm đến ạ?")}
            return {"reply": VoiceReply("Bác cho em biết bác muốn thay đổi phần nào nhé.")}
        pending = call.pending
        if pending and pending.presentation.binding["purpose"] != "ROUTE":
            call.pending = pending = None
        if pending:
            binding = pending.presentation.binding
            if any(
                all(item["candidate_id"] != binding[f"{slot}_candidate_id"] for item in items)
                for slot, items in _candidate_sets(snapshot).items()
            ):
                call.pending = pending = None
        editing_vehicle = vehicle is not None and vehicle.operation in {"SET", "UNCLEAR"}
        requested = decision.get("action") == "CONFIRM"
        route_fallback = bool(
            not self._structured_dialogue and pending and pending.receipt and pending.presentation.binding["purpose"] == "ROUTE"
            and decision.get("intent") == "CONTINUE" and decision.get("action") == "CONTINUE"
            and all(decision.get(field) is None for field in (
                "pickup", "dropoff", "booking_for", "candidate_number", "booking_code",
            )) and _normalized_name(turn.transcript) in _ROUTE_CONTINUE_AFFIRMATIVES
        )
        route_then_book = bool(not self._structured_dialogue and meaning and meaning.consent.target in {None, "ROUTE", "ROUTE_SLOTS", "BOOKING_OFFER"}
                               and meaning.consent.act in {"NONE", "AFFIRM"}
                               and _normalized_name(turn.transcript) in {"dung roi dat di", "dung roi dat xe di", "dung tuyen roi dat di"})
        endpoint = (_affirmed_endpoint(turn.transcript, snapshot, binding)
                    if not self._structured_dialogue and pending and requested else None)
        if endpoint and pending.receipt and meaning and meaning.consent.act in {"NONE", "AFFIRM"}:
            route = self._route_question(snapshot, call)
            detail_needed = {"pickup": "điểm đến", "dropoff": "điểm đón"}.get(endpoint, "cả hai điểm")
            return {"reply": replace(route, text=f"Bác xác nhận thêm {detail_needed} giúp em nhé. {route.text}")}
        current_presentation = bool(pending and pending.source[0] == turn.audio_epoch
                                    and pending.source[1] != turn.turn_id
                                    and pending.presentation.revision == snapshot["context_revision"])
        current_ack = bool(current_presentation and pending.receipt)
        native_context = (current_presentation and self._structured_dialogue
                          and native_route_session.get() is not None
                          and not snapshot["state_snapshot"]["route"]["confirmed"])
        scope_matches = bool(meaning and (meaning.consent.act, meaning.consent.target) == ("AFFIRM", "ROUTE"))
        if self._structured_dialogue:
            eligible = (current_ack or native_context) and requested and scope_matches and not editing_vehicle
        else:
            eligible = (current_ack and (requested or route_fallback or route_then_book) and not editing_vehicle
                        and meaning is not None and (route_then_book or meaning.consent.act == "NONE" or scope_matches)
                        and _unqualified_affirmative(
                            turn.transcript, "ROUTE", booking_for=snapshot["state_snapshot"]["booking_for"],
                        ))
        if pending:
            instant("graph.consent.ROUTE", playback_ack=current_ack, requested=requested,
                    route_fallback=route_fallback, editing_vehicle=editing_vehicle, eligible=eligible)
        if eligible:
            receipt = pending.receipt
            if self._structured_dialogue:
                if not self._route_agreement(turn, pending.presentation):
                    return {"reply": VoiceReply(_ROUTE_CORRECTION_QUESTION)}
                current = tool("read_call", {})
                if (call.pending is not pending or pending.receipt != receipt or current["status"] != "ACTIVE"
                        or current["audio_epoch"] != turn.audio_epoch
                        or current["context_revision"] != pending.presentation.revision):
                    return {"reply": _short_error("CONTEXT_CHANGED")}
            # The backend rechecks native ownership and the bound candidates atomically.
            self._backend.confirm(turn, pending.presentation, receipt)
            snapshot = tool("read_call", {})
            call.refresh(snapshot)
        elif self._structured_dialogue and (current_ack or native_context) and requested and not editing_vehicle:
            return {"reply": VoiceReply(_ROUTE_CORRECTION_QUESTION)}
        if call.rejected_route_revision == snapshot["context_revision"]:
            return {"reply": self._ask_route_roles(snapshot, call, "Bác muốn sửa điểm đón hay điểm đến ạ?")}
        if not snapshot["state_snapshot"]["route"]["confirmed"]:
            return {"reply": self._route_question(snapshot, call)}
        may_requote = (decision.get("intent") in {"BOOK", "CONTINUE"}
                       and decision.get("action") not in {"UNCLEAR", "REJECT"})
        return {"reply": self._quote(turn, tool, snapshot, call, None if route_then_book else vehicle,
                                     may_requote=may_requote, retry_requested=decision.get("action") == "RETRY_QUOTE")}

    def _route_agreement(self, turn, presentation):
        if self._verify_route_consent is None:
            instant("graph.route_verification.missing")
            return False
        try:
            with span("graph.route_verification"):
                verdict = self._verify_route_consent(turn.transcript, {
                    "presented_question": _ROUTE_QUESTION,
                    "presented_route": presentation.question,
                })
        except GsmError as error:
            if error.data["code"] != ROUTE_VERIFICATION_UNAVAILABLE:
                raise
            instant("graph.route_verification.unavailable")
            return False
        instant(f"graph.route_verification.{verdict.lower()}" if verdict in {"AUTHORIZE", "DENY", "UNCERTAIN"}
                else "graph.route_verification.invalid")
        return verdict == "AUTHORIZE"

    def _respond_to_offer(self, turn, tool, snapshot, call, quote, offer, meaning):
        confirmation = offer.confirmation
        if meaning is None:
            instant("graph.booking_retry.invalid_meaning")
            return self._clarify_booking(turn, snapshot, call, confirmation)
        consent, vehicle = meaning.consent, meaning.vehicle
        requested = consent.act == "AFFIRM" and consent.target == "BOOKING_OFFER"
        if ((consent.act, consent.target) == ("REJECT", "ROUTE")
                or fullmatch(r"(?:sai tuyến|tuyến (?:này |đó )?sai|không đúng tuyến)(?: rồi)?[.!]?",
                             turn.transcript.casefold().strip())):
            addresses = self._route_addresses(snapshot, call.selected, call.unresolved, "BOOK")
            call.rejected_route = _route_fingerprint(addresses)
            call.rejected_route_revision = snapshot["context_revision"]
            call.block_unchanged_offer(snapshot)
            return self._ask_route_roles(snapshot, call, "Bác muốn sửa điểm đón hay điểm đến ạ?")
        rejected_category = fullmatch(r"(?:(?:tôi|mình) )?không (?:chọn|lấy) (ô tô|xe máy)(?: ạ)?[.!]?",
                                      turn.transcript.casefold().strip())
        if rejected_category or (consent.act == "REJECT" and consent.target in {"VEHICLE", "FARE"} and vehicle.operation != "SET"):
            call.refused_option_offer = confirmation["confirmation_request_id"]
            call.preferred_vehicle = None
            if rejected_category:
                category = "CAR" if rejected_category[1] == "ô tô" else "MOTORBIKE"
                alternatives = [item for item in quote["options"] if item["vehicle_category"] != category]
            elif vehicle.operation == "REFERENCE" and (vehicle.category or vehicle.option_id):
                alternatives = [item for item in quote["options"] if not _vehicle_matches(item, vehicle)]
            elif offer.option:
                alternatives = [item for item in quote["options"] if item["option_id"] != offer.option["option_id"]]
            else:
                alternatives = quote["options"]
            if alternatives:
                return self._vehicle_choices(call, quote, alternatives)
            call.offered_options, call.offered_quote_id = (), quote["quote_id"]
            return VoiceReply("Em chưa có lựa chọn xe khác cho tuyến này. Bác muốn đổi tuyến hay gặp tổng đài viên ạ?",
                              clarification="vehicle")
        if vehicle.operation == "SET":
            if requested:
                instant("graph.booking_retry.conflicting_vehicle_edit")
                return self._clarify_booking(turn, snapshot, call, confirmation,
                                             prefix="Em chưa rõ bác muốn đổi xe hay đặt xe vừa nghe.")
            option = _unique_option(quote, vehicle, structured=self._structured_dialogue)
            if offer.option is None or option is None:
                instant("graph.booking_retry.unresolved_edit")
                return self._vehicle_choices(call, quote)
            if option["option_id"] == offer.option["option_id"]:
                instant("graph.booking_retry.same_option_edit")
                return self._clarify_booking(turn, snapshot, call, confirmation)
            instant("graph.booking_retry.replaced_option")
            return self._prepare_booking(turn, tool, snapshot, call, quote, option)
        if self._structured_dialogue and vehicle.operation == "UNCLEAR" and consent.act == "NONE":
            return self._vehicle_choices(call, quote)
        if consent.target == "BOOKING_OFFER" and consent.act == "REJECT":
            heard_offer = self._has_booking_playback(turn, snapshot, call.pending, confirmation)
            if vehicle.operation == "UNCLEAR" or not booking_offer_declined(turn.transcript, heard_offer=heard_offer):
                return self._clarify_booking(turn, snapshot, call, confirmation,
                                             prefix="Em chưa rõ bác có muốn dừng đặt chuyến này không.")
            return self._stop_request(turn, snapshot, call, offer)
        matching_reference = vehicle.operation == "REFERENCE" and (
            (vehicle.category is None and vehicle.option_id is None)
            or (offer.option is not None and _vehicle_matches(offer.option, vehicle))
        )
        supported_vehicle = vehicle.operation == "KEEP" or matching_reference
        pending = call.pending
        exact_playback = self._has_booking_playback(turn, snapshot, pending, confirmation)
        eligible = requested and exact_playback and supported_vehicle
        instant("graph.consent.BOOKING", playback_ack=exact_playback, requested=requested,
                supported_vehicle=supported_vehicle, eligible=eligible)
        if not eligible:
            return self._clarify_booking(turn, snapshot, call, confirmation)
        if self._verify_booking_consent is None:
            instant("graph.booking_verification.missing")
            return self._clarify_booking(turn, snapshot, call, confirmation)
        try:
            with span("graph.booking_verification"):
                verdict = self._verify_booking_consent(turn.transcript, {
                    "booking_for": snapshot["state_snapshot"]["booking_for"],
                    "presented_question": pending.presentation.question or _BOOKING_QUESTION,
                    "presented_offer": confirmation["spoken_summary"],
                })
        except GsmError as error:
            if error.data["code"] != BOOKING_VERIFICATION_UNAVAILABLE:
                raise
            instant("graph.booking_verification.unavailable")
            return self._clarify_booking(turn, snapshot, call, confirmation)
        if verdict != "AUTHORIZE":
            instant("graph.booking_verification.deny" if verdict == "DENY" else "graph.booking_verification.uncertain")
            return self._clarify_booking(turn, snapshot, call, confirmation)
        instant("graph.booking_verification.authorize")
        current = tool("read_call", {})
        if (current["status"] != "ACTIVE" or current["audio_epoch"] != turn.audio_epoch
                or current["context_revision"] != pending.presentation.revision
                or current["state_snapshot"]["current_confirmation_request_id"] != confirmation["confirmation_request_id"]
                or current["state_snapshot"]["current_quote_id"] != confirmation["quote_id"]):
            instant("graph.booking_verification.stale")
            return _short_error("CONTEXT_CHANGED")
        call.booking_retries = None
        call.unresolved_booking_key = confirmation["confirmation_request_id"]
        try:
            result = self._backend.confirm(turn, pending.presentation, pending.receipt)
        except GsmError as error:
            code = error.data["code"]
            if code != "OPERATION_OUTCOME_UNKNOWN":
                call.unresolved_booking_key = None
            if code in _BOOKING_REQUOTE_ERRORS:
                call.failed_quote_id = confirmation["quote_id"]
            raise
        return self._booking_result(call, result)

    def _stop_request(self, turn, snapshot, call, offer, *, abandon_draft=False):
        if abandon_draft or booking_offer_declined(turn.transcript, heard_offer=False):
            try:
                self._backend.reset_draft(turn, snapshot["context_revision"])
            except GsmError as error:
                if error.data["code"] == "BOOKING_ALREADY_CREATED":
                    return VoiceReply(_BOOKED_REPLY)
                raise
            call.reset_draft_dialogue()
        else:
            confirmation_id = snapshot["state_snapshot"]["current_confirmation_request_id"]
            if confirmation_id:
                confirmation = offer.confirmation if offer else self._backend.confirmation(turn, confirmation_id)
                if confirmation["status"] == "PENDING":
                    result = self._backend.decline_booking(turn, snapshot["context_revision"], confirmation_id,
                                                           confirmation["summary_hash"])
                    if result is not None:
                        return self._booking_result(call, result)
            call.fare = None
            call.rejected_route = call.rejected_route_revision = None
            call.preferred_vehicle = call.address_proposal = call.slot_question = call.pending = None
            call.booking_retries = call.offered_quote_id = None
        call.intent = "BOOK"
        call.booking_stopped = True
        instant("graph.reply.rejected")
        return VoiceReply("Em đã dừng yêu cầu đặt chuyến của bác.")

    @staticmethod
    def _booking_result(call, result):
        if not result.get("booking_code"):
            instant("graph.reply.operation_pending")
            return VoiceReply("Hệ thống đang kiểm tra kết quả đặt xe.")
        call.unresolved_booking_key = None
        voice_audit.note(booking_code=result["booking_code"])
        instant("graph.reply.booking_confirmed")
        # The code is long; the success screen and "Chuyến của tôi" show it, so speech points there.
        completed_id = result.get("booking_id") if result.get("status") == "CONFIRMED" else None
        return VoiceReply(_BOOKED_REPLY, completed_booking_id=completed_id)

    @staticmethod
    def _has_booking_playback(turn, snapshot, pending, confirmation):
        return bool(pending and pending.receipt and (
            pending.source[0] == turn.audio_epoch and pending.source[1] != turn.turn_id
            and pending.presentation.revision == snapshot["context_revision"]
            and pending.presentation.binding.get("purpose") == "BOOKING"
            and pending.presentation.binding.get("confirmation_request_id") == confirmation["confirmation_request_id"]
            and pending.presentation.binding.get("summary_hash") == confirmation["summary_hash"]
        ))

    def _clarify_booking(self, turn, snapshot, call, confirmation, *, prefix=""):
        if not self._has_booking_playback(turn, snapshot, call.pending, confirmation):
            return self._booking_question(snapshot, confirmation)
        if _repeat_target(turn.transcript):
            return self._booking_question(snapshot, confirmation)
        key = (confirmation["confirmation_request_id"], confirmation["summary_hash"])
        if call.booking_retries and call.booking_retries[:2] == key:
            count = call.booking_retries[2] + 1
        else:
            count = 1
        call.booking_retries = (*key, count)
        instant("graph.booking_retry.adaptive", attempt=count)
        if count > 2:
            instant("graph.booking_retry.support_offered")
            return VoiceReply("Em vẫn chưa rõ bác có muốn đặt chuyến này không. "
                              "Bác có thể yêu cầu gặp tổng đài viên để được hỗ trợ.")
        if count == 2:
            prefix += " Nếu bác thấy nút xác nhận trên màn hình, bác có thể dùng nút đó hoặc xác nhận bằng lời."
        reply = self._booking_question(snapshot, confirmation, question=_BOOKING_CLARIFICATION, prefix=prefix)
        return replace(reply, text=f"{prefix.strip()} {_BOOKING_CLARIFICATION}".strip())

    @staticmethod
    def _route_addresses(snapshot, selected_ids, unresolved, mode, declined_places=None, *, hint=True):
        addresses = {}
        route = snapshot["state_snapshot"]["route"]
        candidate_sets = _candidate_sets(snapshot)
        counts = {"pickup_count": min(5, len(candidate_sets.get("pickup", ()))),
                  "dropoff_count": min(5, len(candidate_sets.get("dropoff", ())))}
        slots = sorted(candidate_sets, key=lambda slot: slot not in unresolved)
        for slot in slots:
            items = candidate_sets[slot]
            slot_name, slot_code = ("điểm đón", "pickup") if slot == "pickup" else ("điểm đến", "dropoff")
            if not items:
                candidate_set = snapshot["state_snapshot"]["candidate_sets"][slot]
                if candidate_set and not candidate_set["candidates"]:
                    instant(f"graph.reply.no_{slot_code}_candidates", **counts, offered_count=0)
                    return VoiceReply(
                        f"Em chưa tìm thấy {slot_name} phù hợp. "
                        "Bác cho em xin tên cổng, địa danh gần đó hoặc địa chỉ cụ thể nhé.",
                        clarification=slot, address_not_found=True,
                    )
                instant(f"graph.reply.missing_{slot_code}", **counts, offered_count=0)
                return VoiceReply(f"Bác cho em xin {slot_name} ạ.", clarification=slot)
            selected = next((item for item in items if item["candidate_id"] == selected_ids.get(slot)), None)
            if selected is None and (draft := route.get(slot)):
                # GPS may append the previously chosen draft after new suggestions.
                selected = next((item for item in items if item.get("address") == draft), None)
            items = distinct_places(items)
            gps_suggestion = (slot == "pickup" and mode == "BOOK" and not selected and len(items) == 1
                              and snapshot["state_snapshot"]["booking_for"] == "SELF"
                              and items[0].get("address", {}).get("source") == "DEVICE_LOCATION")
            if slot in unresolved or gps_suggestion or (not selected and len(items) != 1):
                if candidate := _general_candidate(items):
                    return _general_place(snapshot, mode, slot, candidate, declined_places)
                choices = _spoken_choices(items, allow_single=gps_suggestion)
                if not choices:
                    reason = "indistinct_choices" if len(items) > 1 else "needs_detail"
                    instant(f"graph.reply.{slot_code}_{reason}", **counts, offered_count=0)
                    text = f"Bác cho em xin tên hoặc địa chỉ {slot_name} để em tìm lại nhé."
                    if len(items) > 1:
                        label = _spoken_label(items[0]["label"])
                        text = f"Em chưa xác định được vị trí cụ thể của {label}. Bác cho em xin một mốc gần {slot_name} nhé."
                    return VoiceReply(text, clarification=slot)
                instant(f"graph.reply.{slot_code}_choices", **counts, offered_count=len(choices))
                labels = ". ".join(f"Số {item['number']}, {item['spoken_label']}" for item in choices)
                text = f"Bạn chọn {slot_name} nào? {labels}."
                if hint:
                    # How to answer a list is said once per call; later lists stay short.
                    text += " Nói số, tên, hoặc địa chỉ khác để tìm lại."
                if len(choices) < len(items):
                    text += " Nếu có nơi trùng tên, bác nói thêm số nhà hoặc tên cổng giúp em nhé."
                offered = CandidateList(
                    uuid4(), mode, slot, _set_identity(snapshot["state_snapshot"]["candidate_sets"][slot]),
                    tuple(SpokenChoice(item["candidate_id"], item["spoken_label"], item["label"]) for item in choices),
                )
                revision = snapshot["context_revision"]
                if recording_address_diagnostics():
                    places = {item["candidate_id"]: (item.get("address") or {}).get("place_ref") for item in items}
                    candidate_list_event(
                        "offered", slot, list_id=offered.list_id,
                        candidates=[item.candidate_id for item in offered.choices],
                        places=[places.get(item.candidate_id) for item in offered.choices],
                    )
                instant("graph.candidate_list.offered", offered_count=len(choices), context_revision=revision)
                detail("graph.candidate_list.offered", mode=mode, slot=slot, context_revision=revision,
                       offered_count=len(choices), offered_ids=",".join(item.candidate_id for item in offered.choices),
                       list_id=str(offered.list_id))
                return VoiceReply(
                    text, Presentation(revision, {"purpose": "CANDIDATE_LIST"}, candidate_list=offered, question=text),
                    clarification=slot,
                )
            item = selected or items[0]
            addresses[slot] = item
        return addresses

    def _route_question(self, snapshot, call):
        addresses = self._route_addresses(snapshot, call.selected, call.unresolved, "BOOK", call.declined_places, hint=not call.list_hint_spoken)
        if isinstance(addresses, VoiceReply):
            call.list_hint_spoken |= addresses.presentation is not None and bool(addresses.presentation.candidate_list)
            return addresses
        pair = {f"{slot}_candidate_id": address["candidate_id"] for slot, address in addresses.items()}
        binding = route_binding(pair)
        candidate_sets = _candidate_sets(snapshot)
        pickup, dropoff = _spoken_candidate_route(addresses, candidate_sets, booking_for=snapshot["state_snapshot"]["booking_for"])
        text = f"Đón tại {pickup}, đến {dropoff}. {_ROUTE_QUESTION}"
        instant("graph.reply.confirm_route", pickup_count=min(5, len(candidate_sets["pickup"])),
                dropoff_count=min(5, len(candidate_sets["dropoff"])), offered_count=0)
        return VoiceReply(text, Presentation(snapshot["context_revision"], binding, question=text))

    @staticmethod
    def _booking_question(snapshot, confirmation, *, question=_BOOKING_QUESTION, prefix=""):
        binding = {
            "purpose": "BOOKING", "confirmation_request_id": confirmation["confirmation_request_id"],
            "summary_hash": confirmation["summary_hash"],
        }
        instant("graph.reply.confirm_booking")
        summary = confirmation["spoken_summary"]
        separator = " " if summary.rstrip().endswith((".", "!", "?")) else ". "
        return VoiceReply(
            f"{prefix.strip() + ' ' if prefix else ''}{summary}{separator}{question}",
            Presentation(snapshot["context_revision"], binding, question=question),
        )

    def _prepare_booking(self, turn, tool, snapshot, call, quote, option):
        revision = snapshot["context_revision"]
        summary = tool("prepare_summary", {
            "quote_id": quote["quote_id"], "selected_option_id": option["option_id"],
            "expected_context_revision": revision,
        })["data"]
        confirmation_id = str(summary["confirmation_request_id"])
        confirmation = self._backend.screen_booking_confirmation(turn, revision, confirmation_id)
        call.refused_option_offer = None
        call.prepared_option = (confirmation_id, option["option_id"])
        call.preferred_vehicle = option["vehicle_category"]
        return self._booking_question(snapshot, confirmation)

    @staticmethod
    def _quote_snapshot(turn, tool, call, revision):
        current = tool("read_call", {})
        if (current["status"] != "ACTIVE" or current["audio_epoch"] != turn.audio_epoch
                or current["context_revision"] != revision or current["state_snapshot"]["current_booking_id"]):
            raise GsmError(409, "CONTEXT_CHANGED", "Call changed while reading the current quote.", "RESYNC")
        call.refresh(current)
        return current

    def _read_quote(self, turn, quote_id):
        if quote_id is None:
            return None
        try:
            return self._backend.quote(turn, quote_id)
        except GsmError as error:
            if error.status != 404:
                raise
            return None

    def _quote(self, turn, tool, snapshot, call, vehicle, *, may_requote, retry_requested):
        revision = snapshot["context_revision"]
        quote_id = snapshot["state_snapshot"]["current_quote_id"]
        quote = self._read_quote(turn, quote_id)
        expired = quote is not None and quote["status"] == "EXPIRED"
        if quote_id and not call.usable_quote(quote):
            snapshot = self._quote_snapshot(turn, tool, call, revision)
            if (current_quote_id := snapshot["state_snapshot"]["current_quote_id"]) != quote_id:
                quote = self._read_quote(turn, current_quote_id)
                if call.usable_quote(quote):
                    return self._vehicle_choices(call, quote)
            elif quote is None:
                return _short_error("CONTEXT_CHANGED")
        if not call.usable_quote(quote):
            if call.quote_failed_revision == revision and not retry_requested:
                return _quote_recovery()
            if quote_id and not may_requote:
                return _short_error("QUOTE_EXPIRED" if expired else "QUOTE_INVALIDATED")
            expected_quote_id = snapshot["state_snapshot"]["current_quote_id"]
            try:
                quote = tool("quote_ride", {
                    "expected_context_revision": revision, "expected_current_quote_id": expected_quote_id,
                })["data"]
            except GsmError as error:
                if _quote_lookup_failed(error.data["code"]):
                    call.quote_failed_revision = revision
                    return _quote_recovery(error.data["code"])
                if error.data["code"] != "QUOTE_SUPERSEDED":
                    raise
                current = self._quote_snapshot(turn, tool, call, revision)
                current_quote_id = current["state_snapshot"]["current_quote_id"]
                quote = self._read_quote(turn, current_quote_id) if current_quote_id != expected_quote_id else None
                return (self._vehicle_choices(call, quote) if call.usable_quote(quote)
                        else _short_error("CONTEXT_CHANGED"))
        call.quote_failed_revision = None
        options = quote["options"]
        if vehicle and vehicle.operation == "SET":
            matching = _requested_options(options, vehicle, structured=self._structured_dialogue)
        elif vehicle and vehicle.operation == "KEEP" and call.preferred_vehicle:
            matching = [item for item in options if item["vehicle_category"] == call.preferred_vehicle]
        else:
            matching = []
        reply = (self._prepare_booking(turn, tool, snapshot, call, quote, matching[0])
                 if len(matching) == 1 else self._vehicle_choices(call, quote, matching or options))
        return replace(reply, text=f"Báo giá trước đã hết hạn. {reply.text}") if expired else reply

    def _repeat_detail(self, target, snapshot, call, quote, offer):
        asking_price = target in {"bao gia", "gia cuoc", "gia xe", "gia"}
        if call.intent == "BOOK" and target in {"last", "chuyen"} and offer:
            return self._booking_question(snapshot, offer.confirmation)
        if (call.intent == "BOOK" and (asking_price or target == "last") and not offer
                and quote and call.offered_quote_id == quote["quote_id"]):
            return self._repeat_vehicles(call, quote)
        if call.intent == "FARE" and call.fare and call.fare.estimate_given:
            if asking_price or target == "last":
                return VoiceReply(call.fare.spoken_prices)
            snapshot = call.fare.snapshot(snapshot)
        elif asking_price:
            if offer and offer.option:
                option = offer.option
                return VoiceReply(f"{spoken_vehicle(option['vehicle_category'], option['service_name'])} có "
                                  f"{spoken_fare_kind(option.get('fare_basis', ''))} là {spoken_fare_vnd(option['fare_vnd'])}.")
            if offer:
                return VoiceReply(offer.confirmation["spoken_summary"])
            if not quote:
                if snapshot["state_snapshot"]["current_quote_id"]:
                    return _OptionalQuestion("Báo giá trước không còn hiệu lực. " + _REQUOTE_QUESTION)
                route = self._route_question(snapshot, call)
                return replace(route, text="Em sẽ báo giá sau khi bác xác nhận điểm đón và điểm đến. " + route.text)
            return None
        if target not in {"dia chi", "diem don", "diem den", "dia chi diem don", "dia chi diem den", "tuyen"}:
            return None
        slots = ("pickup", "dropoff")
        if target.endswith("diem don"):
            slots = ("pickup",)
        elif target.endswith("diem den"):
            slots = ("dropoff",)
        if listed := _active_list(snapshot, call, _address_clarification(snapshot, call)):
            if listed.slot in slots:
                return _recall_candidate_list("", snapshot, call, interpreted=True)
        if (len(slots) == 2 and call.intent == "BOOK" and call.pending
                and call.pending.presentation.binding["purpose"] == "ROUTE"):
            return self._route_question(snapshot, call)
        fare = call.fare if call.intent == "FARE" else None
        labels = []
        for slot in slots:
            items = _candidate_sets(snapshot)[slot]
            selected = fare.selected if fare else call.selected
            draft = snapshot["state_snapshot"]["route"].get(slot)
            item = next((item for item in items if item["candidate_id"] == selected.get(slot)
                         or (draft and item.get("address") == draft)), None)
            address = (quote or {}).get(slot) if not fare else None
            if item is None and len(items) == 1:
                item = items[0]
            label = (address or {}).get("display_address") or (item or {}).get("label")
            if label and slot == "pickup":
                label = spoken_pickup_label(label, address or (item or {}).get("address"),
                                            snapshot["state_snapshot"]["booking_for"])
            role = "Điểm đón" if slot == "pickup" else "Điểm đến"
            if label:
                label = _spoken_label(label)
                spoken_address.note(address or (item or {}).get("address"), label)
            labels.append(f"{role} là {label}." if label else f"Em chưa xác định được {role.lower()}.")
        if quote and not offer and not fare:
            return VoiceReply(" ".join(labels) + " Bác muốn chọn xe nào ạ?", clarification="vehicle")
        if offer:
            labels.append("Bác muốn nghe lại cả chuyến trước khi đặt không ạ?")
        elif not fare and call.pending and call.pending.presentation.binding["purpose"] == "ROUTE":
            labels.append("Bác muốn em đọc lại cả tuyến để xác nhận không ạ?")
        else:
            return VoiceReply(" ".join(labels))
        return _OptionalQuestion(" ".join(labels))

    def _repeat_vehicles(self, call, quote):
        if call.refused_option_offer and not call.offered_options:
            return VoiceReply("Em chưa có lựa chọn xe khác cho tuyến này. Bác muốn đổi tuyến hay gặp tổng đài viên ạ?",
                              clarification="vehicle")
        options = [item for item in quote["options"] if item["option_id"] in call.offered_options]
        return self._vehicle_choices(call, quote, options)

    @staticmethod
    def _vehicle_choices(call, quote, options=None):
        options = quote["options"] if options is None else options
        call.offered_quote_id = quote["quote_id"]
        call.offered_options = tuple(option["option_id"] for option in options)
        if not options:
            instant("graph.reply.no_vehicle_options", option_count=0)
            return VoiceReply("Chưa có xe phù hợp với tuyến này.")
        prices = []
        kinds = {spoken_fare_kind(item.get("fare_basis", "")) for item in options}
        shared_kind = kinds.pop() if len(kinds) == 1 else None
        for item in options:
            vehicle = spoken_vehicle(item["vehicle_category"], item.get("service_name"))
            # Rounded to compare options quickly; the booking readback before consent reads the exact fare.
            fare = spoken_fare_approx(item["fare_vnd"]).removesuffix(" nghìn đồng") + (
                " nghìn" if item["fare_vnd"] >= 1_000 else "")
            kind = "" if shared_kind else f", {spoken_fare_kind(item.get('fare_basis', ''))} khoảng"
            minutes = max(1, (item["eta_s"] + 59) // 60)
            prices.append(f"{vehicle[:1].upper()}{vehicle[1:]}{kind} {fare}, đón sau {minutes} phút.")
        text = (f"{shared_kind[:1].upper()}{shared_kind[1:]} khoảng: " if shared_kind else "") + " ".join(prices)
        categories = {item["vehicle_category"] for item in options}
        if categories == {"CAR", "MOTORBIKE"} and len(options) == 2:
            choice = "chọn xe máy hay ô tô ạ?"
        elif len(options) > 1:
            # The options were just named one by one; do not list them a second time.
            choice = "chọn loại nào ạ?"
        else:
            choice = "chọn dịch vụ nào ạ?"
        instant("graph.reply.vehicle_choices", option_count=min(4, len(options)))
        return VoiceReply(f"{text} Bác {choice}", clarification="vehicle")
