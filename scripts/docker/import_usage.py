"""Import native usage into an empty Docker ledger without resetting accumulated caps."""

import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from src.services.voice_booking.support import ledger_lock

LEDGERS = ("voice-booking/google-usage.jsonl", "nlu-trial-usage.jsonl", "deepseek-nlu-usage.jsonl")


def import_usage(staging: Path, destination: Path) -> None:
    for name in LEDGERS:
        source = staging / name
        if not source.is_file() or not source.stat().st_size:
            continue
        target = destination / name
        history = source.read_bytes()
        target.parent.mkdir(parents=True, exist_ok=True)
        with ledger_lock(target):
            current = target.read_bytes() if target.exists() else b""
            if current.startswith(history):
                continue
            if not history.startswith(current):
                raise ValueError("Native and Docker usage ledgers differ; reconcile privately before starting, never reset caps.")
            stream = NamedTemporaryFile(dir=target.parent, delete=False)
            temporary = Path(stream.name)
            try:
                with stream:
                    stream.write(history)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    import_usage(Path("/usage"), Path("/app/data"))
    print("Usage history preserved; no ledger contents displayed.")
