"""In-process dialogue messages shared by the GSM voice graph and adapters."""

from dataclasses import dataclass, field
from uuid import UUID

OPENING_PROMPT = 'Chào bác. Bác muốn đón ở đâu và đến đâu ạ?'
DESTINATION_OPENING_PROMPT = 'Chào bác. Em đã có điểm đón từ vị trí hiện tại. Bác muốn đến đâu ạ?'
ROUTE_OPENINGS = {
    'EMPTY': OPENING_PROMPT,
    'DEVICE_PICKUP': DESTINATION_OPENING_PROMPT,
    'PICKUP': 'Chào bác. Bác muốn đến đâu ạ?',
    'DROPOFF': 'Chào bác. Bác muốn đón ở đâu ạ?',
    'BOTH': 'Chào bác. Em đã có điểm đón và điểm đến. Em nghe bác ạ.',
}


@dataclass(frozen=True)
class VoiceScope:
    """Identity of a trusted voice connection, independent of any customer speech."""

    customer_id: UUID
    call_id: UUID
    audio_epoch: int


@dataclass(frozen=True)
class FinalTurn(VoiceScope):
    """Identity and transcript produced by the trusted voice host."""

    turn_id: UUID
    transcript: str = field(repr=False)


@dataclass(frozen=True)
class SpokenChoice:
    candidate_id: str
    spoken_label: str
    label: str


@dataclass(frozen=True, repr=False)
class CandidateList:
    list_id: UUID
    mode: str
    slot: str
    set_identity: tuple
    choices: tuple[SpokenChoice, ...]


@dataclass(frozen=True)
class Presentation:
    """Exact playback binding for dialogue or backend confirmation."""

    revision: int
    binding: dict
    question: str | None = None
    candidate_list: CandidateList | None = None


@dataclass(frozen=True)
class VoiceReply:
    """One response or terminal handoff for the current voice turn."""

    text: str
    presentation: Presentation | None = None
    handoff: bool = False
    clarification: str | None = None
    address_not_found: bool = False
    completed_booking_id: str | None = None
    route_prompt_revision: int | None = None
    device_location_revision: int | None = None
