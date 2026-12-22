"""Controller prototype: booking trước, TTS ở request riêng để UI không chờ."""
from __future__ import annotations

import time
import uuid
from dataclasses import asdict

from src.services.voice_booking.contracts import AudioInput, DialogueReply, ServiceError, SttProvider, TtsAdapter


class BookingController:
    def __init__(self, flow, stt: SttProvider, tts: TtsAdapter):
        self.flow, self.stt, self.tts = flow, stt, tts
        self.pending = None

    def start(self):
        s = self.flow.start()
        prompt = ('Bác muốn đón và đến địa điểm nào trong danh mục demo? Ví dụ từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ.'
                  if getattr(self.flow.resolver, 'source', '') == 'seed' else
                  'Bác muốn đón ở đâu và đến đâu? Bác có thể nói tên địa điểm kèm quận hoặc thành phố.')
        s.last_question = prompt
        return self._reply(s.session_id, DialogueReply(prompt, 'collect'),
                           trace=[dict(stage='workflow', status='success', latency_ms=None, phase='collect', waiting_for='request')])

    def _reply(self, sid, reply, **extra):
        reply_id = uuid.uuid4().hex
        self.pending = (sid, reply_id, reply.text)
        s = self.flow.session(sid)
        return dict(session_id=sid, reply_id=reply_id, text=reply.text, phase=reply.phase,
                    booking=asdict(reply.booking) if reply.booking else None,
                    slots=dict(pickup=s.pickup.raw, destination=s.destination.raw, vehicle_seats=s.vehicle_seats),
                    acceptance='Prototype — chưa live-verified', **extra)

    async def text(self, sid, text):
        started = time.perf_counter()
        before = self.flow.session(sid).phase
        previous_waiting_for = self.flow.session(sid).waiting_for
        def trace(status):
            s = self.flow.session(sid)
            return list(self.flow.last_trace)+[dict(stage='workflow', status=status,
                latency_ms=(time.perf_counter()-started)*1000, scope='includes_understanding_address_booking',
                previous_phase=before, previous_waiting_for=previous_waiting_for, phase=s.phase, waiting_for=s.waiting_for)]
        try:
            reply = await self.flow.handle_text(sid, text)
            return self._reply(sid, reply, transcript=text, input_kind='text', trace=trace('success'))
        except ServiceError as exc:
            s = self.flow.session(sid)
            message = f'Chưa xử lý được lượt này ({exc.service}: {exc.code}). Không tự retry.'
            return self._reply(sid, DialogueReply(message, s.phase, s.booking), transcript=text, error=message,
                               input_kind='text', trace=trace('error'))

    async def audio(self, sid, audio: AudioInput):
        self.flow.session(sid)
        started = time.perf_counter()
        try:
            result = await self.stt.transcribe(audio)
        except ServiceError as exc:
            exc.trace = [dict(stage='stt', status='error', code=exc.code, latency_ms=(time.perf_counter()-started)*1000)]
            raise
        stt_trace = dict(stage='stt', status='success', latency_ms=result.latency_ms,
                         provider=result.provider, model=result.model, transcript=result.transcript,
                         audio_duration_s=result.audio_duration_s)
        if not result.transcript.strip():
            s = self.flow.session(sid)
            return self._reply(sid, DialogueReply('Chưa nghe được lời nói. Bác nói lại giúp em nhé.', s.phase, s.booking),
                               stt=asdict(result), input_kind='audio', trace=[stt_trace])
        response = await self.text(sid, result.transcript)
        response['stt'] = asdict(result)
        response['input_kind'] = 'audio'
        response['trace'].insert(0, stt_trace)
        return response

    async def speak(self, sid, reply_id):
        self.flow.session(sid)
        if not self.pending or self.pending[:2] != (sid, reply_id):
            raise ServiceError('TTS', 'reply_not_pending')
        text = self.pending[2]
        self.pending = None  # reserve lượt phát trước request; lỗi không tự gửi lại
        started = time.perf_counter()
        try:
            return await self.tts.synthesize(text)
        except ServiceError as exc:
            exc.trace = [dict(stage='tts', status='error', code=exc.code, latency_ms=(time.perf_counter()-started)*1000)]
            raise

    def close(self):
        for service in (self.stt, self.tts, self.flow.resolver):
            close = getattr(service, 'close', None)
            if close:
                close()


class PendingProvider:
    async def search(self, query):
        raise ServiceError('Maps', 'PROVIDER_PENDING')

    async def synthesize(self, text):
        raise ServiceError('TTS', 'TTS_PROVIDER_PENDING')
