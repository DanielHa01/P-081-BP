"""Read-only assessment of VietMap voice address candidates."""

import json
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from functools import partial
from pathlib import Path

from src.agents import gsm_voice_understanding
from src.agents.pii import PiiMask
from src.agents.route_slot_checker import check_route_slots
from src.agents.voice_address_recovery import access_point
from src.config import get_settings
from src.gsm import providers, vietmap
from src.gsm.address_labels import normalized_label
from src.gsm.auth import GsmError
from src.gsm.provider_http import provider_error
from src.observability import semantic
from src.observability.runtime import map_judge_verdict, recording_address_diagnostics
from src.services.voice_booking import timing
from src.services.voice_booking.groq import structured_payload
from src.services.voice_booking.jev import MODEL as JEV_MODEL
from src.services.voice_booking.jev import JevClient
from src.services.voice_booking.support import record_nlu_request

_ROLES = ("pickup", "dropoff")
_ACTIONS = ("PROPOSE", "ASK", "NO_MATCH", "KEEP")
_STATUSES = ("ASSESS", "UNCLEAR", "KEEP")
_FITS = ("MATCH", "OTHER")
_JEV_STATUS = {"ASSESS": "The requested role is interpretable, even when no candidate fits.",
               "UNCLEAR": "The desired endpoint is ambiguous or conflicting.",
               "KEEP": "The customer did not request a change to this endpoint."}
_JEV_FIT = {"MATCH": "The candidate satisfies the requested place and all explicit details.",
            "OTHER": "A different place, missing detail, or a place ruled out by the customer."}
_PROMPT = Path(__file__).with_name("voice_address_judge_prompt.md").read_text(encoding="utf-8")
# Separate from the graph's pickup/dropoff workers, which can wait for Place here.
# All requests still use the shared map transport's concurrency limit.
_PLACE_WORKERS = ThreadPoolExecutor(max_workers=4, thread_name_prefix="gsm-place")


class _InvalidAssessmentError(ValueError):
    """A completed judge message did not satisfy the assessment schema."""


class _UnexpectedAssessmentRootError(_InvalidAssessmentError):
    """A completed judge message did not return the requested endpoint keys."""


