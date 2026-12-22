"""Ranh giới LLM/workflow: interpretation là double, workflow thật."""
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from test_basic_dialogue import Repository, Resolver

from src.services.voice_booking.contracts import AddressSlot
from src.services.voice_booking.flow import VoiceBookingFlow


class LlmFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.nlu = SimpleNamespace(parse=AsyncMock())
        self.repo = Repository()
        self.flow = VoiceBookingFlow(self.nlu, Resolver(), self.repo)
        self.s = self.flow.start()
        for name in ('pickup', 'destination'):
            candidate = (await Resolver().search(name))[0]
            setattr(self.s, name, AddressSlot(name, [candidate], candidate))
        self.s.vehicle_seats = 7
        self.s.phase, self.s.waiting_for = 'confirm', 'confirmation'

    async def test_natural_confirmation_uses_llm_and_creates(self):
        self.nlu.parse.return_value = SimpleNamespace(
            pickup=None, destination=None, vehicle_seats=None, intent='booking',
            dialogue_act='confirm', selected_candidate_id=None)
        reply = await self.flow.handle_text(self.s.session_id, 'Thông tin như vậy ổn rồi, nhờ bạn gửi yêu cầu giúp mình')
        self.assertEqual(reply.phase, 'done')
        self.nlu.parse.assert_awaited_once()
        self.assertEqual(len(self.repo.calls), 1)

    async def test_confirmation_with_correction_never_creates(self):
        self.nlu.parse.return_value = SimpleNamespace(pickup=None, destination=None, vehicle_seats=4,
            intent='booking', dialogue_act='confirm', selected_candidate_id=None)
        reply = await self.flow.handle_text(self.s.session_id, 'Đúng rồi, nhưng đổi sang xe bốn chỗ')
        self.assertEqual(self.s.vehicle_seats, 4)
        self.assertEqual(reply.phase, 'confirm')
        self.assertEqual(self.repo.calls, [])

    async def test_short_yes_still_calls_llm(self):
        self.nlu.parse.return_value = SimpleNamespace(pickup=None, destination=None, vehicle_seats=None,
            intent='booking', dialogue_act='unclear', selected_candidate_id=None)
        await self.flow.handle_text(self.s.session_id, 'Ừ')
        self.nlu.parse.assert_awaited_once()
        self.assertEqual(self.repo.calls, [])

    async def test_provider_failure_preserves_confirmed_trip(self):
        from src.services.voice_booking.contracts import ServiceError
        self.nlu.parse.side_effect = ServiceError('NLU', 'invalid_output')
        with self.assertRaises(ServiceError):
            await self.flow.handle_text(self.s.session_id, 'Gửi giúp mình nhé')
        self.assertEqual(self.s.phase, 'confirm')
        self.assertEqual(self.s.vehicle_seats, 7)
        self.assertEqual(self.repo.calls, [])

    async def test_selection_cannot_confirm_partial_or_unoffered_id(self):
        self.s.phase, self.s.waiting_for = 'resolve', 'pickup'
        self.s.pickup.confirmed = None
        self.nlu.parse.return_value = SimpleNamespace(pickup=None, destination=None, vehicle_seats=None,
            intent='booking', dialogue_act='select', selected_candidate_id='unoffered')
        await self.flow.handle_text(self.s.session_id, 'Cái đó')
        self.assertIsNone(self.s.pickup.confirmed)
        self.assertEqual(self.repo.calls, [])
