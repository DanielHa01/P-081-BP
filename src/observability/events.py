"""Bounded queues and same-inode rollover for the Agent's dedicated files."""

import json
import os
import time
from pathlib import Path
from queue import Empty, Full, Queue
from threading import Event, Lock, Thread


class Spool:
    def __init__(self, directory: Path, *, channel='operational', max_bytes=75 * 1024 * 1024, max_pending=256,
                 max_record_bytes=4096, ensure_ascii=True, create=False, retention_seconds=None):
        self.path = directory / f'{channel}.jsonl'
        self.max_bytes = max_bytes
        self.max_record_bytes = max_record_bytes
        self.ensure_ascii = ensure_ascii
        self.create = create
        self.retention_seconds = retention_seconds if create else None
        self._expires_at = self._initial_expiry()
        if create:
            # Owner-only; the QA semantic channel creates its own file instead of relying on a precreated one.
            fd = os.open(self.path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0), 0o600)
            os.close(fd)
            try:
                os.chmod(self.path, 0o600)       # also tightens a file that already existed (POSIX; best effort)
            except OSError:
                pass
        self.records: Queue[bytes] = Queue(maxsize=max_pending)
        self.closing = Event()
        self._lock = Lock()
        self._dropped = 0
        self._closed = False
        self._pending = 0              # enqueued and not yet written or dropped
        self._stream = None            # semantic channel: one append handle kept open and written in batches
        self._size = 0
        self._rotated_bytes = 0
        self.worker = Thread(target=self._drain, name='gsm-observability-spool', daemon=True)
        self.worker.start()

    def _initial_expiry(self):
        if self.retention_seconds is None:
            return None
        first_time = time.time()
        try:
            fd = os.open(self.path, os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0))
            with os.fdopen(fd, 'rb') as stream:
                first_line = stream.readline(self.max_record_bytes)
            first_time = min(first_time, json.loads(first_line)['time_ms'] / 1000)
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            first_time -= self.retention_seconds       # clear unidentifiable semantic data
        return first_time + self.retention_seconds

    def _expire(self):
        if self._expires_at is None or time.time() < self._expires_at:
            return
        try:
            self._close_stream()
            fd = os.open(self.path, os.O_WRONLY | getattr(os, 'O_NOFOLLOW', 0))
            with os.fdopen(fd, 'wb') as stream:
                size = os.fstat(stream.fileno()).st_size
                os.ftruncate(stream.fileno(), 0)
            self._size = 0
            with self._lock:
                self._rotated_bytes += size
        except OSError:
            self._drop()
            self._expires_at = time.time() + min(self.retention_seconds, 60)
        else:
            self._expires_at = time.time() + self.retention_seconds

    def write(self, record: dict) -> None:
        try:
            data = (json.dumps(record, separators=(',', ':'), allow_nan=False, ensure_ascii=self.ensure_ascii)
                    + '\n').encode()
        except (TypeError, ValueError):
            self._drop()
            return
        if len(data) > min(self.max_record_bytes, self.max_bytes) or self.closing.is_set():
            self._drop()
            return
        self._enqueue(data)

    def _enqueue(self, item) -> bool:
        with self._lock:                        # check, count and put are one step relative to close()
            if self._closed:
                self._dropped += 1
                return False
            try:
                self.records.put_nowait(item)           # non-blocking, so holding the lock is safe
            except Full:
                self._dropped += 1
                return False
            self._pending += 1
            return True

    def write_deferred(self, record: dict) -> bool:
        """Queue a record the caller will not mutate; JSON encoding happens on the writer thread."""
        if self.closing.is_set():
            self._drop()
            return False
        return self._enqueue(record)

    def _drop(self):
        with self._lock:
            self._dropped += 1

    @property
    def dropped(self):
        with self._lock:
            return self._dropped

    def stats(self):
        with self._lock:
            return {'dropped': self._dropped, 'rotated_bytes': self._rotated_bytes,
                    'queue_depth': self.records.qsize()}

    def _drain(self) -> None:
        while not self.closing.is_set() or not self.records.empty():
            self._expire()
            try:
                batch = [self.records.get(timeout=.1)]
            except Empty:
                continue
            if self.create:                     # the QA channel writes in batches through one open handle
                while len(batch) < 64:
                    try:
                        batch.append(self.records.get_nowait())
                    except Empty:
                        break
            try:
                encoded = [data for data in map(self._encode, batch) if data is not None]
                if self.create:
                    self._append_batch(encoded)
                else:
                    for data in encoded:
                        self._append_once(data)
            finally:
                with self._lock:
                    self._pending -= len(batch)
        self._close_stream()

    def flush(self, timeout: float = 5.0) -> bool:
        """Wait until every queued record has been written (or dropped). For tests and tooling, not the hot path."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                if self._pending == 0:
                    return True
            time.sleep(.005)
        return False

    def _encode(self, data):
        if isinstance(data, bytes):
            return data
        try:
            data = (json.dumps(data, separators=(',', ':'), allow_nan=False, ensure_ascii=self.ensure_ascii)
                    + '\n').encode()
        except (TypeError, ValueError):
            self._drop()
            return None
        if len(data) > min(self.max_record_bytes, self.max_bytes):
            self._drop()
            return None
        return data

    def _append_once(self, data: bytes) -> None:
        try:
            flags = os.O_WRONLY | os.O_APPEND | getattr(os, 'O_NOFOLLOW', 0)
            fd = os.open(self.path, flags | os.O_CREAT, 0o600) if self.create else os.open(self.path, flags)
            with os.fdopen(fd, 'ab') as stream:
                size = os.fstat(stream.fileno()).st_size
                if size + len(data) > self.max_bytes:
                    os.ftruncate(stream.fileno(), 0)
                    with self._lock:
                        self._rotated_bytes += size
                stream.write(data)
        except OSError:
            self._drop()

    def _append_batch(self, items: list) -> None:
        if not items:
            return
        try:
            if self._stream is None:
                flags = os.O_WRONLY | os.O_APPEND | os.O_CREAT | getattr(os, 'O_NOFOLLOW', 0)
                self._stream = os.fdopen(os.open(self.path, flags, 0o600), 'ab')
                self._size = os.fstat(self._stream.fileno()).st_size
            chunk, held = [], 0
            for item in items:                                   # never write past the file cap, whatever the batch size
                if self._size + held + len(item) > self.max_bytes:
                    if chunk:
                        self._stream.write(b''.join(chunk))
                        self._size += held
                        chunk, held = [], 0
                    self._stream.flush()                         # buffered bytes must land before the file is emptied
                    os.ftruncate(self._stream.fileno(), 0)       # same-inode rollover, as before
                    with self._lock:
                        self._rotated_bytes += self._size
                    self._size = 0
                chunk.append(item)
                held += len(item)
            if chunk:
                self._stream.write(b''.join(chunk))
                self._size += held
            self._stream.flush()
        except OSError:
            for _ in items:
                self._drop()
            self._close_stream()                                  # reopen on the next batch

    def _close_stream(self) -> None:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.close()
            except OSError:
                pass

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self.closing.set()
        # Only the writer drains and closes the stream, including when storage is slow.
        self.worker.join(timeout=5)