def _object(fields):
    return {"type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}


def _schema(data):
    return _object({role: _object({
        "status": {"type": "string", "enum": list(_STATUSES)},
        "matches": _object({item["id"]: {"type": "string", "enum": list(_FITS)}
                            for item in endpoint["candidates"]}),
    }) for role, endpoint in data["endpoints"].items()})


def _address_tokens(text):
    return [word for word in normalized_label(text).split() if word not in {"so", "pho", "duong"}]


def _numbered_query_is_grounded(transcript, query):
    """Keep leading numeric tokens on an address explicitly linked to the spoken street."""
    spoken, proposed = _address_tokens(transcript), _address_tokens(query)
    if not proposed:
        return False
    leading_number = proposed[0][0].isdigit()
    occurrences = [
        index
        for index in range(len(spoken) - len(proposed) + 1)
        if spoken[index:index + len(proposed)] == proposed
    ]
    if not occurrences:
        return not any(word[0].isdigit() for word in (*proposed, *spoken))
    return not any(
        index > 0 and (spoken[index - 1][0].isdigit()
                       or (leading_number and spoken[index - 1] in {"ngo", "ngach", "hem"}))
        for index in occurrences
    )


def _autocomplete(role, query):
    records = vietmap._records(vietmap._get("autocomplete", {"text": query, "display_type": 5}))[:10]
    candidates, references = [], {}
    seen = set()
    for item in records:
        reference, label = item.get("ref_id"), item.get("display")
        if not isinstance(label, str) or not label.strip() or not vietmap._valid_ref(reference) or reference in seen:
            continue
        id_ = f"{role}-{len(candidates) + 1}"
        name = item.get("name")
        candidates.append({"id": id_, "label": label.strip()[:500],
                           "name": name[:300] if isinstance(name, str) else None})
        references[id_] = item
        seen.add(reference)
    return candidates, references


def _validated_verdict(result, references):
    if not isinstance(result, dict) or set(result) != set(_ROLES):
        return None
    for role, item in result.items():
        if not isinstance(item, dict) or set(item) != {"action", "ids"}:
            return None
        action, ids = item["action"], item["ids"]
        if (action not in _ACTIONS or not isinstance(ids, list) or not all(isinstance(id_, str) for id_ in ids)
                or len(ids) > 3 or len(set(ids)) != len(ids) or set(ids) - references[role].keys()
                or (action == "PROPOSE" and len(ids) != 1) or (action in {"NO_MATCH", "KEEP"} and ids)):
            return None
    return result


def _verify_place(lookup, verdict, references):
    reads = []
    for id_ in verdict["ids"]:
        record = references[id_]
        reads.append((id_, _PLACE_WORKERS.submit(
            copy_context().run, vietmap.resolve, record["ref_id"], lookup["query"], autocomplete=record,
        )))

    addresses = []
    for id_, read in reads:
        try:
            address = read.result()
        except GsmError as error:
            lookup["rejected"].append({"id": id_, "reason": error.data["code"]})
            continue
        except BaseException:
            for _, pending in reads:
                pending.cancel()
            raise
        if not providers.in_bounds(address["location"]):
            lookup["rejected"].append({"id": id_, "reason": "OUTSIDE_SERVICE_AREA"})
            continue
        lookup["verified"].append({"id": id_, "label": address["display_address"], "location": address["location"]})
        addresses.append(address)
    return addresses


def analyze_addresses(transcript, interpretation, judge):
    """Expose each stage on a fresh transcript without a call or any durable state."""
    return judge_addresses(transcript, interpretation, judge)[0]


def judge_addresses(transcript, interpretation, judge):
    """Assess raw suggestions and verify the shortlisted Place results."""
    intent = interpretation.get("intent")
    endpoints, references = {}, {}
    updates = interpretation.get("route_updates")
    for role in _ROLES:
        lookup = endpoints[role] = {"query": None, "candidates": [], "judge": None, "verified": [],
                                    "rejected": [], "error": None}
        references[role] = {}
        update = updates.get(role) if isinstance(updates, dict) else None
        if intent not in ("BOOK", "FARE", "CONTINUE") or not isinstance(update, dict):
            continue
        query = update.get("query")
        if update.get("operation") != "SET" or not isinstance(query, str) or not 2 <= len(query.strip()) <= 500:
            continue
        lookup["query"] = query.strip()
        if not _numbered_query_is_grounded(transcript, lookup["query"]):
            lookup["error"] = "HOUSE_NUMBER_UNGROUNDED"
            continue
        try:
            lookup["candidates"], references[role] = _autocomplete(role, lookup["query"])
        except GsmError as error:
            lookup["error"] = error.data["code"]
    report = {"intent": intent, "endpoints": endpoints, "judge_error": None}
    addresses = {role: [] for role in _ROLES}
    if not any(references.values()):
        return report, addresses
    data = {
        "utterance": transcript, "service_region": get_settings().gsm_service_region,
        "endpoints": {role: {key: lookup[key] for key in ("query", "candidates")}
                      for role, lookup in endpoints.items()},
    }
    try:
        verdict = _validated_verdict(judge(data), references)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError) as error:
        if isinstance(error, _UnexpectedAssessmentRootError):
            report["judge_error_detail"] = "UNEXPECTED_ASSESSMENT_ROOT"
        elif isinstance(error, _InvalidAssessmentError):
            report["judge_error_detail"] = "INVALID_ASSESSMENT"
        verdict = None
    if verdict is None:
        report["judge_error"] = "JUDGE_INVALID_RESPONSE"
        if recording_address_diagnostics():
            for role, records in references.items():
                if records:
                    map_judge_verdict(role, "INVALID", [vietmap.place_ref(item["ref_id"]) for item in records.values()], [])
        return report, addresses
    for role, lookup in endpoints.items():
        assessment, records = verdict[role], references[role]
        lookup["judge"] = assessment
        addresses[role] = _verify_place(lookup, assessment, records)
        if records and recording_address_diagnostics():
            places = {key: vietmap.place_ref(item["ref_id"]) for key, item in records.items()}
            map_judge_verdict(
                role, assessment["action"], list(places.values()), [places[key] for key in assessment["ids"]],
                [address.get("place_ref") for address in addresses[role]],
            )
    return report, addresses


