"""Internal contract for evidence-grounded ride-service interpretation."""

from dataclasses import dataclass
from typing import Literal, get_args
from unicodedata import normalize
from uuid import UUID

from src.agents.route_slot_checker import supports_route_query
from src.agents.voice_address_recovery import spoken_gate_query
from src.gsm.address_labels import normalized_label

INTERPRETATION_UNAVAILABLE = "VOICE_INTERPRETATION_UNAVAILABLE"
BOOKING_VERIFICATION_UNAVAILABLE = "VOICE_BOOKING_VERIFICATION_UNAVAILABLE"
ROUTE_VERIFICATION_UNAVAILABLE = "VOICE_ROUTE_VERIFICATION_UNAVAILABLE"

ConsentAct = Literal["NONE", "AFFIRM", "REJECT", "CONDITIONAL", "UNCLEAR"]
ConsentTarget = Literal["BOOKING_OFFER", "ROUTE", "ROUTE_SLOTS", "FARE", "VEHICLE", "UNKNOWN"]
VehicleOperation = Literal["KEEP", "REFERENCE", "SET", "UNCLEAR"]
VehicleCategory = Literal["CAR", "MOTORBIKE"]
AddressOperation = Literal["KEEP", "SET", "SELECT", "UNCLEAR", "CHECK", "SEARCH", "USE_DEVICE_LOCATION"]
AddressResolution = Literal["REPLACE", "REFINE"]
DialogueControl = Literal["CONTINUE", "RESTART", "PAUSE", "STOP", "REJECT_PROPOSAL",
                          "REPEAT_ROUTE", "REPEAT_PICKUP", "REPEAT_DROPOFF", "REPEAT_FARE"]


@dataclass(frozen=True)
class BookingConsent:
    """A customer act tied to the thing the customer addressed."""

    act: ConsentAct
    target: ConsentTarget | None
    evidence: str | None


@dataclass(frozen=True)
class VehicleUpdate:
    """A mention or request grounded in the current customer turn."""

    operation: VehicleOperation
    category: VehicleCategory | None
    option_id: str | None
    evidence: str | None


@dataclass(frozen=True)
class BookingMeaning:
    """The validated portion of a turn used by booking policy."""

    consent: BookingConsent
    vehicle: VehicleUpdate
    context_edit_evidence: str | None


@dataclass(frozen=True)
class AddressUpdate:
    """A route operation grounded in one role of the current customer turn."""

    operation: AddressOperation
    query: str | None
    number: int | None
    name: str | None
    evidence: str | None
    menu_number: int | None = None
    resolution: AddressResolution | None = None


@dataclass(frozen=True)
class RouteUpdates:
    """Independent updates to the pickup and dropoff roles."""

    pickup: AddressUpdate
    dropoff: AddressUpdate


def _enum(values, *, nullable=False):
    options = list(get_args(values))
    if nullable:
        return {"type": ["string", "null"], "enum": [*options, None]}
    return {"type": "string", "enum": options}


def _object(properties):
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


_NULLABLE_TEXT = {"type": ["string", "null"]}
_CONSENT = {
    "act": _enum(ConsentAct),
    "target": _enum(ConsentTarget, nullable=True),
    "evidence": _NULLABLE_TEXT,
}
_VEHICLE = {
    "operation": _enum(VehicleOperation),
    "category": _enum(VehicleCategory, nullable=True),
    "option_id": _NULLABLE_TEXT,
    "evidence": _NULLABLE_TEXT,
}

_ADDRESS_UPDATE = {
    "operation": {"type": "string", "enum": [op for op in get_args(AddressOperation)
                                              if op not in {"SEARCH", "USE_DEVICE_LOCATION"}]},
    "query": _NULLABLE_TEXT,
    "number": {"type": ["integer", "null"]},
    "name": _NULLABLE_TEXT,
    "evidence": _NULLABLE_TEXT,
}
_ADDRESS_UPDATE["menu_number"] = {"type": ["integer", "null"]}
_ROUTE_UPDATES = {role: _object(_ADDRESS_UPDATE) for role in ("pickup", "dropoff")}
_INVALID_ADDRESS_UPDATE = AddressUpdate("UNCLEAR", None, None, None, None)


