import tempfile
import unittest
from pathlib import Path

from booking_fixtures import ScriptedUnderstanding
from test_basic_dialogue import Resolver
from test_stt_contract import audio

from src.services.voice_booking.contracts import AudioReply, ServiceError, SttResult
from src.services.voice_booking.flow import VoiceBookingFlow
from src.services.voice_booking.runtime import BookingController
from src.services.voice_booking.tools import SqliteBookingRepository


class Stt:
    async def transcribe(self, value):
        return SttResult('Từ ga A đến hồ B, xe bảy chỗ', 'vi', 1, 10, 'alternative-double', 'test')


class Tts:
    def __init__(self):
        self.fail = False
        self.calls = []

    async def synthesize(self, text):
        self.calls.append(text)
        if self.fail:
            raise ServiceError('TTS', 'provider_error')
        return AudioReply(audio().wav)


class PipelineTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tts = Tts()
        self.repo = SqliteBookingRepository(Path(self.temp.name)/'requests.db')
        self.flow = VoiceBookingFlow(ScriptedUnderstanding(), Resolver(), self.repo)
        self.controller = BookingController(self.flow, Stt(), self.tts)
        self.sid = self.controller.start()['session_id']

    async def test_controller_accepts_alternative_stt_double(self):
        result = await self.controller.audio(self.sid, audio())
        self.assertEqual(result['session_id'], self.sid)
        self.assertIn('ga A', result['transcript'])
        self.assertIsNone(result['booking'])

    async def test_booking_result_does_not_wait_for_tts_and_failure_preserves_it(self):
        await self.controller.text(self.sid, 'Từ ga A đến hồ B, xe bảy chỗ')
        await self.controller.text(self.sid, 'Đúng')
        await self.controller.text(self.sid, 'Đúng')
        result = await self.controller.text(self.sid, 'Đồng ý')
        self.assertEqual(self.tts.calls, [])
        row = result['booking']
        self.assertEqual(row['trip']['vehicle_seats'], 7)
        self.assertEqual(self.repo.get(row['id']).status, 'RECEIVED')
        self.tts.fail = True
        with self.assertRaises(ServiceError):
            await self.controller.speak(self.sid, result['reply_id'])
        self.assertEqual(self.flow.session(self.sid).booking.id, row['id'])
        with self.assertRaises(ServiceError):
            await self.controller.speak(self.sid, result['reply_id'])
        self.assertEqual(len(self.tts.calls), 1, 'No automatic or duplicate synthesis')

    async def test_empty_transcript_does_not_enter_booking_flow(self):
        class Empty:
            async def transcribe(self, value):
                return SttResult('', 'vi', 1, 1, 'double', 'test')
        self.controller.stt = Empty()
        result = await self.controller.audio(self.sid, audio())
        self.assertIsNone(result['booking'])
        self.assertIsNone(self.flow.session(self.sid).pickup.raw)

    async def test_google_error_preserves_context_without_booking(self):
        class Failure:
            async def search(self, query):
                raise ServiceError('Maps', 'lookup_failed')
        self.flow.resolver = Failure()
        result = await self.controller.text(self.sid, 'Từ ga A đến hồ B, xe bảy chỗ')
        self.assertIsNotNone(result.get('error'))
        self.assertIsNone(result['booking'])
        self.assertEqual(result['slots']['destination'], 'hồ B')

    async def test_stt_error_does_not_enter_workflow(self):
        class Failure:
            async def transcribe(self, value):
                raise ServiceError('STT', 'timeout', True)
        self.controller.stt = Failure()
        with self.assertRaises(ServiceError):
            await self.controller.audio(self.sid, audio())
        self.assertIsNone(self.flow.session(self.sid).pickup.raw)
        self.assertFalse(self.repo.path.exists())

    async def test_groq_error_does_not_submit_or_retry(self):
        class Failure:
            calls = 0

            async def parse(self, text, session):
                self.calls += 1
                raise ServiceError('NLU', 'provider_error')
        fallback = Failure()
        self.flow.understanding = fallback
        result = await self.controller.text(self.sid, 'Tôi cần một chiếc xe đi ga A')
        self.assertIsNotNone(result['error'])
        self.assertEqual(fallback.calls, 1)
        self.assertFalse(self.repo.path.exists())
