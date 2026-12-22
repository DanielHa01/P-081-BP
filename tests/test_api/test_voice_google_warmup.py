import asyncio
import io
import json
import wave
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI

from src.main import lifespan
from src.services.voice_booking.contracts import AudioInput, ServiceError, SttError
from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage
from src.services.voice_booking.stt import GoogleCloudSttAdapter
from src.services.voice_booking.tts import GoogleCloudTtsAdapter


def wav():
    data = io.BytesIO()
    with wave.open(data, 'wb') as output:
        output.setparams((1, 2, 16000, 0, 'NONE', 'not compressed'))
        output.writeframes(bytes(320))
    return data.getvalue()


@pytest.mark.asyncio
async def test_aoede_streaming_preserves_all_samples_across_provider_chunks():
    tts = pytest.importorskip('google.cloud.texttospeech')
    from src.services.voice_booking.voice_pcm import wav_to_pcm

    pcm = b'\x01\x02' * 2400
    data = io.BytesIO()
    with wave.open(data, 'wb') as output:
        output.setparams((1, 2, 24000, 0, 'NONE', 'not compressed'))
        output.writeframes(pcm)

    client, usage = Mock(), Mock()
    parts = iter(SimpleNamespace(audio_content=x) for x in (b'', pcm[:1201], pcm[1201:]))
    client.streaming_synthesize.return_value = parts
    adapter = GoogleCloudTtsAdapter(GoogleVoiceSettings(tts_streaming=True), usage, client=client)

    chunks = [chunk async for chunk in adapter.stream_pcm('Điểm đón là Ga Hà Nội.')]
    assert len(chunks) > 1 and b''.join(chunks) == wav_to_pcm(data.getvalue())
    request = client.streaming_synthesize.call_args.kwargs
    config, text = list(request['requests'])
    assert config.streaming_config.streaming_audio_config.audio_encoding == tts.AudioEncoding.PCM
    assert text.input.text == 'Điểm đón là Ga Hà Nội.' and request['retry'] is None
    usage.reserve.assert_called_once()
    assert usage.finish.call_args.kwargs['output_bytes'] == len(pcm)


@pytest.fixture(params=['stt', 'tts'])
def voice(request):
    service = request.param
    settings = GoogleVoiceSettings(project='fixture')
    usage = Mock()
    client = Mock()
    if service == 'stt':
        client.recognize.return_value = SimpleNamespace(
            results=[SimpleNamespace(alternatives=[SimpleNamespace(transcript='fixture')])],
            metadata=SimpleNamespace(total_billed_duration=None),
        )
        adapter = GoogleCloudSttAdapter(settings, usage)
        return adapter, usage, client, client.recognize, lambda: adapter.transcribe(AudioInput(wav()))

    client.synthesize_speech.return_value = SimpleNamespace(audio_content=wav())
    adapter = GoogleCloudTtsAdapter(settings, usage)
    return adapter, usage, client, client.synthesize_speech, lambda: adapter.synthesize('fixture')


@pytest.fixture
def voice_sdk(voice):
    module = 'speech_v2' if isinstance(voice[0], GoogleCloudSttAdapter) else 'texttospeech'
    pytest.importorskip(f'google.cloud.{module}')
    return voice


def test_background_warmup_reuses_the_rpc_client_without_reserving_quota(monkeypatch, voice_sdk):
    adapter, usage, client, rpc, infer = voice_sdk
    create = Mock(return_value=(client, 'fixture'))
    monkeypatch.setattr('src.services.voice_booking.google.create_google_client', create)

    async def exercise():
        await adapter.warmup()
        rpc.assert_not_called()
        usage.reserve.assert_not_called()
        await infer()

    asyncio.run(exercise())
    create.assert_called_once()
    rpc.assert_called_once()
    usage.reserve.assert_called_once()
    adapter.close()
    adapter.close()
    client.transport.close.assert_called_once()


def test_first_turn_racing_warmup_builds_one_client(monkeypatch, voice_sdk):
    adapter, _, client, rpc, infer = voice_sdk
    creating, release = Event(), Event()

    def make_client(*_args):
        creating.set()
        if not release.wait(5):
            raise TimeoutError('fixture did not release client creation')
        return client, 'fixture'

    create = Mock(side_effect=make_client)
    monkeypatch.setattr('src.services.voice_booking.google.create_google_client', create)

    async def exercise():
        warmup = asyncio.create_task(adapter.warmup())
        try:
            assert await asyncio.to_thread(creating.wait, 5)
            first_turn = asyncio.create_task(infer())
            await asyncio.sleep(0)
        finally:
            release.set()
        await asyncio.gather(warmup, first_turn)

    asyncio.run(exercise())
    create.assert_called_once()
    rpc.assert_called_once()
    adapter.close()