SCHEMA = _object({
    "intent": _enum(Literal["CONTINUE", "BOOK", "FARE", "LOOKUP", "REBOOK", "HANDOFF", "OTHER"]),
    "action": _enum(Literal["CONTINUE", "CONFIRM", "REJECT", "UNCLEAR", "RECALL_CHOICES",
                            "ACCEPT_ADDRESS_PROPOSAL", "RETRY_QUOTE"]),
    "utterance_evidence": {"type": "string"},
    "booking_for": _enum(Literal["SELF", "OTHER"], nullable=True),
    "booking_code": _NULLABLE_TEXT,
    "booking_consent": _object(_CONSENT),
    "vehicle_update": _object(_VEHICLE),
    "offer_context_edit": _NULLABLE_TEXT,
    "route_updates": _object(_ROUTE_UPDATES),
})

STRUCTURED_SCHEMA = _object({
    **SCHEMA["properties"],
    "action": {**SCHEMA["properties"]["action"], "enum": [*SCHEMA["properties"]["action"]["enum"], "SELECT"]},
    "dialogue_control": _enum(DialogueControl),
    "route_updates": _object({
        role: _object({**_ADDRESS_UPDATE, "operation": {"type": "string", "enum": [
                           op for op in get_args(AddressOperation) if role == "pickup" or op != "USE_DEVICE_LOCATION"
                       ]},
                       "resolution": _enum(AddressResolution, nullable=True)})
        for role in _ROUTE_UPDATES
    }),
})


def _normalized(text: str) -> str:
    return normalize("NFC", text).casefold()


def _evidence_matches(evidence: object, transcript: str, *, whole_turn: bool = False) -> bool:
    if evidence is None:
        return True
    if not isinstance(evidence, str) or not evidence.strip() or len(evidence) > 2000:
        return False
    normalized = _normalized(evidence)
    if whole_turn:
        return normalized.strip() == transcript.strip()
    return normalized in transcript


def _canonical_option(option_id: object) -> bool:
    if option_id is None:
        return True
    if not isinstance(option_id, str) or len(option_id) != 36:
        return False
    try:
        return str(UUID(option_id)) == option_id
    except ValueError:
        return False


def _decode_consent(raw: object, transcript: str) -> BookingConsent | None:
    if not isinstance(raw, dict) or raw.keys() != _CONSENT.keys():
        return None
    act, target, evidence = raw["act"], raw["target"], raw["evidence"]
    if act not in _CONSENT["act"]["enum"] or target not in _CONSENT["target"]["enum"]:
        return None
    whole_turn = act == "AFFIRM" and target == "BOOKING_OFFER"
    if not _evidence_matches(evidence, transcript, whole_turn=whole_turn):
        return None
    if act == "NONE" and (target is not None or evidence is not None):
        return None
    if act in ("AFFIRM", "REJECT", "CONDITIONAL") and (target is None or evidence is None):
        return None
    return BookingConsent(act, target, evidence)


def decode_vehicle_update(raw: object, transcript: str) -> VehicleUpdate | None:
    """Validate a vehicle update independently from any consent or route statement."""
    if not isinstance(raw, dict) or raw.keys() != _VEHICLE.keys():
        return None
    operation, category, option_id, evidence = raw["operation"], raw["category"], raw["option_id"], raw["evidence"]
    if operation not in _VEHICLE["operation"]["enum"] or category not in _VEHICLE["category"]["enum"]:
        return None
    if not _canonical_option(option_id) or not _evidence_matches(evidence, _normalized(transcript)):
        return None
    has_identity = category is not None or option_id is not None
    if operation in ("KEEP", "UNCLEAR") and has_identity:
        return None
    if operation == "KEEP" and evidence is not None:
        return None
    if operation in ("REFERENCE", "SET") and evidence is None:
        return None
    if operation == "SET" and not has_identity:
        return None
    return VehicleUpdate(operation, category, option_id, evidence)


def decode_booking_meaning(raw: object, transcript: str) -> BookingMeaning | None:
    """Decode the migrated fields and check their evidence against the current turn.

    Whole-turn evidence for booking assent prevents truncation. It cannot detect
    a model's incorrect interpretation of a complete turn.
    """
    if not isinstance(raw, dict):
        return None
    text = _normalized(transcript)
    consent = _decode_consent(raw.get("booking_consent"), text)
    vehicle = decode_vehicle_update(raw.get("vehicle_update"), transcript)
    context_edit = raw.get("offer_context_edit")
    if consent is None or vehicle is None or not _evidence_matches(context_edit, text):
        return None
    return BookingMeaning(consent, vehicle, context_edit)


