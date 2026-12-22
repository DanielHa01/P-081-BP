"""Runtime hiện hành không cần module provider POC cho cấu hình/usage."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.services.voice_booking.google import GoogleVoiceUsage


class SupportTests(unittest.TestCase):
    def test_google_usage_does_not_import_deepgram(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict('sys.modules', {'deepgram_stt': None, 'eval.voice.deepgram_stt': None}):
            usage = GoogleVoiceUsage(Path(folder)/'usage.jsonl')
            ticket = usage.reserve('stt', 1, 'chirp_2')
            self.assertEqual(ticket['service'], 'stt')

    def test_settings_and_uncapped_usage_without_poc(self):
        from src.services.voice_booking.support import record_nlu_request, setting
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root/'.env').write_text('TEST_VOICE_SETTING="fixture value"\n')
            with patch('src.services.voice_booking.support.ROOT', root), patch.dict('os.environ', {}, clear=True):
                self.assertEqual(setting('TEST_VOICE_SETTING'), 'fixture value')
            ledger = root/'usage.jsonl'
            ledger.write_text('{"reserved_requests":1}\n'*100)
            record_nlu_request(ledger)
            self.assertEqual(len(ledger.read_text().splitlines()), 101)
