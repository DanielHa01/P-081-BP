import tempfile
import unittest
from pathlib import Path

from booking_fixtures import ScriptedUnderstanding
from test_basic_dialogue import Repository

from src.services.voice_booking.flow import VoiceBookingFlow
from src.services.voice_booking.tools import SeededAddressResolver, SqliteBookingRepository

CATALOG = Path(__file__).resolve().parents[2]/'src/services/voice_booking/places.json'


class SeedTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.resolver = SeededAddressResolver(CATALOG)

    async def test_accentless_alias_is_exact_and_has_seed_provenance(self):
        results = await self.resolver.search('cho ben thanh')
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].source, 'seed')
        self.assertTrue(results[0].place_id.startswith('seed:'))
        self.assertIsNone(results[0].latitude)

    async def test_unknown_address_is_not_fuzzy_guessed(self):
        self.assertEqual(await self.resolver.search('chợ không tồn tại'), [])
        self.assertEqual(await self.resolver.search(''), [])

    async def test_displayed_place_name_and_spoken_wrappers_resolve(self):
        for text in ['Bưu điện trung tâm Sài Gòn',
                     'Dạ đến bưu điện trung tâm Sài Gòn nhé',
                     'Bưu điện trung tâm ở thành phố Hồ Chí Minh']:
            with self.subTest(text=text):
                results=await self.resolver.search(text)
                self.assertEqual([x.place_id for x in results],['seed:buu-dien'])

    async def test_wrong_city_and_alternatives_are_not_silently_dropped(self):
        for text in ['Bưu điện trung tâm Hà Nội',
                     'không đến bưu điện trung tâm',
                     'bưu điện trung tâm hoặc chợ Bến Thành']:
            self.assertEqual(await self.resolver.search(text),[])

    async def test_vehicle_connector_is_not_part_of_destination(self):
        flow=VoiceBookingFlow(ScriptedUnderstanding(),self.resolver,Repository())
        sid=flow.start().session_id
        await flow.handle_text(sid,'Từ chợ Bến Thành đến bưu điện trung tâm bằng xe bảy chỗ')
        self.assertEqual(flow.session(sid).destination.raw,'bưu điện trung tâm')

    async def test_unknown_seed_gives_catalog_guidance_not_google_prompt(self):
        flow=VoiceBookingFlow(ScriptedUnderstanding(),self.resolver,Repository())
        sid=flow.start().session_id
        await flow.handle_text(sid,'Từ chợ Bến Thành đến địa điểm không có trong seed, xe bảy chỗ')
        reply=await flow.handle_text(sid,'đúng')
        self.assertEqual(flow.session(sid).waiting_for,'destination')
        self.assertIn('danh mục',reply.text)
        self.assertNotIn('quận hoặc thành phố',reply.text)

    async def test_shared_alias_returns_candidates_for_user_selection(self):
        self.assertEqual(len(await self.resolver.search('Vincom')), 2)

    async def test_seeded_booking_clarifies_and_persists_selected_seed(self):
        repo = Repository()
        flow = VoiceBookingFlow(ScriptedUnderstanding(), self.resolver, repo)
        sid = flow.start().session_id
        await flow.handle_text(sid, 'Từ Vincom đến chợ Bến Thành, xe bảy chỗ')
        await flow.handle_text(sid, 'chọn số hai')
        await flow.handle_text(sid, 'đúng rồi')
        reply = await flow.handle_text(sid, 'đồng ý')
        self.assertEqual(len(repo.calls), 1)
        self.assertEqual(reply.booking.trip.pickup.source, 'seed')
        self.assertIn('Thảo Điền', reply.booking.trip.pickup.label)

    async def test_sqlite_roundtrip_keeps_seed_source_and_null_coordinates(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = SqliteBookingRepository(Path(folder)/'requests.db')
            flow = VoiceBookingFlow(ScriptedUnderstanding(), self.resolver, repo)
            sid = flow.start().session_id
            for text in ['Từ chợ Bến Thành đến bưu điện trung tâm, xe bốn chỗ', 'đúng', 'đúng', 'đồng ý']:
                reply = await flow.handle_text(sid, text)
            stored = repo.get(reply.booking.id)
            self.assertEqual(stored.trip.destination.source, 'seed')
            self.assertIsNone(stored.trip.destination.latitude)

    async def test_polite_confirmation_keeps_locations_until_booking(self):
        repo=Repository()
        flow=VoiceBookingFlow(ScriptedUnderstanding(),self.resolver,repo)
        sid=flow.start().session_id
        await flow.handle_text(sid,'Từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ')
        reply=await flow.handle_text(sid,'Dạ, đúng rồi ạ')
        self.assertEqual(flow.session(sid).pickup.raw,'chợ Bến Thành')
        self.assertEqual(flow.session(sid).waiting_for,'destination')
        reply=await flow.handle_text(sid,'Vâng, chính xác ạ')
        self.assertEqual(reply.phase,'confirm')
        self.assertEqual(repo.calls,[])
        reply=await flow.handle_text(sid,'Dạ tôi đồng ý nhé')
        self.assertEqual(reply.phase,'done')
        self.assertEqual(len(repo.calls),1)

    async def test_negative_address_answer_asks_correction_not_cancel(self):
        repo=Repository()
        flow=VoiceBookingFlow(ScriptedUnderstanding(),self.resolver,repo)
        sid=flow.start().session_id
        await flow.handle_text(sid,'Từ chợ Bến Thành đến bưu điện trung tâm, xe bốn chỗ')
        reply=await flow.handle_text(sid,'Không')
        self.assertEqual(reply.phase,'collect')
        self.assertEqual(flow.session(sid).destination.raw,'bưu điện trung tâm')
        self.assertEqual(flow.session(sid).vehicle_seats,4)
        self.assertEqual(repo.calls,[])
        await flow.handle_text(sid,'Đón ở nhà thờ Đức Bà')
        await flow.handle_text(sid,'Đúng')
        reply=await flow.handle_text(sid,'Đúng')
        self.assertEqual(reply.phase,'confirm')

    async def test_bare_seat_answer_uses_current_question(self):
        flow=VoiceBookingFlow(ScriptedUnderstanding(),self.resolver,Repository())
        sid=flow.start().session_id
        await flow.handle_text(sid,'Từ chợ Bến Thành đến bưu điện trung tâm')
        reply=await flow.handle_text(sid,'Bảy')
        self.assertEqual(flow.session(sid).vehicle_seats,7)
        self.assertEqual(reply.phase,'resolve')

    async def test_qualified_agreement_does_not_create_booking(self):
        repo=Repository()
        flow=VoiceBookingFlow(ScriptedUnderstanding(),self.resolver,repo)
        sid=flow.start().session_id
        for text in ['Từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ','Đúng','Đúng']:
            reply=await flow.handle_text(sid,text)
        self.assertEqual(reply.phase,'confirm')
        reply=await flow.handle_text(sid,'Dạ đồng ý nhưng chưa đặt nhé')
        self.assertEqual(reply.phase,'confirm')
        self.assertEqual(repo.calls,[])

    async def test_short_polite_acknowledgement_does_not_replace_address(self):
        for answer in ['Vâng ạ','Dạ ạ','Ừ ạ']:
            with self.subTest(answer=answer):
                repo=Repository()
                flow=VoiceBookingFlow(ScriptedUnderstanding(),self.resolver,repo)
                sid=flow.start().session_id
                await flow.handle_text(sid,'Từ chợ Bến Thành đến bưu điện trung tâm, xe bảy chỗ')
                await flow.handle_text(sid,answer)
                self.assertEqual(flow.session(sid).pickup.raw,'chợ Bến Thành')
                self.assertEqual(flow.session(sid).waiting_for,'destination')
                self.assertEqual(repo.calls,[])
