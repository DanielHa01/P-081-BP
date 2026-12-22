"""Shared PCM fixture validation for the local RTC comparison."""

import wave

RATE = 16000
FRAME_BYTES = 640


def baseline_pcm(path: str, *, barge=False) -> bytes:
    """Read a bounded mono 16 kHz PCM16 QA fixture."""
    minimum, maximum = (5, 12) if barge else (30, 60)
    with wave.open(path, 'rb') as wav:
        frames = wav.getnframes()
        if ((wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) != (RATE, 1, 2)
                or not minimum * RATE <= frames <= maximum * RATE):
            raise ValueError(f'Baseline requires {minimum}–{maximum} seconds of mono 16 kHz PCM16')
        pcm = wav.readframes(frames)
    if len(pcm) != 2 * frames:
        raise ValueError('Truncated baseline WAV')
    return pcm.ljust(((len(pcm) + FRAME_BYTES - 1) // FRAME_BYTES) * FRAME_BYTES, b'\0')
