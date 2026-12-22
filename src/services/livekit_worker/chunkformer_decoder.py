"""CPU turn-final decoding with the pinned Vietnamese ChunkFormer RNNT model."""

import hashlib
import logging
import os
import wave
from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from .vietnote_decoder import RATE

logger = logging.getLogger(__name__)
PREROLL_SAMPLES = RATE // 4  # 250 ms regardless of the inbound frame size.
MODEL_REVISION = "9863592e00d6c02634c4ce2db8a4f3414f1ba7d6"
MODEL_SHA256 = {
    "config.yaml": "b9de6e421a72773ef6e997a54ad0bbd1f0a52695fba8f9233af4c9b985d916f7",
    "global_cmvn": "7b32b1932d04ee0cf4fb3e6fafc8ff259da1b6918b15d540fe0f9d8bc96260e1",
    "pytorch_model.pt": "9f69dd80aad5b5a0c56f6444ac16ff4b721b5f1359ae99a469ec32a6a4c92057",
    "vocab.txt": "2aed87557dc59c7b48b8de3cafac4607a1e29cd4b710aad4bf5c861f3adf9c97",
}


def load_and_warm_chunkformer(model_dir):
    """Verify a local snapshot and warm the same CPU path used for calls."""
    root = Path(model_dir)
    for name, expected in MODEL_SHA256.items():
        with (root / name).open("rb") as artifact:
            if hashlib.file_digest(artifact, "sha256").hexdigest() != expected:
                raise ValueError(f"ChunkFormer artifact hash mismatch: {name}")

    import torch
    from chunkformer import ChunkFormerModel

    torch.set_num_threads(2)
    model = ChunkFormerModel.from_pretrained(str(root)).to("cpu").eval()
    _decode(model, np.zeros(RATE, np.float32))
    return model


def _decode(model, pcm):
    if pcm.size < RATE // 4:
        pcm = np.pad(pcm, (0, RATE // 4 - pcm.size))
    with TemporaryDirectory(prefix="gsm08-chunkformer-") as directory:
        path = str(Path(directory) / "turn.wav")
        with wave.open(path, "wb") as output:
            output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
            output.writeframes((pcm * 32768).clip(-32768, 32767).astype("<i2").tobytes())
        return model.endless_decode(
            path, chunk_size=64, left_context_size=128, right_context_size=128,
            total_batch_duration=180, return_timestamps=False,
        ).strip()


class ChunkFormerTurnDecoder:
    """Buffer one Silero speech segment and decode only at the existing STT flush."""

    def __init__(self, model):
        self.model = model
        seconds = int(os.environ.get("GSM_LIVEKIT_CHUNKFORMER_MAX_TURN_SECONDS", "60"))
        if seconds < 0:
            raise ValueError("ChunkFormer turn limit must be non-negative")
        self._max_turn_samples = seconds * RATE
        self.accepted = 0
        self._preroll = deque()
        self._preroll_samples = 0
        self._frames = []
        self._overflow = False

    def push(self, pcm, *, speech):
        if not speech:
            self._buffer_preroll(pcm)
            return
        if not self._frames:
            self._frames.extend(self._preroll)
            self.accepted = self._preroll_samples
            self._clear_preroll()
        if not self._max_turn_samples or self.accepted + pcm.size <= self._max_turn_samples:
            self._frames.append(pcm)
            self.accepted += pcm.size
        else:
            self._overflow = True

    def _buffer_preroll(self, pcm):
        if not pcm.size:
            return
        self._preroll.append(pcm)
        self._preroll_samples += pcm.size
        while self._preroll_samples > PREROLL_SAMPLES:
            excess = self._preroll_samples - PREROLL_SAMPLES
            oldest = self._preroll.popleft()
            removed = min(excess, oldest.size)
            self._preroll_samples -= removed
            if removed < oldest.size:
                self._preroll.appendleft(oldest[removed:].copy())

    def _clear_preroll(self):
        self._preroll.clear()
        self._preroll_samples = 0

    def finish(self, *, speech):
        frames, self._frames = self._frames, []
        overflow, self._overflow = self._overflow, False
        self.accepted = 0
        self._clear_preroll()
        if overflow:
            logger.warning("ChunkFormer dropped audio exceeding the turn limit")
        if not speech or not frames or overflow:
            return ""
        return _decode(self.model, np.concatenate(frames))