def test_failed_warmup_does_not_block_the_next_real_turn(monkeypatch, caplog, voice_sdk):
    adapter, usage, client, rpc, infer = voice_sdk
    create = Mock(side_effect=[RuntimeError('sensitive fixture'), (client, 'fixture')])
    monkeypatch.setattr('src.services.voice_booking.google.create_google_client', create)

    async def exercise():
        await adapter.warmup()
        usage.reserve.assert_not_called()
        await infer()

    asyncio.run(exercise())
    assert create.call_count == 2
    assert 'sensitive fixture' not in caplog.text
    usage.reserve.assert_called_once()
    rpc.assert_called_once()
    adapter.close()


def test_delayed_warmup_worker_cannot_publish_a_client_after_close(monkeypatch, voice):
    adapter, _, client, _, _ = voice
    entered, release = Event(), Event()
    get_client = adapter._get_client
    create = Mock(return_value=(client, 'fixture'))
    monkeypatch.setattr('src.services.voice_booking.google.create_google_client', create)

    def delayed_get_client():
        entered.set()
        if not release.wait(5):
            raise TimeoutError('fixture did not release delayed worker')
        return get_client()

    monkeypatch.setattr(adapter, '_get_client', delayed_get_client)

    async def exercise():
        worker = asyncio.create_task(adapter.warmup())
        try:
            assert await asyncio.to_thread(entered.wait, 5)
            adapter.close()
        finally:
            release.set()
        await worker

    asyncio.run(exercise())
    create.assert_not_called()
    assert adapter.client is None


def test_provider_failure_discards_client_without_retrying_the_rpc(monkeypatch, voice_sdk):
    from google.api_core.exceptions import ServiceUnavailable

    adapter, usage, client, rpc, infer = voice_sdk
    failing_client = Mock()
    failed_rpc = failing_client.recognize if isinstance(adapter, GoogleCloudSttAdapter) else failing_client.synthesize_speech
    failed_rpc.side_effect = ServiceUnavailable('fixture')
    create = Mock(side_effect=[(failing_client, 'fixture'), (client, 'fixture')])
    monkeypatch.setattr('src.services.voice_booking.google.create_google_client', create)

    async def exercise():
        await adapter.warmup()
        with pytest.raises(ServiceError) as error:
            await infer()
        assert error.value.code == 'connection'
        failed_rpc.assert_called_once()
        create.assert_called_once()
        await infer()

    asyncio.run(exercise())
    assert create.call_count == 2
    assert usage.reserve.call_count == 2
    failing_client.transport.close.assert_called_once()
    rpc.assert_called_once()
    adapter.close()


@pytest.fixture
def tts_near_cap(tmp_path):
    pytest.importorskip('google.cloud.texttospeech')
    settings = GoogleVoiceSettings(project='fixture')
    ledger = tmp_path / 'google-usage.jsonl'
    usage = GoogleVoiceUsage(ledger, tts_characters=settings.tts_limit_characters)
    usage.reserve('tts', 9958, settings.tts_voice)
    client = Mock()
    return GoogleCloudTtsAdapter(settings, usage, client=client), client.synthesize_speech, ledger


def test_tts_rejects_over_local_cap_before_reservation_or_google_rpc(tts_near_cap):
    adapter, rpc, ledger = tts_near_cap
    previous = ledger.read_bytes()

    with pytest.raises(ServiceError) as error:
        asyncio.run(adapter.synthesize('a' * 43))

    assert error.value.code == 'local_quota'
    assert not error.value.outcome_unknown
    rpc.assert_not_called()
    assert ledger.read_bytes() == previous
    adapter.close()


