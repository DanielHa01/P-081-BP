"""Isolate short RTC ownership reads from application worker threads."""

import asyncio
import logging
import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import local

from psycopg import Error
from psycopg.errors import QueryCanceled

from src.gsm.db import connect

LOG = logging.getLogger(__name__)


class AuthorityReader:
    """Reuse a connection per worker thread, never an authority snapshot."""

    def __init__(self, read_snapshot):
        self._read_snapshot = read_snapshot
        self._threads = ThreadPoolExecutor(max_workers=2, thread_name_prefix="rtc-authority")
        self._local = local()
        self._connections = {}
        self._trace = os.getenv('GSM_LIVEKIT_AUTHORITY_TRACE') == '1'

    def _connection(self):
        db = getattr(self._local, "db", None)
        if db is None or db.closed:
            db = connect()
            try:
                db.commit()
                db.autocommit = True
                db.execute("SET statement_timeout = 150")
            except Error:
                db.close()
                raise
            self._local.db = db
            self._connections[id(db)] = db
        return db

    def _read(self, queued, call_id, scope, options):
        started = time.perf_counter()
        if started - queued >= .125:
            if self._trace:
                LOG.warning('RTC authority queue expired queue_ms=%.1f', (started - queued) * 1000)
            raise TimeoutError("RTC authority read waited too long")
        previous = getattr(self._local, 'db', None)
        db = self._connection()
        connected = time.perf_counter()
        try:
            return self._read_snapshot(db, call_id, scope, **options)
        except QueryCanceled:
            raise
        except Error:
            db.close()
            self._connections.pop(id(db), None)
            raise
        finally:
            ended = time.perf_counter()
            if self._trace or ended - queued >= .08:
                LOG.warning('RTC authority snapshot queue_ms=%.1f acquire_ms=%.1f reused=%s sql_client_ms=%.1f',
                            (started - queued) * 1000, (connected - started) * 1000,
                            db is previous, (ended - connected) * 1000)

    async def read(self, call_id, scope, **options):
        return await asyncio.get_running_loop().run_in_executor(
            self._threads, self._read, time.perf_counter(), call_id, scope, options,
        )

    async def prepare(self):
        await asyncio.get_running_loop().run_in_executor(self._threads, self._connection)

    async def close(self):
        await asyncio.to_thread(self._threads.shutdown, cancel_futures=True)
        for db in self._connections.values():
            db.close()
