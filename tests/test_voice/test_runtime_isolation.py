import runpy
import unittest
from pathlib import Path
from unittest.mock import patch


class IsolationTests(unittest.TestCase):
    def test_booking_entrypoint_loads_without_legacy_runtime(self):
        blocked = {name:None for name in ('voice_poc','deepgram_stt','voice_understanding','llm_understanding',
                                          'eval.voice.deepgram_stt','eval.voice.voice_understanding','eval.voice.llm_understanding')}
        entry = Path(__file__).resolve().parents[2]/'scripts/voice_booking_demo.py'
        with patch.dict('sys.modules', blocked):
            module = runpy.run_path(str(entry))
            self.assertEqual(module['DemoState']().config()['default_nlu_mode'], 'llm')
