"""Staging-only streaming VieNeu Nano over the existing LiveKit PCM adapter."""

import asyncio
from contextvars import ContextVar

import numpy as np

from src.services.voice_booking.contracts import AudioReply, ServiceError
from src.services.voice_booking.gsm_turns import ROUTE_OPENINGS
from src.services.voice_booking.voice_pcm import MAX_TTS_SECONDS, RATE, pcm_to_wav

from .aoede_tts import AoedeTTS

_run_options = ContextVar("vieneu_run_options", default=None)


def _shorten_greeting_pause(samples, sample_rate):
    """Keep a natural pause between the two opening sentences without trimming speech."""
    step = sample_rate // 100
    count = samples.size // step
    frames = samples[0, :count * step].reshape(count, step)
    quiet = (np.max(np.abs(frames), axis=1) < .01) & (np.mean(frames ** 2, axis=1) < .004 ** 2)
    boundaries = np.flatnonzero(np.diff(np.r_[False, quiet, False]))
    for start, end in zip(boundaries[::2], boundaries[1::2], strict=True):
        if start == 0 or end == count or end - start < 30:
            continue
        # Retain 90 ms on each side. Fade the two join edges within the quiet span.
        left, right = (start + 9) * step, (end - 9) * step
        head, tail = samples[:, :left].copy(), samples[:, right:].copy()
        fade = np.linspace(1, 0, step // 2, dtype=np.float32)
        head[:, -fade.size:] *= fade
        tail[:, :fade.size] *= fade[::-1]
        return np.concatenate((head, tail), axis=1)
    return samples


class _InterruptibleSession:
    def __init__(self, session):
        self.session = session

    def run(self, outputs, inputs):
        return self.session.run(outputs, inputs, run_options=_run_options.get())


def load_and_warm(model_dir, voice_name):
    """Load the pinned preset and exercise the decoder before marking the worker ready."""
    from vieneu import Vieneu

    sdk = Vieneu(mode="v3nano", onnx_dir=model_dir, threads=4, steps=8)
    voice = sdk.get_preset_voice(voice_name or None)
    for name in ("s_text", "s_dur", "s_ve", "s_dec"):
        setattr(sdk.engine, name, _InterruptibleSession(getattr(sdk.engine, name)))
    with_pcm = VieNeuVoice(sdk, voice)
    audio = next(with_pcm._infer("Xin chào bác."))
    if not audio.size:
        raise ValueError("VieNeu warmup produced no audio")
    return with_pcm


class VieNeuVoice:
    streaming_enabled = True

    def __init__(self, sdk, voice):
        self.sdk = sdk
        self.voice = voice

    def _infer(self, text):
        return self.sdk.infer_stream(text, voice=self.voice, sway=-1, max_chars=90, apply_watermark=False)

    async def stream_pcm(self, text):
        import av
        from onnxruntime import RunOptions

        options = RunOptions()
        token = _run_options.set(options)
        try:
            stream = self._infer(text)
            resampler = av.AudioResampler(format="s16", layout="mono", rate=RATE)
            total = 0
            while (waveform := await asyncio.to_thread(next, stream, None)) is not None:
                samples = np.ascontiguousarray(waveform, dtype=np.float32).reshape(1, -1)
                total += samples.size
                if total > self.sdk.sample_rate * MAX_TTS_SECONDS or not np.isfinite(samples).all():
                    raise ValueError("Invalid VieNeu output")
                if text in ROUTE_OPENINGS.values():
                    samples = _shorten_greeting_pause(samples, self.sdk.sample_rate)
                frame = av.AudioFrame.from_ndarray(samples, format="flt", layout="mono")
                frame.sample_rate = self.sdk.sample_rate
                for pcm in resampler.resample(frame):
                    yield pcm.to_ndarray().astype("<i2", copy=False).tobytes()
            if not total:
                raise ValueError("VieNeu produced no audio")
            for pcm in resampler.resample(None):
                yield pcm.to_ndarray().astype("<i2", copy=False).tobytes()
        except Exception:
            raise ServiceError("TTS", "vieneu_inference_failed") from None
        finally:
            options.terminate = True
            _run_options.reset(token)

    async def synthesize(self, text):
        pcm = b"".join([chunk async for chunk in self.stream_pcm(text)])
        return AudioReply(pcm_to_wav(pcm).wav)


class VieNeuTTS(AoedeTTS):
    @property
    def model(self):
        return "VieNeu-TTS-v3-Nano"

    @property
    def provider(self):
        return "vieneu"

    async def prepare(self):
        pass  # The worker prewarms and owns the shared provider.

    async def aclose(self):
        pass
