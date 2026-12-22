"""Trace quan sát pipeline, không gọi provider hoặc đổi business logic."""
import unittest

import test_basic_voice_pipeline as fixtures
from test_stt_contract import audio

from src.services.voice_booking.contracts import ServiceError


class TraceTests(unittest.IsolatedAsyncioTestCase):
    asyncSetUp = fixtures.PipelineTests.asyncSetUp
    async def test_audio_trace_preserves_transcript_and_patch(self):
        response = await self.controller.audio(self.sid, audio())
        stages = response['trace']
        self.assertEqual(stages[0]['stage'], 'stt')
        self.assertEqual(stages[0]['transcript'], response['transcript'])
        nlu = next(s for s in stages if s['stage'] == 'understanding')
        self.assertEqual(nlu['updates']['destination'], 'hồ B')
        self.assertEqual(nlu['status'], 'success')
        self.assertGreaterEqual(nlu['latency_ms'], 0)
        self.assertEqual(stages[-1]['stage'], 'workflow')
        self.assertEqual(stages[-1]['waiting_for'], 'pickup')

    async def test_quota_error_trace_keeps_successful_stt(self):
        class Quota:
            async def parse(self, text, session):
                raise ServiceError('NLU', 'ledger_error')
        self.flow.understanding = Quota()
        response = await self.controller.audio(self.sid, audio())
        self.assertEqual(response['trace'][0]['status'], 'success')
        nlu = next(s for s in response['trace'] if s['stage'] == 'understanding')
        self.assertEqual(nlu['status'], 'error')
        self.assertEqual(nlu['code'], 'ledger_error')
        self.assertIsNone(response['booking'])

    async def test_stt_and_tts_failures_have_trace_without_changing_exception(self):
        class Broken:
            async def transcribe(self, value):
                raise ServiceError('STT', 'connection')
        self.controller.stt = Broken()
        with self.assertRaises(ServiceError) as caught:
            await self.controller.audio(self.sid, audio())
        self.assertEqual(caught.exception.trace[0]['stage'], 'stt')
        self.assertEqual(caught.exception.trace[0]['status'], 'error')
        self.tts.fail = True
        start = self.controller.start()
        with self.assertRaises(ServiceError) as caught:
            await self.controller.speak(start['session_id'], start['reply_id'])
        self.assertEqual(caught.exception.trace[0]['stage'], 'tts')

    async def test_confirmation_then_missing_destination_is_distinct_in_trace(self):
        from src.services.voice_booking.contracts import AddressCandidate, AddressSlot, SlotPatch
        class Confirm:
            async def parse(self, text, session):
                return SlotPatch(dialogue_act='confirm')
        class Missing:
            async def search(self, query):
                return []
        self.flow.understanding = Confirm()
        self.flow.resolver = Missing()
        s = self.flow.session(self.sid)
        candidate = AddressCandidate('pickup', 'Ga A', None, None)
        s.pickup = AddressSlot('ga A', [candidate])
        s.destination = AddressSlot('địa điểm chưa khớp')
        s.vehicle_seats = 7
        s.phase, s.waiting_for = 'resolve', 'pickup'
        result = await self.controller.text(self.sid, 'Đúng nha')
        lookup = next(row for row in result['trace'] if row['stage'] == 'address')
        self.assertEqual(lookup['query'], 'địa điểm chưa khớp')
        self.assertEqual(lookup['candidate_count'], 0)
        workflow = result['trace'][-1]
        self.assertEqual(workflow['previous_waiting_for'], 'pickup')
        self.assertEqual(workflow['waiting_for'], 'destination')
        self.assertEqual(s.pickup.confirmed, candidate)
        self.assertIsNone(result['booking'])


if __name__ == '__main__':
    unittest.main()
