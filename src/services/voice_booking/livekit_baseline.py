"""Provider-free control arm through the existing RTC VoiceHost playback path."""

import asyncio
from uuid import uuid4

from src.services.livekit_worker.baseline_audio import FRAME_BYTES, baseline_pcm
from src.services.voice_booking.gsm_turns import FinalTurn, VoiceReply
from src.services.voice_booking.host import GsmVoiceStore, VoiceHost
from src.services.voice_booking.livekit_turn import LiveKitCall


class FixtureAudio:
    streaming_enabled = True

    def __init__(self, pcm):
        self.pcm = pcm

    async def stream_pcm(self, _text):
        yield self.pcm


class EmptyDialogue:
    def close(self, *_args, **_kwargs):
        pass


def fixture_host(path):
    return VoiceHost(GsmVoiceStore(), EmptyDialogue(), None, FixtureAudio(baseline_pcm(path)), origins=set())


class FixtureCall(LiveKitCall):
    def __init__(self, *args):
        super().__init__(*args)
        self.fixture_started = False

    async def feed(self, _pcm):
        if len(_pcm) != FRAME_BYTES:
            raise ValueError('Invalid LiveKit PCM frame')
        if not self.fixture_started:
            self.fixture_started = True
            self.start(self._play_fixture())

    async def _play_fixture(self):
        await asyncio.sleep(3)
        if self.closed:
            return
        turn = FinalTurn(self.ticket.actor_id, self.ticket.call_id, self.epoch, uuid4(), '')
        self._start_response(VoiceReply('QA WAV'), turn)
        # Exercise the finite browser playout protocol without a route or booking presentation.
        self.bind_browser_playback(None)
