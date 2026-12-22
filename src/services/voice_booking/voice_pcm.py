"""PCM framing shared by the loopback demo and the backend voice host."""
from __future__ import annotations

import io
import wave

import numpy as np

from src.services.voice_booking.contracts import AudioInput

FRAME_BYTES = 640
RATE = 16000
MAX_TTS_SECONDS = 60


def pcm_to_wav(pcm):
    buffer = io.BytesIO()
    with wave.open(buffer, 'wb') as out:
        out.setparams((1, 2, RATE, 0, 'NONE', 'not compressed'))
        out.writeframes(pcm)
    return AudioInput(buffer.getvalue())


def wav_to_pcm(data):
    with wave.open(io.BytesIO(data)) as wav:
        rate, channels, width, frames = wav.getframerate(), wav.getnchannels(), wav.getsampwidth(), wav.getnframes()
        if not (width == 2 and channels in (1, 2) and 8000 <= rate <= 48000 and 0 < frames <= rate * MAX_TTS_SECONDS):
            raise ValueError('Unsupported PCM WAV')
        raw = wav.readframes(frames)
    if len(raw) != frames * channels * width:
        raise ValueError('Incomplete PCM WAV')
    if rate == RATE and channels == 1:
        return raw
    # PyAV applies a band-limited resampler when converting the provider rate.
    import av

    try:
        samples = np.frombuffer(raw, dtype='<i2').reshape(1, -1)
        frame = av.AudioFrame.from_ndarray(samples, format='s16', layout='mono' if channels == 1 else 'stereo')
        frame.sample_rate = rate
        convert = av.AudioResampler(format='s16', layout='mono', rate=RATE)
        return b''.join(part.to_ndarray().astype('<i2', copy=False).tobytes()
                        for part in convert.resample(frame) + convert.resample(None))
    except av.FFmpegError:
        raise ValueError('PCM conversion failed') from None