def _judge(client, data):
    active = {role: endpoint for role, endpoint in data["endpoints"].items() if endpoint["candidates"]}
    mask = PiiMask()
    request = mask.apply({**data, "endpoints": active})
    if mask.counts:
        timing.instant("graph.map_judge.pii_masked", **{kind.lower(): count for kind, count in mask.counts.items()})
    if isinstance(client, JevClient):
        return _judge_jev(client, data, jev_payload(request))
    schema = _schema(request)
    correction = "\nReturn the assessment instance only. Top-level keys must be exactly: " + ", ".join(active)
    correction += ". Fill status and one MATCH or OTHER per supplied ID. Omit schema, properties and required wrappers."
    for last_attempt in (False, True):
        if last_attempt:
            timing.instant("graph.map_judge.retry")
        record_nlu_request(client.ledger)
        payload = structured_payload(client.model, prompt=_PROMPT + (correction if last_attempt else ""), data=request,
                                     name="map_candidate_judgment", schema=schema, max_tokens=768)
        with timing.span("graph.map_judge.request"):
            response = gsm_voice_understanding.post_completion(client, payload)
            if response.status_code != 200:
                timing.instant("graph.map_judge.http_error", status_code=response.status_code)
                raise ValueError("Judge provider did not complete")
        choices = response.json()["choices"]
        if len(choices) != 1 or choices[0].get("finish_reason") != "stop":
            timing.instant("graph.map_judge.incomplete")
            raise ValueError("Expected one complete decision")
        try:
            with timing.span("graph.map_judge.parse"):
                result = json.loads(choices[0]["message"]["content"],
                                    object_pairs_hook=gsm_voice_understanding._unique_object)
                if not isinstance(result, dict) or result.keys() != active.keys():
                    raise _UnexpectedAssessmentRootError("Unknown endpoint in candidate assessment")
                result.update({role: {"status": "KEEP", "matches": {}} for role in _ROLES if role not in active})
                verdict = _candidate_verdict(result, data)
                semantic.parse_result("map_judge", ok=True, parsed=result)
                return verdict
        except (ValueError, TypeError, KeyError) as error:
            semantic.parse_result("map_judge", ok=False, error=error)
            timing.instant("graph.map_judge.invalid_assessment", retried=last_attempt)
            if last_attempt:
                if isinstance(error, _UnexpectedAssessmentRootError):
                    raise
                raise _InvalidAssessmentError("Invalid completed map assessment") from error


def jev_payload(state):
    """Build the System One Choice questions for the active map endpoints."""
    questions = {}
    active = {role: endpoint for role, endpoint in state["endpoints"].items() if endpoint["candidates"]}
    for role, endpoint in active.items():
        questions[role] = {"type": "choice", "criteria": _JEV_STATUS,
                           "instructions": f"Based on the utterance, what is the status of the {role}?"}
        for candidate in endpoint["candidates"]:
            key = candidate["id"]
            questions[key] = {"type": "choice", "criteria": _JEV_FIT,
                              "instructions": f"For the {role}, does candidate {key} satisfy the utterance? "
                                              "Apply the address assessment rules in the state."}
    return {"model": JEV_MODEL, "state": {**state, "endpoints": active, "assessment_rules": _PROMPT},
            "questions": questions}


def jev_verdict(state, payload, result):
    """Validate every Choice answer and apply the existing map decision rules."""
    answers = result["answers"]
    if not isinstance(answers, dict) or answers.keys() != payload["questions"].keys():
        raise ValueError("Missing or unexpected Jev answers")
    values = {}
    for key, question in payload["questions"].items():
        answer = answers[key]
        if (not isinstance(answer, dict) or answer["type"] != "choice"
                or not isinstance(answer["choice"], str) or answer["choice"] not in question["criteria"]):
            raise ValueError("Invalid Jev choice")
        values[key] = answer["choice"]
    assessments = {
        role: {"status": values.get(role, "KEEP"),
               "matches": {item["id"]: values[item["id"]] for item in endpoint["candidates"]}}
        for role, endpoint in state["endpoints"].items()
    }
    return _candidate_verdict(assessments, state)


def _judge_jev(client, data, payload):
    for last_attempt in (False, True):
        if last_attempt:
            timing.instant("graph.map_judge.retry")
        with timing.span("graph.map_judge.request"):
            response = client.post(payload)
        try:
            with timing.span("graph.map_judge.parse"):
                answers = response.json(object_pairs_hook=gsm_voice_understanding._unique_object)
                verdict = jev_verdict(data, payload, answers)
                semantic.parse_result("map_judge", ok=True, parsed=answers)
                return verdict
        except (ValueError, TypeError, KeyError) as error:
            semantic.parse_result("map_judge", ok=False, error=error)
            timing.instant("graph.map_judge.invalid_assessment", retried=last_attempt)
            if last_attempt:
                raise _InvalidAssessmentError("Invalid completed map assessment") from error


