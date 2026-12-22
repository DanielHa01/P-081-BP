"""NLU doubles cho workflow/HTTP; không phải phép đo hiểu tiếng Việt của model."""
from src.services.voice_booking.contracts import SlotPatch

PAIRS = {
    'Đón tôi ở Bến xe Miền Đông mới đến chợ Bến Thành, xe bảy chỗ': ('Bến xe Miền Đông mới', 'chợ Bến Thành', 7),
    'Tôi muốn đi từ ga A đến hồ B': ('ga A', 'hồ B', None),
    'Từ ga A đến hồ B': ('ga A', 'hồ B', None),
    'Từ ga A đến hồ B, xe ô tô': ('ga A', 'hồ B', None),
    'Từ ga A đến hồ B, xe bảy chỗ': ('ga A', 'hồ B', 7),
    'Từ ga A đến hồ B, xe bốn chỗ': ('ga A', 'hồ B', 4),
    'Từ Vincom đến chợ Bến Thành, xe bảy chỗ': ('Vincom', 'chợ Bến Thành', 7),
    'Từ chợ Bến Thành đến bưu điện trung tâm bằng xe bảy chỗ': ('chợ Bến Thành', 'bưu điện trung tâm', 7),
    'Từ chợ Bến Thành đến bưu điện trung tâm Sài Gòn bằng xe bảy chỗ': ('chợ Bến Thành', 'bưu điện trung tâm Sài Gòn', 7),
    'Từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ': ('chợ Bến Thành', 'bưu điện trung tâm', 7),
    'Từ chợ Bến Thành đến bưu điện trung tâm, xe bốn chỗ': ('chợ Bến Thành', 'bưu điện trung tâm', 4),
    'Từ chợ Bến Thành đến bưu điện trung tâm': ('chợ Bến Thành', 'bưu điện trung tâm', None),
    'Từ chợ Bến Thành đến địa điểm không có trong seed, xe bảy chỗ': ('chợ Bến Thành', 'địa điểm không có trong seed', 7),
}


class ScriptedUnderstanding:
    async def parse(self, text, session):
        for utterance, values in PAIRS.items():
            if text.casefold() == utterance.casefold():
                return SlotPatch(*values)
        word = text.casefold()
        if word in {'đúng', 'đúng rồi', 'đồng ý', 'ừ', 'ừ, đúng rồi', 'dạ, đúng rồi ạ',
                    'vâng, chính xác ạ', 'dạ tôi đồng ý nhé', 'vâng ạ', 'dạ ạ', 'ừ ạ'}:
            return SlotPatch(dialogue_act='confirm')
        if word in {'không đặt nữa'}:
            return SlotPatch(dialogue_act='cancel')
        if word == 'không':
            return SlotPatch(dialogue_act='deny')
        if word == 'chọn số hai':
            return SlotPatch(dialogue_act='select', selected_candidate_id=getattr(session, session.waiting_for).candidates[1].place_id)
        if word in {'bảy', 'bảy chỗ'}:
            return SlotPatch(vehicle_seats=7)
        if word == 'cho tôi tới chợ bến thành':
            return SlotPatch(destination='chợ Bến Thành')
        if word == 'đón ở vincom':
            return SlotPatch(pickup='Vincom')
        if word == 'đón ở nhà thờ đức bà':
            return SlotPatch(pickup='nhà thờ Đức Bà')
        if word in {'để xem đã', 'dạ đồng ý nhưng chưa đặt nhé'}:
            return SlotPatch(understood=False, dialogue_act='unclear')
        raise AssertionError(f'Fixture chưa khai báo: {text}')
