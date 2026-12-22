"""Strict dispatch and short-lived backend authority, independent of RTC SDK."""

import json
from dataclasses import dataclass
from uuid import UUID


class InvalidScopeError(ValueError):
    """Invalid or lost authority; messages contain no remote response material."""


@dataclass(frozen=True)
class Scope:
    contract_version: str
    call_session_id: str
    session_id: str
    generation: int
    participant_identity: str
    consent_enabled: bool
    room_name: str
    dispatch_id: str
    agent_name: str
    caption_enabled: bool = False

    @property
    def agent_identity(self):
        return "qa-agent-" + self.dispatch_id

    @classmethod
    def parse(cls, metadata: str, room: str, dispatch: str, agent: str):
        """Accept only explicit, named dispatch with backend-selected opaque scope."""
        try:
            data = json.loads(metadata)
            if not isinstance(data, dict) or set(data) - {"caption_enabled"} != {
                "contract_version", "call_session_id", "session_id", "generation",
                "participant_identity", "consent_enabled", "agent_name",
            }:
                raise ValueError
            session, call = UUID(data["session_id"]), UUID(data["call_session_id"])
            if (str(session) != data["session_id"] or str(call) != data["call_session_id"]
                    or data["contract_version"] != "livekit-session-0.1"
                    or type(data["generation"]) is not int or data["generation"] < 1
                    or type(data["consent_enabled"]) is not bool
                    or type(data.get("caption_enabled", False)) is not bool
                    or data["agent_name"] != agent
                    or data["participant_identity"] != "customer-" + str(session)
                    or room != "gsm-" + session.hex or not dispatch or len(dispatch) > 256 or not agent):
                raise ValueError
            return cls(**data, room_name=room, dispatch_id=dispatch)
        except (ValueError, TypeError, KeyError, AttributeError):
            raise InvalidScopeError("invalid dispatch scope") from None

    def heartbeat_body(self, *, applied=False):
        body = {key: getattr(self, key) for key in (
            "session_id", "room_name", "dispatch_id", "participant_identity",
        )}
        if applied:
            body["interrupt_applied"] = True
        return body


class Authority:
    """A heartbeat authorizes at most 500 ms measured from request start."""

    def __init__(self, scope: Scope):
        self.scope = scope
        self.deadline = float("-inf")
        self.fences = None
        self.interrupted = False
        self.closed = False

    def close(self):
        self.closed = True
        self.deadline = float("-inf")

    def allowed(self, now: float):
        return not self.closed and now < self.deadline

    def observe(self, data: dict, actual_identity: str, started: float, now: float):
        """Permit forward context revisions while keeping the audio epoch fenced."""
        try:
            if (self.closed or now >= started + .5 or actual_identity != self.scope.participant_identity
                    or (self.fences is not None and not self.allowed(now))):
                raise ValueError
            for key in ("contract_version", "call_session_id", "session_id", "generation",
                        "participant_identity", "consent_enabled", "room_name", "dispatch_id", "agent_name", "agent_identity"):
                value = getattr(self.scope, key)
                if type(data[key]) is not type(value) or data[key] != value:
                    raise ValueError
            if data["transport"] != "LIVEKIT" or data["controller"] != "AGENT":
                raise ValueError
            revision, epoch = data["context_revision"], data["audio_epoch"]
            requested, applied = data["interrupt_requested"], data["interrupt_applied"]
            if (type(revision) is not int or revision < 0 or type(epoch) is not int or epoch < 0
                    or type(requested) is not bool or type(applied) is not bool or (applied and not requested)):
                raise ValueError
            if self.fences is not None:
                old_revision, old_epoch = self.fences
                expected_epoch = old_epoch + int(requested and not self.interrupted)
                if revision < old_revision or epoch != expected_epoch or (self.interrupted and not requested):
                    raise ValueError
            self.fences = revision, epoch
            self.interrupted = requested
            self.deadline = started + .5
        except (ValueError, KeyError, TypeError):
            self.close()
            raise InvalidScopeError("backend authority lost") from None
