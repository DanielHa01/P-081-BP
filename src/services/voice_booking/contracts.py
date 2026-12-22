"""Hợp đồng độc lập SDK cho prototype booking tuần tự."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


class ServiceError(RuntimeError):
    def __init__(self, service: str, code: str, outcome_unknown: bool = False):
        self.service, self.code, self.outcome_unknown = service, code, outcome_unknown
        super().__init__(f'{service}: {code}; không tự retry')


class SttError(ServiceError):
    def __init__(self, code: str, outcome_unknown: bool = False):
        super().__init__('STT', code, outcome_unknown)


@dataclass(frozen=True)
class AudioInput:
    wav: bytes


@dataclass(frozen=True)
class SttResult:
    transcript: str
    language: str | None
    audio_duration_s: float
    latency_ms: float
    provider: str
    model: str


@dataclass(frozen=True)
class AudioReply:
    data: bytes
    mime: str = 'audio/wav'


@dataclass(frozen=True)
class AddressCandidate:
    place_id: str
    label: str
    latitude: float | None
    longitude: float | None
    partial: bool = False
    source: str = 'google'


@dataclass
class AddressSlot:
    raw: str | None = None
    candidates: list[AddressCandidate] = field(default_factory=list)
    confirmed: AddressCandidate | None = None


@dataclass(frozen=True)
class ConfirmedTrip:
    pickup: AddressCandidate
    destination: AddressCandidate
    vehicle_seats: int


@dataclass(frozen=True)
class BookingRequest:
    id: str
    created_at: str
    trip: ConfirmedTrip
    status: str = 'RECEIVED'


@dataclass
class BookingSession:
    session_id: str
    phase: str = 'collect'
    pickup: AddressSlot = field(default_factory=AddressSlot)
    destination: AddressSlot = field(default_factory=AddressSlot)
    vehicle_seats: int | None = None
    waiting_for: str = 'request'
    booking: BookingRequest | None = None
    last_question: str = ''


@dataclass(frozen=True)
class SlotPatch:
    # None = không cập nhật; chỉ thay trường có bằng chứng ở lượt hiện tại.
    pickup: str | None = None
    destination: str | None = None
    vehicle_seats: int | None = None
    understood: bool = True
    intent: str = 'booking'
    dialogue_act: str = 'provide'
    selected_candidate_id: str | None = None


@dataclass(frozen=True)
class DialogueReply:
    text: str
    phase: str
    booking: BookingRequest | None = None
    reads_summary: bool = False


class SttProvider(Protocol):
    async def transcribe(self, audio: AudioInput) -> SttResult: ...


class Understanding(Protocol):
    async def parse(self, text: str, session: BookingSession) -> SlotPatch: ...


class AddressResolver(Protocol):
    async def search(self, query: str) -> list[AddressCandidate]: ...


class BookingRepository(Protocol):
    async def create(self, request: ConfirmedTrip) -> BookingRequest: ...


class TtsAdapter(Protocol):
    async def synthesize(self, text: str) -> AudioReply: ...
