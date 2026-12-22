"""Workflow booking có state; không import SDK/provider."""
from __future__ import annotations

import time
import uuid

from src.agents.booking_understanding import normalized
from src.services.voice_booking.contracts import (
    AddressResolver,
    AddressSlot,
    BookingRepository,
    BookingSession,
    ConfirmedTrip,
    DialogueReply,
    ServiceError,
    Understanding,
)


class VoiceBookingFlow:
    def __init__(self, understanding: Understanding, resolver: AddressResolver, repository: BookingRepository):
        self.understanding, self.resolver, self.repository = understanding, resolver, repository
        self.current = None
        self.last_trace = []

    async def measured(self, stage, operation, **detail):
        started = time.perf_counter()
        try:
            value = await operation()
        except Exception as exc:
            self.last_trace.append(dict(stage=stage, status='error', latency_ms=(time.perf_counter()-started)*1000,
                                        code=getattr(exc, 'code', 'operation_failed'), **detail))
            raise
        row = dict(stage=stage, status='success', latency_ms=(time.perf_counter()-started)*1000, **detail)
        if stage == 'understanding':
            row.update(intent=value.intent, dialogue_act=value.dialogue_act,
                       updates={name:getattr(value,name) for name in ('pickup','destination','vehicle_seats')},
                       selected_candidate_id=value.selected_candidate_id)
        if stage == 'address':
            row['candidate_count'] = len(value)
        self.last_trace.append(row)
        return value

    def start(self) -> BookingSession:
        self.current = BookingSession(uuid.uuid4().hex)
        return self.current

    def session(self, session_id):
        if self.current is None or self.current.session_id != session_id:
            raise ValueError('Session không còn hoạt động; bắt đầu phiên mới')
        return self.current

    def reply(self, s, text):
        s.last_question = text
        return DialogueReply(text, s.phase, s.booking)

    async def handle_text(self, session_id: str, text: str) -> DialogueReply:
        self.last_trace = []
        s = self.session(session_id)
        text = normalized(text)
        if not text or len(text) > 2000:
            raise ValueError('Cần câu nói từ 1 đến 2000 ký tự')
        if s.phase in {'done', 'cancelled', 'write_unknown'}:
            return self.reply(s, 'Phiên đã kết thúc. Hãy bắt đầu phiên mới.' if not s.booking else self.success(s))
        patch = await self.measured('understanding', lambda: self.understanding.parse(text, s))
        if patch.intent != 'booking':
            return self.reply(s, 'Phiên này chỉ hỗ trợ đặt xe trong danh mục demo. Bác nói điểm đón, điểm đến và xe 4 hoặc 7 chỗ nhé.')
        act = patch.dialogue_act
        changed = any(getattr(patch, name) is not None for name in ('pickup', 'destination', 'vehicle_seats'))
        # Updates always invalidate prior confirmation, even a contradictory confirm+patch.
        if changed:
            if act in {'cancel', 'deny', 'unclear', 'select'}:
                return self.reply(s, 'Chưa rõ thông tin muốn sửa. Bác nói lại phần cần thay đổi nhé.')
            for name in ('pickup', 'destination'):
                value = getattr(patch, name)
                if value is not None:
                    setattr(s, name, AddressSlot(raw=value))
            if patch.vehicle_seats in (4, 7):
                s.vehicle_seats = patch.vehicle_seats
            return await self.advance(s)
        if act == 'cancel' or act == 'deny' and s.phase == 'confirm':
            s.phase = 'cancelled'
            return self.reply(s, 'Chưa tạo yêu cầu đặt xe.')
        if act == 'deny' and s.phase == 'resolve':
            name = s.waiting_for
            setattr(s, name, AddressSlot())
            s.phase = 'collect'
            label = 'điểm đón' if name == 'pickup' else 'điểm đến'
            return self.reply(s, f'Bác muốn sửa {label} thành địa điểm nào? Các thông tin còn lại được giữ nguyên.')
        if s.phase == 'confirm' and act == 'confirm':
            # The workflow alone authorizes persistence of an already confirmed trip.
            if not s.pickup.confirmed or not s.destination.confirmed or s.vehicle_seats not in (4, 7):
                return await self.advance(s)
            s.phase = 'create'
            try:
                s.booking = await self.measured('booking', lambda: self.repository.create(ConfirmedTrip(s.pickup.confirmed, s.destination.confirmed, s.vehicle_seats)))
            except ServiceError as exc:
                s.phase = 'write_unknown' if exc.outcome_unknown else 'confirm'
                return self.reply(s, 'Chưa xác định được yêu cầu đã lưu hay chưa. Không tự gửi lại.' if exc.outcome_unknown else 'Không lưu được yêu cầu. Không tự gửi lại.')
            s.phase = 'done'
            return self.reply(s, self.success(s))
        if s.phase == 'resolve':
            slot = getattr(s, s.waiting_for)
            selected = patch.selected_candidate_id if act == 'select' else None
            if act == 'confirm' and len(slot.candidates) == 1:
                selected = slot.candidates[0].place_id
            match = [c for c in slot.candidates if c.place_id == selected and not c.partial]
            if match:
                slot.confirmed = match[0]
                return await self.advance(s)
            return self.reply(s, 'Bác chọn số địa điểm hoặc nói rõ thêm địa chỉ nhé.')
        if s.phase == 'confirm':
            return self.reply(s, self.summary(s)+' Bác đồng ý tạo yêu cầu hay không?')
        return await self.advance(s)

    async def advance(self, s):
        for name, prompt in (('pickup', 'Bác muốn đón ở đâu?'), ('destination', 'Bác muốn đến đâu?')):
            if not getattr(s, name).raw:
                s.phase, s.waiting_for = 'collect', name
                return self.reply(s, prompt)
        if s.vehicle_seats not in (4, 7):
            s.phase, s.waiting_for = 'collect', 'vehicle_seats'
            return self.reply(s, 'Bác chọn xe 4 chỗ hay 7 chỗ?')
        for name in ('pickup', 'destination'):
            slot = getattr(s, name)
            if slot.confirmed:
                continue
            s.phase, s.waiting_for = 'resolve', name
            if not slot.candidates:
                slot.candidates = await self.measured('address', lambda: self.resolver.search(slot.raw), slot=name, query=slot.raw)
            label = 'điểm đón' if name == 'pickup' else 'điểm đến'
            if not slot.candidates or all(c.partial for c in slot.candidates):
                if getattr(self.resolver, 'source', '') == 'seed':
                    return self.reply(s, f'Chưa tìm thấy {label} trong danh mục demo. Bác nói tên trong mục Các địa điểm được hỗ trợ trên giao diện nhé.')
                return self.reply(s, f'Chưa xác minh được {label}. Bác nói thêm chi nhánh, quận hoặc thành phố nhé.')
            options = '; '.join(f'{i}. {c.label}'+(' (chưa đủ cụ thể)' if c.partial else '') for i, c in enumerate(slot.candidates, 1))
            return self.reply(s, f'Xác nhận {label}: {options}. '+('Đúng địa điểm này không?' if len(slot.candidates) == 1 else 'Bác chọn số nào?'))
        s.phase, s.waiting_for = 'confirm', 'confirmation'
        return self.reply(s, self.summary(s)+' Bác đồng ý tạo yêu cầu chứ?')

    @staticmethod
    def summary(s):
        return f'Đón tại {s.pickup.confirmed.label}, đến {s.destination.confirmed.label}, xe {s.vehicle_seats} chỗ.'

    @staticmethod
    def success(s):
        return f'Đã ghi nhận yêu cầu thử nghiệm. Mã yêu cầu {s.booking.id}. Chưa xác nhận có tài xế.'
