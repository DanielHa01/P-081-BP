"""Adapter địa điểm và SQLite prototype; không tự retry/cache."""
from __future__ import annotations

import asyncio
import json
import re
import sqlite3
import unicodedata
import uuid
from contextlib import closing
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

import requests

from src.services.voice_booking.contracts import AddressCandidate, BookingRequest, ConfirmedTrip, ServiceError


class TrialBudget:
    """Quota riêng Maps/TTS, reserve trước request; không hoàn lại khi lỗi."""
    def __init__(self, path: Path, limits: dict[str, int]):
        self.path, self.limits = Path(path), limits

    def reserve(self, service, units=1):
        from src.services.voice_booking.support import ledger_lock

        with ledger_lock(self.path) as path:
            rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()] if path.exists() else []
            if any(row.get('service') not in {'maps', 'tts'} or type(row.get('units')) is not int or row['units'] <= 0 for row in rows):
                raise ServiceError(service, 'invalid_ledger')
            used = sum(row['units'] for row in rows if row['service'] == service)
            if units <= 0 or used + units > self.limits.get(service, 0):
                raise ServiceError(service, 'local_quota')
            with path.open('a', encoding='utf-8') as stream:
                stream.write(json.dumps(dict(service=service, units=units, at_utc=datetime.now(UTC).isoformat()))+'\n')
                stream.flush()
                import os
                os.fsync(stream.fileno())


class GoogleAddressResolver:
    source = 'google'
    def __init__(self, key, area, bounds, *, http=None, budget=None):
        if not key or not area or len(bounds) != 4:
            raise ValueError('Cần Google key, địa bàn và bounding box')
        south, west, north, east = bounds
        if not (-90 <= south < north <= 90 and -180 <= west < east <= 180):
            raise ValueError('Bounding box không hợp lệ')
        self.key, self.area, self.bounds = key, area, bounds
        self.http, self.budget = http or requests.Session(), budget

    async def search(self, query: str) -> list[AddressCandidate]:
        return await asyncio.to_thread(self._search, query)

    def _search(self, query):
        if self.budget:
            self.budget.reserve('maps')
        south, west, north, east = self.bounds
        try:
            response = self.http.get('https://maps.googleapis.com/maps/api/geocode/json',
                params=dict(address=f'{query}, {self.area}', components='country:VN', language='vi',
                            bounds=f'{south},{west}|{north},{east}', key=self.key), timeout=(3, 10), allow_redirects=False)
            if response.status_code != 200:
                raise ValueError()
            data = response.json()
            if data.get('status') == 'ZERO_RESULTS':
                return []
            if data.get('status') != 'OK':
                raise ValueError()
            candidates = []
            for item in data['results'][:5]:
                loc = item['geometry']['location']
                lat, lng = float(loc['lat']), float(loc['lng'])
                if not (south <= lat <= north and west <= lng <= east):
                    continue
                partial = bool(item.get('partial_match')) or not set(item.get('types', [])) & {'street_address', 'premise', 'subpremise', 'establishment', 'point_of_interest'}
                candidates.append(AddressCandidate(item['place_id'], item['formatted_address'], lat, lng, partial))
            return candidates
        except (requests.RequestException, ValueError, KeyError, TypeError):
            raise ServiceError('Maps', 'lookup_failed') from None

    def close(self):
        self.http.close()


class SeededAddressResolver:
    """Danh mục demo do dự án chuẩn bị, không phải Google/geocoding."""
    source = 'seed'

    def __init__(self, path):
        data = json.loads(Path(path).read_text(encoding='utf-8'))
        self.area = data['area']
        self.entries = data['places']
        self.index = {}
        ids = set()
        for item in self.entries:
            if not item['id'].startswith('seed:') or item['id'] in ids or not item['label'].strip():
                raise ValueError('Seed catalog không hợp lệ')
            ids.add(item['id'])
            candidate = AddressCandidate(item['id'], item['label'], None, None, source='seed')
            # Tên địa điểm hiển thị trước dấu phẩy cũng phải được nhận như alias.
            for alias in {self.normalize(x) for x in [item['label'], item['label'].split(',')[0], *item['aliases']]}:
                if not alias:
                    raise ValueError('Alias seed rỗng')
                self.index.setdefault(alias, []).append(candidate)

    @staticmethod
    def normalize(text):
        text = unicodedata.normalize('NFD', text.casefold().replace('đ', 'd'))
        text = ''.join(c for c in text if not unicodedata.combining(c))
        return ' '.join(re.sub(r'[^a-z0-9 ]', ' ', text).split())

    async def search(self, query: str) -> list[AddressCandidate]:
        direct = self.normalize(query)
        if direct in self.index:
            return list(self.index[direct])
        # Chỉ bỏ khung câu đã biết; không fuzzy/substrings hoặc bỏ phủ định/lựa chọn.
        text = unicodedata.normalize('NFC', query).casefold().strip(' ,.!?')
        text = re.sub(r'^(?:(?:dạ|vâng)[\s,]+)+', '', text)
        text = re.sub(r'^(?:(?:(?:cho\s+)?(?:tôi|em|mình)(?:\s+muốn)?(?:\s+đi)?\s+)?(?:đến|tới)|ở|tại)\s+', '', text)
        text = re.sub(r'(?:[\s,]+(?:ạ|nhé|nha))+$', '', text)
        key = self.normalize(text)
        if key not in self.index:
            key = re.sub(r' (?:o |tai )?(?:thanh pho ho chi minh|tp ho chi minh|tp hcm|tphcm|hcm)$', '', key)
        return list(self.index.get(key, []))


class SqliteBookingRepository:
    def __init__(self, path):
        self.path = Path(path)

    async def create(self, request: ConfirmedTrip) -> BookingRequest:
        return await asyncio.to_thread(self._create, request)

    def _create(self, request):
        if request.vehicle_seats not in (4, 7) or request.pickup.partial or request.destination.partial:
            raise ServiceError('Repository', 'invalid_trip')
        record = BookingRequest('REQ-'+uuid.uuid4().hex[:12].upper(), datetime.now(UTC).isoformat(), request)
        commit_attempted = False
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.path)) as db:
                db.execute('CREATE TABLE IF NOT EXISTS booking_requests (id TEXT PRIMARY KEY, payload TEXT NOT NULL)')
                db.execute('INSERT INTO booking_requests VALUES (?, ?)', (record.id, json.dumps(asdict(record), ensure_ascii=False)))
                commit_attempted = True
                db.commit()
            return record
        except (sqlite3.Error, OSError):
            raise ServiceError('Repository', 'write_failed', outcome_unknown=commit_attempted) from None

    def get(self, request_id):
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute('SELECT payload FROM booking_requests WHERE id = ?', (request_id,)).fetchone()
        if not row:
            return None
        data = json.loads(row[0])
        trip = data.pop('trip')
        return BookingRequest(trip=ConfirmedTrip(AddressCandidate(**trip['pickup']), AddressCandidate(**trip['destination']), trip['vehicle_seats']), **data)