def _candidate_verdict(result, data):
    """Build a shortlist only after the judge accounts for every returned ID."""
    if not isinstance(result, dict) or set(result) != set(_ROLES):
        raise ValueError("Expected both endpoint roles")
    verdict = {}
    for role in _ROLES:
        assessment = result[role]
        if not isinstance(assessment, dict) or assessment.keys() != {"status", "matches"}:
            raise ValueError("Malformed endpoint assessment")
        status, matches = assessment["status"], assessment["matches"]
        expected = [item["id"] for item in data["endpoints"][role]["candidates"]]
        if status not in _STATUSES or not isinstance(matches, dict) or matches.keys() != set(expected):
            raise ValueError("Incomplete candidate assessment")
        if any(fit not in _FITS for fit in matches.values()):
            raise ValueError("Invalid candidate assessment")
        selected = [id_ for id_ in expected if matches[id_] == "MATCH"]
        if status == "KEEP":
            action, selected = "KEEP", []
        elif status == "UNCLEAR":
            action, selected = "ASK", []
        elif len(selected) > 1:
            action = "ASK"
        else:
            action = "PROPOSE" if selected else "NO_MATCH"
        verdict[role] = {"action": action, "ids": selected[:vietmap.MAX_RESOLUTIONS]}
    return verdict


def checked_lookup(client, transcript, role, query, *, assess=judge_addresses):
    """Return verified exact candidates or a same-venue alternative for one role."""
    candidate = {"intent": "BOOK", "route_updates": {role: {"operation": "SET", "query": query}}}
    report, addresses = assess(transcript, candidate, partial(_judge, client))
    result = report["endpoints"][role]
    if report["judge_error"] or (result["error"] and result["error"] != "HOUSE_NUMBER_UNGROUNDED"):
        timing.instant("graph.map_judge.lookup_failed", code=report["judge_error"] or result["error"])
        if not result["error"] and report.get("judge_error_detail") in {"UNEXPECTED_ASSESSMENT_ROOT", "INVALID_ASSESSMENT"}:
            raise GsmError(503, "ADDRESS_JUDGE_INVALID_FORMAT", "Invalid address assessment.", "CLARIFY")
        raise provider_error(result["error"] or "PROVIDER_UNAVAILABLE")
    choices = addresses[role]
    verdict = result["judge"]
    provider_failures = {item["reason"] for item in result.get("rejected", [])} - {
        "CANDIDATE_INVALID", "OUTSIDE_SERVICE_AREA", "OUTSIDE_VIETNAM", "LOCATION_UNVERIFIED", "ADDRESS_NUMBER_UNVERIFIED",
    }
    if provider_failures:
        timing.instant("graph.map_judge.place_failed")
        raise provider_error()
    if gate := access_point(query):
        identifier, venue = gate
        if not venue:
            return [], None
        # NLU may omit a locality actually spoken for this endpoint.
        spoken = getattr(check_route_slots(transcript, {}), role)
        stated = access_point(spoken) if spoken else None
        if stated and stated[0] == identifier and normalized_label(stated[1]).startswith(normalized_label(venue) + " "):
            venue = stated[1]
        exact = [address for address in choices
                 if (found := access_point(address["display_address"])) and found[0] == identifier
                 and vietmap.same_named_venue(venue, found[1])]
        if exact:
            return ([], None) if verdict and verdict["action"] == "ASK" and len(exact) < 2 else (exact, None)
        fallback = next((address for address in choices if not access_point(address["display_address"])
                         and vietmap.same_named_venue(venue, address["display_address"])), None)
        if fallback:
            return [], fallback
        # An empty successful autocomplete has no judge verdict.
        gate_missing = verdict["action"] == "NO_MATCH" if verdict else not result["candidates"]
        if result["error"] or not gate_missing:
            return [], None
        alternatives = vietmap.search(venue, require_relevance=True)
        fallback = next((address for address in alternatives
                         if not access_point(address["display_address"])
                         and vietmap.same_named_venue(venue, address["display_address"])), None)
        return [], fallback
    if verdict and verdict["action"] == "ASK" and len(choices) < 2:
        choices = []
    timing.instant("graph.map_judge.shortlist", candidate_count=len(result["candidates"]), kept_count=len(choices))
    return choices, None
