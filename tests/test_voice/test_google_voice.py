"""Google STT V2/TTS: SDK doubles, WAV và usage thật; không gọi cloud."""
import io
import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import Mock, patch

from google.api_core import exceptions
from google.cloud import speech_v2, texttospeech
from test_stt_contract import audio

from src.services.voice_booking.contracts import AudioInput, ServiceError, SttError
from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage, create_google_client
from src.services.voice_booking.stt import GoogleCloudSttAdapter
from src.services.voice_booking.tts import GoogleCloudTtsAdapter


class GoogleVoiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'usage.jsonl'
        self.settings = GoogleVoiceSettings(project='test-project')
        self.usage = GoogleVoiceUsage(self.path, stt_seconds=3, tts_characters=100)

    def rows(self):
        return [json.loads(x) for x in self.path.read_text().splitlines()]

    async def test_v2_config_audio_segments_and_usage(self):
        client = Mock()
        client.recognize.return_value = speech_v2.RecognizeResponse(results=[
            dict(alternatives=[dict(transcript='Xin chào')]), dict(alternatives=[dict(transcript='bạn')])],
            metadata=dict(total_billed_duration=dict(seconds=1)))
        result = await GoogleCloudSttAdapter(self.settings, self.usage, client=client).transcribe(audio())
        self.assertEqual((result.transcript, result.language, result.provider, result.model), ('Xin chào bạn', 'vi-VN', 'google', 'chirp_2'))
        request = client.recognize.call_args.kwargs['request']
        self.assertEqual(request.recognizer, 'projects/test-project/locations/asia-southeast1/recognizers/_')
        self.assertEqual(list(request.config.language_codes), ['vi-VN'])
        self.assertEqual(request.content, audio().wav)
        self.assertEqual(request.config.model, 'chirp_2')
        self.assertEqual(list(request.config_mask.paths), ['*'])
        self.assertIsNone(client.recognize.call_args.kwargs['retry'])
        self.assertEqual(self.rows()[0]['reserved_units'], 1)
        self.assertEqual(self.rows()[-1]['billed_audio_seconds'], 1)
        self.assertNotIn('Xin chào', self.path.read_text())

    async def test_invalid_input_never_calls_provider_or_reserves(self):
        client = Mock()
        with self.assertRaises(SttError):
            await GoogleCloudSttAdapter(self.settings, self.usage, client=client).transcribe(AudioInput(b'bad'))
        client.recognize.assert_not_called()
        self.assertFalse(self.path.exists())

    async def test_timeout_one_call_unknown_outcome_and_reserved_usage(self):
        client = Mock()
        client.recognize.side_effect = exceptions.DeadlineExceeded('credential and transcript must not leak')
        with self.assertRaises(SttError) as caught:
            await GoogleCloudSttAdapter(self.settings, self.usage, client=client).transcribe(audio())
        self.assertEqual(caught.exception.code, 'timeout')
        self.assertTrue(caught.exception.outcome_unknown)
        self.assertEqual(client.recognize.call_count, 1)
        self.assertEqual(self.rows()[-1]['status'], 'error')
        self.assertNotIn('credential', self.path.read_text())

    async def test_tts_natural_voice_wav_and_character_usage(self):
        client = Mock()
        client.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=audio().wav)
        result = await GoogleCloudTtsAdapter(self.settings, self.usage, client=client).synthesize('Xin chào')
        with wave.open(io.BytesIO(result.data)) as sound:
            self.assertEqual((sound.getnchannels(), sound.getsampwidth()), (1, 2))
        request = client.synthesize_speech.call_args.kwargs['request']
        self.assertEqual(request.voice.language_code, 'vi-VN')
        self.assertEqual(request.voice.name, 'vi-VN-Chirp3-HD-Aoede')
        self.assertEqual(request.audio_config.audio_encoding, texttospeech.AudioEncoding.LINEAR16)
        self.assertIsNone(client.synthesize_speech.call_args.kwargs['retry'])
        self.assertEqual(self.rows()[0]['reserved_units'], len('Xin chào'))
        self.assertEqual(self.rows()[-1]['status'], 'success')

    async def test_static_tts_cache_reuses_audio_until_expiry_and_leaves_dynamic_uncached(self):
        client = Mock()
        client.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=audio().wav)
        adapter = GoogleCloudTtsAdapter(self.settings, self.usage, client=client, static_texts=('Opening',))
        with patch('src.services.voice_booking.tts.monotonic', return_value=100) as clock:
            first = await adapter.synthesize_static('Opening')
            self.assertEqual(await adapter.synthesize_static('Opening'), first)
            self.assertEqual(client.synthesize_speech.call_count, 1)
            await adapter.synthesize('Opening')
            await adapter.synthesize_static('Other')
            await adapter.synthesize_static('Other')
            self.assertEqual(client.synthesize_speech.call_count, 4)
            clock.return_value += 24 * 60 * 60
            self.assertEqual(await adapter.synthesize_static('Opening'), first)
        self.assertEqual(client.synthesize_speech.call_count, 5)
        self.assertEqual(len(self.rows()), 10)

    async def test_static_tts_uses_provider_if_cache_operations_fail(self):
        client = Mock()
        client.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=audio().wav)
        adapter = GoogleCloudTtsAdapter(self.settings, self.usage, client=client, static_texts=('Opening',))

        class UnavailableCache(dict):
            def get(self, key):
                raise RuntimeError('cache read failure')

            def __setitem__(self, key, value):
                raise RuntimeError('cache write failure')

        adapter._static_cache = UnavailableCache()
        self.assertEqual((await adapter.synthesize_static('Opening')).data, audio().wav)
        self.assertEqual(client.synthesize_speech.call_count, 1)

    async def test_static_tts_does_not_cache_oversized_audio(self):
        client = Mock()
        client.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=audio().wav)
        adapter = GoogleCloudTtsAdapter(self.settings, self.usage, client=client, static_texts=('Opening',))
        with patch('src.services.voice_booking.tts._STATIC_AUDIO_MAX_BYTES', 1):
            await adapter.synthesize_static('Opening')
            await adapter.synthesize_static('Opening')
        self.assertEqual(client.synthesize_speech.call_count, 2)
        self.assertFalse(adapter._static_cache)

    async def test_tts_malformed_audio_and_permission_errors_no_retry(self):
        client = Mock()
        client.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=b'bad')
        adapter = GoogleCloudTtsAdapter(self.settings, self.usage, client=client)
        with self.assertRaises(ServiceError):
            await adapter.synthesize('Chào')
        self.assertEqual(client.synthesize_speech.call_count, 1)
        client.synthesize_speech.side_effect = exceptions.PermissionDenied('secret')
        with self.assertRaises(ServiceError) as caught:
            await adapter.synthesize('Chào')
        self.assertEqual(caught.exception.code, 'authentication')
        self.assertNotIn('secret', str(caught.exception))

    async def test_budget_persists_across_adapters_and_runs(self):
        client = Mock()
        client.recognize.return_value = speech_v2.RecognizeResponse()
        await GoogleCloudSttAdapter(self.settings, self.usage, client=client).transcribe(audio())
        other = GoogleVoiceUsage(self.path, stt_seconds=1, tts_characters=100)
        with self.assertRaises(SttError) as caught:
            await GoogleCloudSttAdapter(self.settings, other, client=client).transcribe(audio())
        self.assertEqual(caught.exception.code, 'local_quota')
        self.assertEqual(client.recognize.call_count, 1)

    def test_adc_and_endpoint_no_credentials_in_config(self):
        credentials = Mock()
        with patch('google.auth.default', return_value=(credentials, 'adc-project')) as adc, patch('google.cloud.speech_v2.SpeechClient') as client:
            create_google_client('stt', self.settings)
        adc.assert_called_once()
        self.assertEqual(client.call_args.kwargs['credentials'], credentials)
        self.assertEqual(client.call_args.kwargs['client_options'].api_endpoint, 'asia-southeast1-speech.googleapis.com')
        self.assertEqual(client.call_args.kwargs['transport'], 'grpc')

    def test_environment_overrides(self):
        env = dict(GOOGLE_CLOUD_PROJECT='p', GOOGLE_STT_MODEL='short', GOOGLE_STT_LOCATION='global', GOOGLE_TTS_VOICE='vi-VN-Neural2-A')
        config = GoogleVoiceSettings.from_env(lambda name: env.get(name, ''))
        self.assertEqual((config.project, config.stt_model, config.stt_location, config.tts_voice), ('p', 'short', 'global', 'vi-VN-Neural2-A'))

    async def test_missing_adc_fails_without_rpc(self):
        from google.auth.exceptions import DefaultCredentialsError
        with patch('google.auth.default', side_effect=DefaultCredentialsError('secret')), self.assertRaises(SttError) as caught:
            await GoogleCloudSttAdapter(self.settings, self.usage).transcribe(audio())
        self.assertEqual(caught.exception.code, 'authentication')
        self.assertFalse(self.path.exists())

    async def test_google_audio_llm_booking_tts_end_to_end(self):
        from src.agents.booking_understanding import LlmBookingUnderstanding
        from src.services.voice_booking.flow import VoiceBookingFlow
        from src.services.voice_booking.runtime import BookingController
        from src.services.voice_booking.tools import SeededAddressResolver, SqliteBookingRepository

        utterances = ['Từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ', 'Đúng rồi', 'Chính xác', 'Đồng ý']
        stt, tts = Mock(), Mock()
        stt.recognize.side_effect = [speech_v2.RecognizeResponse(results=[dict(alternatives=[dict(transcript=t)])]) for t in utterances]
        tts.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=audio().wav)
        llm = Mock(model='openai/gpt-oss-20b', key='test-placeholder')
        responses = []
        for i, text in enumerate(utterances):
            data = dict(intent='booking', dialogue_act='provide' if i == 0 else 'confirm',
                        pickup_update='chợ Bến Thành' if i == 0 else None,
                        destination_update='bưu điện trung tâm' if i == 0 else None,
                        vehicle_seats_update=7 if i == 0 else None, vehicle_evidence='bảy chỗ' if i == 0 else None,
                        selected_candidate_id=None, act_evidence=text)
            response = Mock(status_code=200)
            response.json.return_value = dict(choices=[dict(finish_reason='stop', message=dict(content=json.dumps(data)))])
            responses.append(response)
        llm.session.post.side_effect = responses
        resolver = SeededAddressResolver(Path(__file__).resolve().parents[2]/'src/services/voice_booking/places.json')
        repo = SqliteBookingRepository(Path(self.temp.name)/'booking.db')
        usage = GoogleVoiceUsage(self.path, stt_seconds=10, tts_characters=3000)
        controller = BookingController(VoiceBookingFlow(LlmBookingUnderstanding(llm, resolver.entries), resolver, repo),
                                       GoogleCloudSttAdapter(self.settings, usage, client=stt),
                                       GoogleCloudTtsAdapter(self.settings, usage, client=tts))
        sid = controller.start()['session_id']
        with patch('src.agents.booking_understanding.record_nlu_request') as reserve:
            for i in range(4):
                result = await controller.audio(sid, audio())
                self.assertEqual(result['session_id'], sid)
                if i < 3:
                    self.assertIsNone(result['booking'])
                reply = await controller.speak(sid, result['reply_id'])
                self.assertEqual(reply.mime, 'audio/wav')
        self.assertEqual(reserve.call_count, 4, 'Mọi lượt qua LLM, không fast path/rules')
        self.assertEqual(stt.recognize.call_count, 4)
        self.assertEqual(tts.synthesize_speech.call_count, 4)
        self.assertEqual(repo.get(result['booking']['id']).trip.vehicle_seats, 7)
        self.assertEqual(result['booking']['trip']['destination']['place_id'], 'seed:buu-dien')
        final_tts = tts.synthesize_speech.call_args.kwargs['request'].input.text
        self.assertIn(result['booking']['id'], final_tts)

    async def test_corrupt_reserved_units_fail_closed(self):
        self.path.write_text(json.dumps(dict(service='stt', status='reserved', reserved_units=-100))+'\n')
        client = Mock()
        with self.assertRaises(SttError) as caught:
            await GoogleCloudSttAdapter(self.settings, self.usage, client=client).transcribe(audio())
        self.assertEqual(caught.exception.code, 'invalid_ledger')
        client.recognize.assert_not_called()

    def test_non_finite_timeout_rejected(self):
        with self.assertRaises(ValueError):
            GoogleVoiceSettings(stt_timeout=float('nan'))

    async def test_tts_auth_failure_discards_client_without_retry(self):
        from google.rpc.error_details_pb2 import ErrorInfo
        client = Mock()
        client.synthesize_speech.side_effect = exceptions.Unauthenticated(
            'secret token must not be logged', error_info=ErrorInfo(reason='ACCESS_TOKEN_EXPIRED'))
        adapter = GoogleCloudTtsAdapter(self.settings, self.usage, client=client)
        with self.assertRaises(ServiceError):
            await adapter.synthesize('Chào')
        self.assertEqual(client.synthesize_speech.call_count, 1)
        client.transport.close.assert_called_once()
        self.assertIsNone(adapter.client)
        self.assertEqual(self.rows()[-1]['provider_reason'], 'ACCESS_TOKEN_EXPIRED')
        self.assertEqual(self.rows()[-1]['provider_http_status'], 401)
        self.assertNotIn('secret token', self.path.read_text())

    async def test_stt_connection_failure_discards_client_without_retry(self):
        client = Mock()
        client.recognize.side_effect = exceptions.ServiceUnavailable('sensitive provider message')
        adapter = GoogleCloudSttAdapter(self.settings, self.usage, client=client)
        with self.assertRaises(SttError):
            await adapter.transcribe(audio())
        self.assertEqual(client.recognize.call_count, 1)
        client.transport.close.assert_called_once()
        self.assertIsNone(adapter.client)
        self.assertEqual(self.rows()[-1]['provider_http_status'], 503)

    async def test_next_explicit_tts_turn_creates_new_adc_client(self):
        failed, fresh = Mock(), Mock()
        failed.synthesize_speech.side_effect = exceptions.Unauthenticated('not logged')
        fresh.synthesize_speech.return_value = texttospeech.SynthesizeSpeechResponse(audio_content=audio().wav)
        adapter = GoogleCloudTtsAdapter(self.settings, self.usage, client=failed)
        with self.assertRaises(ServiceError):
            await adapter.synthesize('Chào')
        fresh.synthesize_speech.assert_not_called()
        with patch('src.services.voice_booking.google.create_google_client', return_value=(fresh, 'test-project')) as factory:
            reply = await adapter.synthesize('Lượt mới')
        factory.assert_called_once()
        self.assertEqual(reply.mime, 'audio/wav')
        self.assertEqual(failed.synthesize_speech.call_count, 1)
        self.assertEqual(fresh.synthesize_speech.call_count, 1)
