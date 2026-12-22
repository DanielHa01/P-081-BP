"""Hiểu hội thoại booking bằng LLM: một request cho mỗi lượt."""
from __future__ import annotations

import asyncio
import json
import time
import unicodedata
from dataclasses import asdict
from pathlib import Path

from src.services.voice_booking.contracts import BookingSession, ServiceError, SlotPatch
from src.services.voice_booking.groq import GroqBookingClient as GroqBookingClient
from src.services.voice_booking.groq import post_completion, structured_payload
from src.services.voice_booking.support import record_nlu_request

ACTS = ('provide', 'correct', 'select', 'confirm', 'deny', 'cancel', 'unclear')
INTENTS = ('booking', 'out_of_scope')
NULLABLE = {'type': ['string', 'null']}
PROPERTIES = {key: NULLABLE for key in ('pickup_update', 'destination_update', 'vehicle_evidence', 'act_evidence', 'selected_candidate_id')}
PROPERTIES.update(intent={'type': 'string', 'enum': list(INTENTS)},
                  dialogue_act={'type': 'string', 'enum': list(ACTS)},
                  vehicle_seats_update={'type': ['integer', 'null'], 'enum': [4, 7, None]})
for _field in ('pickup_update', 'destination_update'):
    PROPERTIES[_field] = dict(NULLABLE, description='EXACT substring copied from the CURRENT utterance only. Never expand to a catalog label or add city. Null when not newly spoken.')
SCHEMA = dict(type='object', properties=PROPERTIES, required=list(PROPERTIES), additionalProperties=False)


def normalized(text):
    return unicodedata.normalize('NFC', text).strip().rstrip('.!?').strip()


def validate_interpretation(data, text, session):
    """Kiểm tra cấu trúc/evidence/ID; không bảo đảm mọi ngữ nghĩa LLM đều đúng."""
    if not isinstance(data, dict) or set(data) != set(PROPERTIES):
        raise ValueError('invalid_schema')
    data = {dict(pickup_update='pickup', destination_update='destination', vehicle_seats_update='vehicle_seats').get(k, k): v for k, v in data.items()}
    if data['intent'] not in INTENTS or data['dialogue_act'] not in ACTS:
        raise ValueError('invalid_enum')
    for key in ('pickup', 'destination', 'vehicle_evidence', 'act_evidence'):
        value = data[key]
        if value is not None and (not isinstance(value, str) or not value.strip() or value.casefold() not in text.casefold()):
            raise ValueError('invalid_evidence')
    seats = data['vehicle_seats']
    if seats is not None and (type(seats) is not int or seats not in (4, 7)):
        raise ValueError('invalid_vehicle')
    if (seats is None) != (data['vehicle_evidence'] is None):
        raise ValueError('missing_vehicle_evidence')
    if seats is not None:
        tokens = normalized(data['vehicle_evidence']).casefold().replace(',', ' ').split()
        if not any(word in tokens for word in ({'4', 'bốn'} if seats == 4 else {'7', 'bảy'})):
            raise ValueError('invalid_vehicle_evidence')
        if 'chỗ' not in tokens and session.waiting_for != 'vehicle_seats':
            raise ValueError('vehicle_requires_context')
    act, selected = data['dialogue_act'], data['selected_candidate_id']
    if act != 'unclear' and data['act_evidence'] is None:
        raise ValueError('missing_act_evidence')
    if selected is not None:
        if not isinstance(selected, str) or act != 'select' or session.phase != 'resolve' or session.waiting_for not in ('pickup', 'destination'):
            raise ValueError('invalid_selection_phase')
        allowed = [c.place_id for c in getattr(session, session.waiting_for).candidates if not c.partial]
        if selected not in allowed:
            raise ValueError('unknown_candidate')
    elif act == 'select':
        raise ValueError('missing_selection')
    if data['intent'] == 'out_of_scope' and (act != 'unclear' or any(data[k] is not None for k in
                                                ('pickup', 'destination', 'vehicle_seats', 'selected_candidate_id'))):
        raise ValueError('out_of_scope_updates')
    return SlotPatch(data['pickup'], data['destination'], seats, act != 'unclear', data['intent'], act, selected)


class LlmBookingUnderstanding:
    """Hiểu mỗi lượt bằng LLM, kiểm tra evidence trước khi cập nhật workflow."""
    def __init__(self, client, catalog=()):
        self.client, self.catalog = client, list(catalog)
        self.prompt = Path(__file__).with_name('voice_booking_prompt.md').read_text(encoding='utf-8')
        self.last_diagnostic = None

    async def parse(self, text: str, session: BookingSession) -> SlotPatch:
        text = normalized(text)
        if not text or len(text) > 2000:
            raise ValueError('Cần câu nói từ 1 đến 2000 ký tự')
        return await asyncio.to_thread(self._parse, text, session)

    def _parse(self, text, session):
        import requests

        context = dict(phase=session.phase, waiting_for=session.waiting_for, last_question=session.last_question,
                       pickup=asdict(session.pickup), destination=asdict(session.destination),
                       vehicle_seats=session.vehicle_seats,
                       catalog_aliases=[alias for item in self.catalog for alias in item['aliases']], utterance=text)
        self.last_diagnostic = None
        started = time.perf_counter()
        try:
            try:
                record_nlu_request(self.client.ledger)
            except (ValueError, OSError, RuntimeError):
                raise ServiceError('NLU', 'ledger_error') from None
            remaining = None
            payload = structured_payload(
                self.client.model, prompt=self.prompt, data=context, name='booking_turn', schema=SCHEMA, max_tokens=768,
            )
            response = post_completion(self.client, payload)
            if response.status_code != 200:
                raise ServiceError('NLU', 'http_'+str(response.status_code))
            choice = response.json()['choices'][0]
            if choice['finish_reason'] != 'stop':
                raise ValueError('incomplete_output')
            result = validate_interpretation(json.loads(choice['message']['content']), text, session)
            self.last_diagnostic = dict(latency_ms=(time.perf_counter()-started)*1000, remaining_requests=remaining,
                                        model=self.client.model, intent=result.intent, dialogue_act=result.dialogue_act)
            return result
        except ServiceError:
            raise
        except requests.RequestException:
            raise ServiceError('NLU', 'connection_or_timeout') from None
        except (ValueError, KeyError, IndexError, TypeError):
            raise ServiceError('NLU', 'invalid_output') from None
        except RuntimeError:
            raise ServiceError('NLU', 'runtime_error') from None
