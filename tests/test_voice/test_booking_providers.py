import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from google.cloud import texttospeech
from test_stt_contract import audio

from src.agents.booking_understanding import LlmBookingUnderstanding, validate_interpretation
from src.services.voice_booking.contracts import AddressCandidate, BookingSession, ServiceError
from src.services.voice_booking.google import GoogleVoiceSettings
from src.services.voice_booking.tools import TrialBudget
from src.services.voice_booking.tts import GoogleCloudTtsAdapter


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_tts_normalizes_audio_and_reserves_characters(self):
        client, usage = Mock(), Mock()
        client.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=audio().wav)
        result = await GoogleCloudTtsAdapter(GoogleVoiceSettings(), usage, client=client).synthesize('Xin chào')
        self.assertTrue(result.data.startswith(b'RIFF'))
        usage.reserve.assert_called_once_with('tts', len('Xin chào'), 'vi-VN-Chirp3-HD-Aoede')
        self.assertEqual(client.synthesize_speech.call_args.kwargs['request'].voice.language_code, 'vi-VN')
        self.assertIsNone(client.synthesize_speech.call_args.kwargs['retry'])

    async def test_tts_invalid_audio_no_retry_no_secret(self):
        client = Mock()
        client.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=b'not audio')
        with self.assertRaises(ServiceError) as caught:
            await GoogleCloudTtsAdapter(GoogleVoiceSettings(), Mock(), client=client).synthesize('Xin chào')
        self.assertNotIn('secret', str(caught.exception))
        self.assertEqual(client.synthesize_speech.call_count, 1)

    def test_budget_shared_across_runs_and_not_reset(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'usage.jsonl'
            TrialBudget(path, dict(maps=1, tts=10)).reserve('maps')
            with self.assertRaises(ServiceError):
                TrialBudget(path, dict(maps=1, tts=10)).reserve('maps')
            self.assertEqual(len(path.read_text().splitlines()), 1)

    async def test_groq_uses_shared_ledger_and_rejects_invented_location(self):
        client = Mock(model='openai/gpt-oss-20b', key='secret')
        client.session.post.return_value.status_code = 200
        def output(pickup):
            return dict(choices=[dict(finish_reason='stop', message=dict(content=json.dumps(dict(pickup_update=pickup, destination_update=None, vehicle_seats_update=None, vehicle_evidence=None, intent='booking', dialogue_act='provide', act_evidence='Đón tại ga A nhé', selected_candidate_id=None))))])
        client.session.post.return_value.json.return_value = output('ga A')
        with patch('src.agents.booking_understanding.record_nlu_request') as reserve:
            result = await LlmBookingUnderstanding(client).parse('Đón tại ga A nhé', BookingSession('s'))
            self.assertEqual(result.pickup, 'ga A')
            reserve.assert_called_once_with(client.ledger)
        payload = client.session.post.call_args.kwargs['json']
        client.session.post.assert_called_once_with(
            'https://api.groq.com/openai/v1/chat/completions', headers={'Authorization': 'Bearer secret'},
            json=payload, timeout=(2, 3), allow_redirects=False,
        )
        self.assertEqual((payload['temperature'], payload['reasoning_effort'], payload['max_completion_tokens']), (0, 'low', 768))
        self.assertEqual(payload['response_format']['json_schema']['name'], 'booking_turn')
        self.assertTrue(payload['response_format']['json_schema']['strict'])
        self.assertIn('Đón tại ga A nhé', payload['messages'][1]['content'])
        client.session.post.return_value.json.return_value = output('invented')
        with patch('src.agents.booking_understanding.record_nlu_request'):
            with self.assertRaises(ServiceError):
                await LlmBookingUnderstanding(client).parse('Đón tại ga A nhé', BookingSession('s'))

    def test_validator_candidate_scope_evidence_and_schema(self):
        session = BookingSession('s', phase='resolve', waiting_for='pickup')
        session.pickup.candidates = [AddressCandidate('v1', 'A', None, None), AddressCandidate('v2', 'B', None, None, partial=True)]
        data = dict(pickup_update=None, destination_update=None, vehicle_seats_update=None, vehicle_evidence=None,
                    intent='booking', dialogue_act='select', selected_candidate_id='v1', act_evidence='chọn A')
        self.assertEqual(validate_interpretation(data, 'chọn A', session).selected_candidate_id, 'v1')
        for update in [dict(selected_candidate_id='invented'), dict(selected_candidate_id='v2'),
                       dict(act_evidence='invented'), dict(dialogue_act='confirm'), dict(intent='out_of_scope'),
                       dict(vehicle_seats_update=True), dict(pickup_update='invented'), dict(extra='field')]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                validate_interpretation(dict(data, **update), 'chọn A', session)
        session.phase = 'collect'
        with self.assertRaises(ValueError):
            validate_interpretation(data, 'chọn A', session)

    async def test_groq_timeout_and_invalid_output_do_not_retry_or_mutate_session(self):
        import requests
        client = Mock(model='openai/gpt-oss-20b', key='secret')
        client.session.post.side_effect = requests.ReadTimeout('secret')
        session = BookingSession('s')
        with patch('src.agents.booking_understanding.record_nlu_request') as reserve, self.assertRaises(ServiceError) as caught:
            await LlmBookingUnderstanding(client).parse('xin đặt xe', session)
        self.assertNotIn('secret', str(caught.exception))
        self.assertEqual(client.session.post.call_count, 1)
        reserve.assert_called_once()
        self.assertIsNone(session.pickup.raw)

    def test_bare_vehicle_answer_requires_waiting_question(self):
        data = dict(pickup_update=None, destination_update=None, vehicle_seats_update=7, vehicle_evidence='Bảy', intent='booking',
                    dialogue_act='provide', selected_candidate_id=None, act_evidence='Bảy')
        session = BookingSession('s', waiting_for='vehicle_seats')
        self.assertEqual(validate_interpretation(data, 'Bảy', session).vehicle_seats, 7)
        session.waiting_for = 'pickup'
        with self.assertRaises(ValueError):
            validate_interpretation(data, 'Bảy', session)

    async def test_rate_limit_is_identified_without_retry(self):
        client = Mock(model='openai/gpt-oss-20b', key='secret')
        client.session.post.return_value.status_code = 429
        with patch('src.agents.booking_understanding.record_nlu_request'), self.assertRaises(ServiceError) as caught:
            await LlmBookingUnderstanding(client).parse('Xin đặt xe', BookingSession('s'))
        self.assertEqual(caught.exception.code, 'http_429')
        self.assertEqual(client.session.post.call_count, 1)

    async def test_invalid_ledger_never_posts(self):
        client = Mock(model='openai/gpt-oss-20b', key='test-placeholder')
        with patch('src.agents.booking_understanding.record_nlu_request', side_effect=ValueError('invalid ledger')), self.assertRaises(ServiceError) as caught:
            await LlmBookingUnderstanding(client).parse('Tới nhà thờ Đức Bà', BookingSession('s'))
        self.assertEqual(caught.exception.code, 'ledger_error')
        client.session.post.assert_not_called()

    async def test_mvp_records_requests_beyond_100_without_local_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            ledger = Path(folder)/'usage.jsonl'
            ledger.write_text((json.dumps(dict(reserved_requests=1))+'\n')*100)
            client = Mock(model='openai/gpt-oss-20b', key='test-placeholder', ledger=ledger)
            data = dict(intent='booking', dialogue_act='provide', pickup_update=None,
                        destination_update='nhà thờ Đức Bà', vehicle_seats_update=None,
                        vehicle_evidence=None, selected_candidate_id=None, act_evidence='Tới nhà thờ Đức Bà')
            client.session.post.return_value.status_code = 200
            client.session.post.return_value.json.return_value = dict(choices=[dict(finish_reason='stop', message=dict(content=json.dumps(data)))])
            adapter = LlmBookingUnderstanding(client)
            for _ in range(2):
                result = await adapter.parse('Tới nhà thờ Đức Bà', BookingSession('s'))
                self.assertEqual(result.destination, 'nhà thờ Đức Bà')
            self.assertEqual(len(ledger.read_text().splitlines()), 102)
            self.assertEqual(client.session.post.call_count, 2)
            self.assertIsNone(adapter.last_diagnostic['remaining_requests'])

    def test_confirmation_cannot_copy_old_context_as_new_evidence(self):
        data = dict(pickup_update='Chợ Bến Thành', destination_update=None, vehicle_seats_update=4,
                    vehicle_evidence=None, intent='booking', dialogue_act='confirm',
                    act_evidence='Gửi giúp mình nhé', selected_candidate_id=None)
        with self.assertRaises(ValueError):
            validate_interpretation(data, 'Gửi giúp mình nhé', BookingSession('s'))
