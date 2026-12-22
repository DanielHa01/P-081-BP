"""HTTP thật localhost; provider doubles và SQLite tạm, không API ngoài."""
import http.client
import json
import sys
import tempfile
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from booking_fixtures import ScriptedUnderstanding
from test_basic_dialogue import Resolver
from test_basic_voice_pipeline import Stt, Tts
from test_stt_contract import audio

from src.services.voice_booking.flow import VoiceBookingFlow
from src.services.voice_booking.runtime import BookingController
from src.services.voice_booking.tools import SqliteBookingRepository

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import voice_booking_demo as demo  # noqa: E402


class HttpTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.state = demo.DemoState()
        flow = VoiceBookingFlow(ScriptedUnderstanding(), Resolver(), SqliteBookingRepository(Path(self.temp.name)/'requests.db'))
        self.state.booking = BookingController(flow, Stt(), Tts())
        self.server = demo.ThreadingHTTPServer(('127.0.0.1', 0), demo.DemoHandler)
        self.server.state = self.state
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.state.close()
        self.temp.cleanup()

    def request(self, path, body, token=True):
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['X-Demo-Token'] = self.state.token
        conn.request('POST', path, body if isinstance(body, bytes) else json.dumps(body), headers)
        reply = conn.getresponse()
        status, payload, mime = reply.status, reply.read(), reply.getheader('Content-Type')
        conn.close()
        return status, payload, mime

    def test_text_booking_and_separate_audio(self):
        _, data, _ = self.request('/api/booking/start', {})
        sid = json.loads(data)['session_id']
        for utterance in ['Từ ga A đến hồ B, xe bảy chỗ', 'Đúng', 'Đúng', 'Đồng ý']:
            code, data, _ = self.request('/api/booking/text', dict(session_id=sid, text=utterance))
            self.assertEqual(code, 200)
        result = json.loads(data)
        self.assertEqual(result['booking']['status'], 'RECEIVED')
        code, data, mime = self.request('/api/booking/tts', dict(session_id=sid, reply_id=result['reply_id']))
        self.assertEqual((code, mime), (200, 'audio/wav'))
        self.assertTrue(data.startswith(b'RIFF'))

    def test_microphone_upload_uses_current_session(self):
        _, data, _ = self.request('/api/booking/start', {})
        sid = json.loads(data)['session_id']
        code, data, _ = self.request('/api/booking/audio?session_id='+sid, audio().wav)
        self.assertEqual(code, 200)
        self.assertEqual(json.loads(data)['stt']['provider'], 'alternative-double')

    def test_disabled_mode_and_token_are_preserved(self):
        self.assertEqual(self.request('/api/booking/start', b'', token=False)[0], 403)
        self.state.booking = None
        self.assertEqual(self.request('/api/booking/start', {})[0], 404)

    def test_retired_poc_routes_and_modes_are_unavailable(self):
        config = self.state.config()
        self.assertEqual(config['default_engine'], 'google')
        self.assertEqual(config['default_nlu_mode'], 'llm')
        self.assertNotIn('samples', config)
        self.assertNotIn('nlu_modes', config)
        for path in ('/api/text', '/api/transcribe'):
            self.assertEqual(self.request(path, dict(text='test'))[0], 404)
        conn = http.client.HTTPConnection('127.0.0.1', self.server.server_port, timeout=10)
        for path in ('/api/job', '/api/sample-audio'):
            conn.request('GET', path)
            response = conn.getresponse()
            self.assertEqual(response.status, 404)
            response.read()
        conn.close()

    def test_tts_failure_returns_error_without_erasing_record(self):
        _, data, _ = self.request('/api/booking/start', {})
        result = json.loads(data)
        self.state.booking.tts.fail = True
        code, data, _ = self.request('/api/booking/tts', result)
        self.assertEqual(code, 502)
        self.assertIn('TTS', json.loads(data)['error'])


if __name__ == '__main__':
    if '--serve' in sys.argv:
        # Fixture rõ ràng offline, record tạm; chỉ dùng cho booking_ui_check.js.
        with tempfile.TemporaryDirectory() as folder:
            state = demo.DemoState()
            state.booking = BookingController(
                VoiceBookingFlow(ScriptedUnderstanding(), Resolver(), SqliteBookingRepository(Path(folder)/'requests.db')),
                Stt(), Tts())
            server = demo.ThreadingHTTPServer(('127.0.0.1', 8769), demo.DemoHandler)
            server.state = state
            print('OFFLINE FIXTURE ONLY http://127.0.0.1:8769', flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
            finally:
                server.server_close()
                state.close()
    else:
        unittest.main()