def test_tts_opt_out_keeps_ledger_and_stt_cap_and_can_be_turned_off(tmp_path):
    pytest.importorskip('google.cloud.texttospeech')
    profile = {'GOOGLE_TTS_DISABLE_LOCAL_CAP': '1', 'GOOGLE_STT_LIMIT_SECONDS': '3'}
    settings = GoogleVoiceSettings.from_env(lambda name: profile.get(name, ''))
    ledger = tmp_path / 'google-usage.jsonl'
    usage = GoogleVoiceUsage(ledger, stt_seconds=settings.stt_limit_seconds,
                             tts_characters=settings.tts_limit_characters,
                             disable_tts_local_cap=settings.disable_tts_local_cap)
    usage.reserve('tts', 9958, settings.tts_voice)
    usage.reserve('stt', 3, settings.stt_model)
    previous = ledger.read_bytes()
    client = Mock()
    client.synthesize_speech.return_value = SimpleNamespace(audio_content=wav())
    adapter = GoogleCloudTtsAdapter(settings, usage, client=client)

    assert asyncio.run(adapter.synthesize('a' * 43)).data == wav()
    client.synthesize_speech.assert_called_once()
    assert client.synthesize_speech.call_args.kwargs['retry'] is None
    assert ledger.read_bytes().startswith(previous)
    rows = list(map(json.loads, ledger.read_text(encoding='utf-8').splitlines()))
    assert [(row['service'], row['status']) for row in rows[-2:]] == [('tts', 'reserved'), ('tts', 'success')]
    assert rows[-2]['reserved_units'] == 43
    assert rows[-2]['attempt_id'] == rows[-1]['attempt_id']

    updated = ledger.read_bytes()
    with pytest.raises(ServiceError) as stt_error:
        usage.reserve('stt', 1, settings.stt_model)
    assert (stt_error.value.service, stt_error.value.code) == ('STT', 'quota')
    profile['GOOGLE_TTS_DISABLE_LOCAL_CAP'] = '0'
    capped = GoogleVoiceSettings.from_env(lambda name: profile.get(name, ''))
    restored = GoogleVoiceUsage(ledger, tts_characters=capped.tts_limit_characters,
                                 disable_tts_local_cap=capped.disable_tts_local_cap)
    with pytest.raises(ServiceError) as tts_error:
        restored.reserve('tts', 1, capped.tts_voice)
    assert (tts_error.value.service, tts_error.value.code) == ('TTS', 'quota')
    assert ledger.read_bytes() == updated
    adapter.close()


def test_tts_opt_out_does_not_allow_unreadable_ledger(tmp_path):
    ledger = tmp_path / 'google-usage.jsonl'
    ledger.write_text('broken record\n', encoding='utf-8')
    usage = GoogleVoiceUsage(ledger, disable_tts_local_cap=True)

    with pytest.raises(ServiceError) as error:
        usage.reserve('tts', 43, 'fixture')

    assert error.value.code == 'invalid_ledger'
    assert ledger.read_text(encoding='utf-8') == 'broken record\n'


def test_tts_opt_out_rejects_ambiguous_setting():
    with pytest.raises(ValueError, match='GOOGLE_TTS_DISABLE_LOCAL_CAP'):
        GoogleVoiceSettings.from_env(lambda name: 'maybe' if name == 'GOOGLE_TTS_DISABLE_LOCAL_CAP' else '')


@pytest.mark.parametrize('flag', ['', '0', '1'])
def test_stt_local_cap_switch_preserves_reservations_and_success(tmp_path, flag):
    pytest.importorskip('google.cloud.speech_v2')
    settings = GoogleVoiceSettings.from_env(lambda name: {'GOOGLE_CLOUD_PROJECT': 'fixture',
                                                           'GOOGLE_STT_DISABLE_LOCAL_CAP': flag}.get(name, ''))
    assert settings.stt_limit_seconds == 600
    ledger = tmp_path / 'google-usage.jsonl'
    usage = GoogleVoiceUsage(ledger, stt_seconds=settings.stt_limit_seconds,
                             disable_stt_local_cap=settings.disable_stt_local_cap)
    with pytest.raises(ServiceError) as tts_error:
        usage.reserve('tts', 10001, settings.tts_voice)
    assert tts_error.value.code == 'quota'
    usage.reserve('stt', 600, settings.stt_model)
    previous = ledger.read_bytes()
    client = Mock()
    client.recognize.return_value = SimpleNamespace(
        results=[SimpleNamespace(alternatives=[SimpleNamespace(transcript='fixture')])],
        metadata=SimpleNamespace(total_billed_duration=None),
    )
    adapter = GoogleCloudSttAdapter(settings, usage, client=client)

    if flag == '1':
        assert asyncio.run(adapter.transcribe(AudioInput(wav()))).transcript == 'fixture'
        client.recognize.assert_called_once()
        assert client.recognize.call_args.kwargs['retry'] is None
        assert ledger.read_bytes().startswith(previous)
        rows = list(map(json.loads, ledger.read_text(encoding='utf-8').splitlines()))
        assert [row['status'] for row in rows] == ['reserved', 'reserved', 'success']
        assert [row['reserved_units'] for row in rows[:-1]] == [600, 1]
        assert rows[-2]['attempt_id'] == rows[-1]['attempt_id']
    else:
        with pytest.raises(SttError) as error:
            asyncio.run(adapter.transcribe(AudioInput(wav())))
        assert error.value.code == 'local_quota' and not error.value.outcome_unknown
        client.recognize.assert_not_called()
        assert ledger.read_bytes() == previous
    adapter.close()


