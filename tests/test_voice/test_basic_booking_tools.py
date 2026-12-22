import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src.services.voice_booking.contracts import AddressCandidate, ConfirmedTrip, ServiceError
from src.services.voice_booking.tools import GoogleAddressResolver, SqliteBookingRepository


class ToolTests(unittest.IsolatedAsyncioTestCase):
    async def test_confirmed_request_is_persisted_and_readable(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'requests.sqlite3'
            trip = ConfirmedTrip(AddressCandidate('a', 'ga A', 10.8, 106.7), AddressCandidate('b', 'hồ B', 10.7, 106.8), 7)
            row = await SqliteBookingRepository(path).create(trip)
            self.assertEqual(SqliteBookingRepository(path).get(row.id), row)
            self.assertEqual(row.status, 'RECEIVED')

    async def test_repository_failure_does_not_return_fake_id(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = SqliteBookingRepository(Path(folder))
            with self.assertRaises(ServiceError):
                await repo.create(ConfirmedTrip(AddressCandidate('a', 'A', 1, 1), AddressCandidate('b', 'B', 1, 1), 4))

    async def test_commit_error_is_unknown_but_insert_error_is_known(self):
        trip = ConfirmedTrip(AddressCandidate('a', 'A', 1, 1), AddressCandidate('b', 'B', 1, 1), 4)
        with tempfile.TemporaryDirectory() as folder:
            repo = SqliteBookingRepository(Path(folder)/'requests.db')
            db = Mock()
            db.commit.side_effect = sqlite3.OperationalError('commit outcome unknown')
            with patch('src.services.voice_booking.tools.sqlite3.connect', return_value=db):
                with self.assertRaises(ServiceError) as caught:
                    await repo.create(trip)
            self.assertTrue(caught.exception.outcome_unknown)
            db = Mock()
            db.execute.side_effect = sqlite3.OperationalError('insert failed')
            with patch('src.services.voice_booking.tools.sqlite3.connect', return_value=db):
                with self.assertRaises(ServiceError) as caught:
                    await repo.create(trip)
            self.assertFalse(caught.exception.outcome_unknown)

    async def test_google_no_candidates_and_error_no_retry(self):
        http = Mock()
        http.get.return_value.status_code = 200
        http.get.return_value.json.return_value = {'status': 'ZERO_RESULTS'}
        resolver = GoogleAddressResolver('key', 'TP HCM', (10, 106, 12, 108), http=http)
        self.assertEqual(await resolver.search('A'), [])
        http.get.return_value.json.return_value = {'status': 'REQUEST_DENIED', 'error_message': 'secret'}
        with self.assertRaises(ServiceError) as caught:
            await resolver.search('A')
        self.assertNotIn('secret', str(caught.exception))
        self.assertEqual(http.get.call_count, 2)

    async def test_partial_and_outside_area_are_not_verified(self):
        http = Mock()
        http.get.return_value.status_code = 200
        def result(lat, partial):
            return dict(place_id=str(lat), formatted_address='A', partial_match=partial,
                        types=['street_address'], geometry=dict(location=dict(lat=lat, lng=107)))
        http.get.return_value.json.return_value = dict(status='OK', results=[result(11, True), result(20, False)])
        resolver = GoogleAddressResolver('key', 'TP HCM', (10, 106, 12, 108), http=http)
        candidates = await resolver.search('A')
        self.assertEqual(len(candidates), 1)
        self.assertTrue(candidates[0].partial)
