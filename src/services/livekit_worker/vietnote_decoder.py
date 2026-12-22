"""FP32 recognizer and padded decoder ported from the WS1 VietNote benchmark."""

import hashlib
from pathlib import Path

import numpy as np

from .lifecycle import stage

RATE = 16000
PAD_SAMPLES = 10240
MODEL_SHA256 = {
    "decoder.onnx": "87bd71bc46a58cc9770271b1b85821410a19a95a10d6f48dae68b8d73e9175d9",
    "encoder.onnx": "7060b12ba781e34d4a8a6b9e46d7d8b77b43bad8bde8897d7eda0b8290223cea",
    "joiner.onnx": "d919ebf78fbb9dc333dd409e815d1ee56eedb5df5f86d4130967e53271dfa294",
    "tokens.txt": "ddcb57e85bea2adaf7ffddaf3398ac3046eff16a44ca5b5f3d291f1558638e80",
}


def load_and_warm(model_dir):
    """Load only the benchmark's pinned FP32 transducer, then run a throwaway decode."""
    root = Path(model_dir)
    with stage("vietnote_verify", memory=True):
        for name, expected in MODEL_SHA256.items():
            with (root / name).open("rb") as artifact:
                if hashlib.file_digest(artifact, "sha256").hexdigest() != expected:
                    raise ValueError(f"VietNote FP32 artifact hash mismatch: {name}")

    with stage("vietnote_onnx_load", memory=True):
        from sherpa_onnx import OnlineRecognizer

        recognizer = OnlineRecognizer.from_transducer(
            encoder=str(root / "encoder.onnx"), decoder=str(root / "decoder.onnx"),
            joiner=str(root / "joiner.onnx"), tokens=str(root / "tokens.txt"),
            provider="cpu", num_threads=2, decoding_method="modified_beam_search",
            max_active_paths=4, enable_endpoint_detection=False,
        )
    with stage("vietnote_warm_decode", memory=True):
        stream = recognizer.create_stream()
        stream.accept_waveform(RATE, np.zeros(RATE, np.float32))
        if not recognizer.is_ready(stream):
            raise RuntimeError("VietNote warm-up did not decode")
        while recognizer.is_ready(stream):
            recognizer.decode_stream(stream)
    return recognizer


class PadFinalizeDecoder:
    """Keep one Sherpa stream per utterance, as in WS1's PadFinalizeDecoder."""

    def __init__(self, recognizer):
        self.recognizer = recognizer
        self.stream = recognizer.create_stream()
        self.accepted = 0

    def _decode_ready(self):
        while self.recognizer.is_ready(self.stream):
            self.recognizer.decode_stream(self.stream)
        return self.recognizer.get_result(self.stream).strip()

    def push(self, pcm):
        self.stream.accept_waveform(RATE, pcm)
        self.accepted += len(pcm)
        return self._decode_ready()

    def finish(self, *, speech):
        result = ""
        if speech and self.accepted:
            self.stream.accept_waveform(RATE, np.zeros(PAD_SAMPLES, np.float32))
            self.stream.input_finished()
            result = self._decode_ready()
        self.stream = self.recognizer.create_stream()
        self.accepted = 0
        return result