@pytest.mark.parametrize(('exception_name', 'code'), [('ResourceExhausted', 'quota'), ('PermissionDenied', 'authentication')])
def test_stt_cap_opt_out_still_keeps_google_failure_and_reservation(tmp_path, exception_name, code):
    pytest.importorskip('google.cloud.speech_v2')
    from google.api_core import exceptions

    settings = GoogleVoiceSettings(project='fixture')
    ledger = tmp_path / 'google-usage.jsonl'
    usage = GoogleVoiceUsage(ledger, disable_stt_local_cap=True)
    usage.reserve('stt', 600, settings.stt_model)
    client = Mock()
    client.recognize.side_effect = getattr(exceptions, exception_name)('stubbed provider error')
    adapter = GoogleCloudSttAdapter(settings, usage, client=client)

    with pytest.raises(SttError) as error:
        asyncio.run(adapter.transcribe(AudioInput(wav())))
    assert error.value.code == code and not error.value.outcome_unknown
    client.recognize.assert_called_once()
    assert client.recognize.call_args.kwargs['retry'] is None
    rows = list(map(json.loads, ledger.read_text(encoding='utf-8').splitlines()))
    assert [row['status'] for row in rows] == ['reserved', 'reserved', 'error']
    assert rows[-2]['reserved_units'] == 1 and rows[-2]['attempt_id'] == rows[-1]['attempt_id']
    assert rows[-1]['code'] == code and rows[-1]['provider_error_type'] == exception_name
    adapter.close()


def test_stt_opt_out_rejects_ambiguous_setting():
    with pytest.raises(ValueError, match='GOOGLE_STT_DISABLE_LOCAL_CAP'):
        GoogleVoiceSettings.from_env(lambda name: 'yes' if name == 'GOOGLE_STT_DISABLE_LOCAL_CAP' else '')


@pytest.mark.parametrize('failure', ['provider_quota', 'invalid_audio'])
def test_tts_distinguishes_google_quota_from_invalid_returned_audio(tts_near_cap, failure):
    from google.api_core.exceptions import ResourceExhausted

    adapter, rpc, ledger = tts_near_cap
    reservations_at_rpc = []

    def synthesize(**_kwargs):
        reservations_at_rpc.extend(
            row['reserved_units'] for row in map(json.loads, ledger.read_text(encoding='utf-8').splitlines())
        )
        if failure == 'provider_quota':
            raise ResourceExhausted('mock upstream quota')
        return SimpleNamespace(audio_content=b'not a WAV')

    rpc.side_effect = synthesize
    with pytest.raises(ServiceError) as error:
        asyncio.run(adapter.synthesize('a' * 42))

    assert error.value.code == failure
    assert not error.value.outcome_unknown
    rpc.assert_called_once()
    assert rpc.call_args.kwargs['retry'] is None
    assert reservations_at_rpc == [9958, 42]
    rows = list(map(json.loads, ledger.read_text(encoding='utf-8').splitlines()))
    assert [row['status'] for row in rows] == ['reserved', 'reserved', 'error']
    assert rows[-1]['code'] == failure
    adapter.close()


def test_lifespan_serves_during_warmup_and_joins_workers_before_close(monkeypatch):
    order = []
    close = Mock()

    async def exercise():
        ready, finish, purging = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def warmup(service):
            order.append(f'{service}.start')
            if len(order) == 3:
                ready.set()
            await finish.wait()
            order.append(f'{service}.end')

        async def purge():
            purging.set()
            await asyncio.Future()

        monkeypatch.setattr('src.main.run_periodically', purge)
        host = SimpleNamespace(
            stt=SimpleNamespace(warmup=lambda: warmup('stt')),
            tts=SimpleNamespace(warmup=lambda: warmup('tts')),
            prepare_capture=lambda: warmup('vad'),
            close=close,
        )
        settings = SimpleNamespace(
            app_name='fixture', app_env='test', gsm_voice_ws_url='ws://localhost',
            gsm_manual_input_policy='VOICE_FIRST', gsm_human_relay_qa=False, gsm_release_voice_mode=None,
            gsm_obs_enabled=False, gsm_livekit_native_graph_qa=False, gsm_livekit_baseline_mode='',
            gsm_livekit_api_url='', livekit_production_enabled=False,
        )
        monkeypatch.setattr('src.main.get_settings', lambda: settings)
        monkeypatch.setattr('src.services.voice_booking.host.configured_host', lambda _: host)
        app = FastAPI()
        life = lifespan(app)
        await asyncio.wait_for(life.__aenter__(), timeout=2)
        try:
            await asyncio.wait_for(ready.wait(), timeout=2)
            await asyncio.wait_for(purging.wait(), timeout=2)
            assert app.state.voice_host is host
            shutdown = asyncio.create_task(life.__aexit__(None, None, None))
            await asyncio.sleep(0)
            close.assert_not_called()
        finally:
            finish.set()
            if 'shutdown' not in locals():
                await life.__aexit__(None, None, None)
        await asyncio.wait_for(shutdown, timeout=2)

    asyncio.run(exercise())
    assert set(order[:3]) == {'stt.start', 'tts.start', 'vad.start'}
    assert set(order[3:]) == {'stt.end', 'tts.end', 'vad.end'}
    close.assert_called_once()