def _address_excerpt(value: object, source: str, limit: int, *, minimum: int = 1) -> bool:
    return (
        isinstance(value, str) and minimum <= len(value) <= limit and value == value.strip()
        and value in source
    )


def _decode_address_update(raw: object, transcript: str, slot: str, *, judged: bool = False,
                           structured: bool = False) -> AddressUpdate:
    fields = _ADDRESS_UPDATE.keys() - {"menu_number"}
    if structured:
        fields |= {"resolution"}
    if not isinstance(raw, dict) or raw.keys() - {"menu_number"} != fields:
        return _INVALID_ADDRESS_UPDATE
    operation = raw["operation"]
    query, number, name, evidence = raw["query"], raw["number"], raw["name"], raw["evidence"]
    if operation not in get_args(AddressOperation) or (operation in {"SEARCH", "USE_DEVICE_LOCATION"} and not structured):
        return _INVALID_ADDRESS_UPDATE
    resolution = raw.get("resolution")
    if structured and (resolution not in get_args(AddressResolution) if operation in {"SET", "SEARCH"}
                       else resolution is not None):
        return _INVALID_ADDRESS_UPDATE
    menu_number = raw.get("menu_number")
    if menu_number is not None and (
        operation != "SELECT" or type(menu_number) is not int or menu_number < 1
        or (name is None and (not structured or number != menu_number))
    ):
        return _INVALID_ADDRESS_UPDATE
    if evidence is not None and not _address_excerpt(evidence, transcript, 2000):
        return _INVALID_ADDRESS_UPDATE
    if structured and operation == "KEEP":
        # A quoted acknowledgement does not change the retained endpoint.
        evidence = None
    if operation in {"CHECK", "SEARCH"}:
        if (number is not None or name is not None or evidence is None
                or not _address_excerpt(query, evidence, 500, minimum=2)):
            return _INVALID_ADDRESS_UPDATE
    elif operation == "SET":
        if number is not None or name is not None or evidence is None:
            return _INVALID_ADDRESS_UPDATE
        if not _address_excerpt(query, evidence, 500, minimum=2):
            return _INVALID_ADDRESS_UPDATE
        if judged:
            # The judge verifies the role against the utterance, but may only search spoken text.
            if not normalized_label(query):
                return _INVALID_ADDRESS_UPDATE
        elif not supports_route_query(transcript, slot, query, evidence):
            return _INVALID_ADDRESS_UPDATE
        if not structured:
            query = spoken_gate_query(query, transcript)
            if not query:
                return _INVALID_ADDRESS_UPDATE
    elif operation == "USE_DEVICE_LOCATION":
        if slot != "pickup" or evidence is None or any(value is not None for value in (query, number, name)):
            return _INVALID_ADDRESS_UPDATE
    elif operation == "SELECT":
        if query is not None or evidence is None or (number is None and name is None):
            return _INVALID_ADDRESS_UPDATE
        if number is not None and (type(number) is not int or number < 1):
            return _INVALID_ADDRESS_UPDATE
        if name is not None and not _address_excerpt(name, evidence, 500):
            return _INVALID_ADDRESS_UPDATE
    elif any(value is not None for value in (query, number, name)) or (operation == "KEEP" and evidence is not None):
        return _INVALID_ADDRESS_UPDATE
    return AddressUpdate(operation, query, number, name, evidence, menu_number, resolution)


def decode_route_updates(raw: object, transcript: str, *, judged: bool = False,
                         structured: bool = False) -> RouteUpdates | None:
    """Validate the route container and preserve any valid sibling of a malformed role.

    Workflow resolves SELECT references against the presented candidates.
    """
    if not isinstance(raw, dict) or not isinstance(updates := raw.get("route_updates"), dict):
        return None
    if updates.keys() != _ROUTE_UPDATES.keys():
        return None
    return RouteUpdates(
        pickup=_decode_address_update(updates["pickup"], transcript, "pickup", judged=judged, structured=structured),
        dropoff=_decode_address_update(updates["dropoff"], transcript, "dropoff", judged=judged, structured=structured),
    )
