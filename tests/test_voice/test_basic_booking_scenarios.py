"""A/B/C: workflow và SQLite thật; STT/Maps/TTS là test doubles."""
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from booking_fixtures import ScriptedUnderstanding
from test_basic_dialogue import Resolver
from test_basic_voice_pipeline import Stt, Tts

from src.services.voice_booking.contracts import AddressCandidate, ServiceError
from src.services.voice_booking.flow import VoiceBookingFlow
from src.services.voice_booking.runtime import BookingController
from src.services.voice_booking.tools import SqliteBookingRepository


class AmbiguousResolver(Resolver):
    async def search(self, query):
        if query.casefold() == 'vincom':
            return [AddressCandidate('v1', 'Vincom Đồng Khởi', 10.7, 106.7), AddressCandidate('v2', 'Vincom Thảo Điền', 10.8, 106.7)]
        return await super().search(query)


class ScenarioTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'requests.db'
        self.repo = SqliteBookingRepository(self.path)
        self.flow = VoiceBookingFlow(ScriptedUnderstanding(), AmbiguousResolver(), self.repo)
        self.tts = Tts()
        self.controller = BookingController(self.flow, Stt(), self.tts)
        self.sid = self.controller.start()['session_id']

    def count(self):
        if not self.path.exists():
            return 0
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT COUNT(*) FROM booking_requests').fetchone()[0]

    async def say(self, text):
        return await self.controller.text(self.sid, text)

    async def prepared(self):
        await self.say('Từ ga A đến hồ B, xe bảy chỗ')
        await self.say('Đúng')
        reply = await self.say('Đúng')
        self.assertEqual(reply['phase'], 'confirm')
        self.assertEqual(self.count(), 0)

    async def test_scenario_a_complete_booking(self):
        await self.prepared()
        result = await self.say('Ừ, đúng rồi')
        self.assertEqual(self.count(), 1)
        row = result['booking']
        self.assertEqual(self.repo.get(row['id']).trip.vehicle_seats, 7)
        self.assertEqual(row['trip']['pickup']['label'], 'ga A, TP HCM')
        await self.controller.speak(self.sid, result['reply_id'])
        self.assertIn(row['id'], self.tts.calls[-1])
        await self.say('Ừ')
        self.assertEqual(self.count(), 1)

    async def test_scenario_b_clarification_in_same_session(self):
        await self.say('Cho tôi tới chợ Bến Thành')
        await self.say('Đón ở Vincom')
        result = await self.say('Bảy chỗ')
        self.assertEqual(result['phase'], 'resolve')
        self.assertEqual(len(self.flow.session(self.sid).pickup.candidates), 2)
        await self.say('Ừ')
        self.assertIsNone(self.flow.session(self.sid).pickup.confirmed)
        await self.say('Chọn số hai')
        await self.say('Đúng')
        self.assertEqual(self.count(), 0)
        result = await self.say('Đồng ý')
        self.assertEqual(result['session_id'], self.sid)
        self.assertEqual(result['booking']['trip']['pickup']['place_id'], 'v2')
        self.assertEqual(result['booking']['trip']['destination']['label'], 'chợ Bến Thành, TP HCM')
        self.assertEqual(self.count(), 1)

    async def test_scenario_c_rejection(self):
        await self.prepared()
        result = await self.say('Không đặt nữa')
        self.assertEqual(result['phase'], 'cancelled')
        self.assertIsNone(result['booking'])
        self.assertEqual(self.count(), 0)
        await self.controller.speak(self.sid, result['reply_id'])
        self.assertIn('Chưa tạo', self.tts.calls[-1])

    async def test_ambiguous_confirmation_asks_again(self):
        await self.prepared()
        result = await self.say('Để xem đã')
        self.assertEqual(result['phase'], 'confirm')
        self.assertIsNone(result['booking'])
        self.assertEqual(self.count(), 0)

    async def test_unknown_write_outcome_does_not_submit_again(self):
        class Unknown:
            calls = 0

            async def create(self, trip):
                self.calls += 1
                raise ServiceError('Repository', 'write_unknown', True)

        self.flow.repository = Unknown()
        await self.prepared()
        result = await self.say('Đồng ý')
        self.assertEqual(result['phase'], 'write_unknown')
        await self.say('Đồng ý')
        self.assertEqual(self.flow.repository.calls, 1)

    async def test_new_session_invalidates_previous_session(self):
        self.controller.start()
        with self.assertRaises(ValueError):
            await self.say('Từ ga A đến hồ B')
