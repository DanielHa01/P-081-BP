import io
import unittest
import wave
from unittest.mock import Mock, patch

from src.services.voice_booking.contracts import AudioInput
from src.services.voice_booking.stt import normalize_audio


def audio():
    stream = io.BytesIO()
    with wave.open(stream, 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        out.writeframes(b'\x00\x00'*16000)
    return AudioInput(stream.getvalue())


class SttTests(unittest.IsolatedAsyncioTestCase):
    def test_normalization_vad_keeps_sample_ranges(self):
        from src.services.voice_booking import audio as voice_audio
        detector = Mock(compute_ms=2)
        detector.flush.return_value = [dict(start=100, end=1000), dict(start=900, end=2000)]
        with patch.object(voice_audio, 'SileroStream', return_value=detector):
            value, diagnostic = normalize_audio(audio().wav, use_vad=True)
        with wave.open(io.BytesIO(value.wav), 'rb') as sound:
            self.assertEqual(sound.getnframes(), 1900)
        self.assertEqual(diagnostic['vad_compute_ms'], 2)
