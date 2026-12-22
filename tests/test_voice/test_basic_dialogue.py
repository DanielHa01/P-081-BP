"""Luồng booking tuần tự; không gọi provider thật."""
import unittest

from booking_fixtures import ScriptedUnderstanding

from src.services.voice_booking.contracts import AddressCandidate
from src.services.voice_booking.flow import VoiceBookingFlow


class Resolver:
    async def search(self, query):
        return [AddressCandidate(query, query + ', TP HCM', 10.8, 106.7)]


class Repository:
    def __init__(self):
        self.calls = []

    async def create(self, request):
        from src.services.voice_booking.contracts import BookingRequest
        self.calls.append(request)
        return BookingRequest('REQ-123', '2026-11-18T00:00:00Z', request)


class DialogueTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.repo = Repository()
        self.flow = VoiceBookingFlow(ScriptedUnderstanding(), Resolver(), self.repo)
        self.sid = self.flow.start().session_id

    async def say(self, text):
        return await self.flow.handle_text(self.sid, text)

    async def test_full_request_keeps_all_slots(self):
        reply = await self.say('Đón tôi ở Bến xe Miền Đông mới đến chợ Bến Thành, xe bảy chỗ')
        self.assertEqual(reply.phase, 'resolve')
        session = self.flow.session(self.sid)
        self.assertEqual(session.vehicle_seats, 7)
        self.assertEqual(session.destination.raw, 'chợ Bến Thành')
        self.assertEqual(self.repo.calls, [])

    async def test_missing_pickup_asks_pickup(self):
        reply = await self.say('Cho tôi tới chợ Bến Thành')
        self.assertEqual(self.flow.session(self.sid).waiting_for, 'pickup')
        self.assertIn('đón', reply.text)

    async def test_seven_seats_uses_existing_context(self):
        await self.say('Tôi muốn đi từ ga A đến hồ B')
        await self.say('Bảy chỗ')
        session = self.flow.session(self.sid)
        self.assertEqual((session.pickup.raw, session.destination.raw, session.vehicle_seats), ('ga A', 'hồ B', 7))

    async def test_yes_outside_confirmation_does_not_submit(self):
        await self.say('Ừ')
        self.assertEqual(self.repo.calls, [])
        self.assertIsNone(self.flow.session(self.sid).pickup.raw)

    async def test_rejection_does_not_submit(self):
        reply = await self.say('Không đặt nữa')
        self.assertEqual(reply.phase, 'cancelled')
        self.assertEqual(self.repo.calls, [])

    async def test_generic_car_asks_four_or_seven_seats(self):
        await self.say('Từ ga A đến hồ B, xe ô tô')
        reply = await self.say('Ừ')
        self.assertIsNone(self.flow.session(self.sid).vehicle_seats)
        self.assertIn('4', reply.text)
        self.assertIn('7', reply.text)


if __name__ == '__main__':
    unittest.main()
