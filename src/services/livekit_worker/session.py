"""Fail-closed session supervisor. Ports never expose graph or business writes."""

import asyncio
import contextlib
import logging
import os

from src.observability import worker as telemetry

from .authority import Authority

LOG = logging.getLogger(__name__)


class PendingDispatchError(Exception):
    """Only retryable response, and only before the first authority grant."""


class AuthorityExpiredError(RuntimeError):
    """No fresh authority grant reached the worker before the existing deadline."""


class Session:
    """Own all session tasks and close input/output before SDK disconnection."""

    def __init__(self, scope, media, heartbeat):
        self.scope = scope
        self.media = media
        self.heartbeat = heartbeat
        self.authority = Authority(scope)
        self.applied = False
        self.stopped = asyncio.Event()
        self.finished = asyncio.Event()
        self.output_task = None
        self.reason = "closed"
        self.cleanup_failed = False
        self._trace = os.getenv('GSM_LIVEKIT_AUTHORITY_TRACE') == '1'
        self._max_watchdog_lag_ms = 0.0

    def stop(self):
        self.authority.close()
        self.stopped.set()

    async def cancel_output(self):
        if self.output_task:
            self.output_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await self.output_task
            self.output_task = None
        await self.media.stop_output()

    async def _heartbeats(self, identity):
        loop = asyncio.get_running_loop()
        startup_deadline = loop.time() + 10
        started_media = False
        scheduled = loop.time()
        while not self.stopped.is_set():
            started = loop.time()
            try:
                body = self.scope.heartbeat_body(applied=self.applied)
                try:
                    data = await asyncio.wait_for(self.heartbeat(body), .2)
                except TimeoutError:
                    # A slow read may be retried only while the previous grant still holds.
                    # A timeout never extends authority or reopens an expired session.
                    retry_started = loop.time()
                    remaining = self.authority.deadline - retry_started
                    LOG.warning("RTC heartbeat timeout rtt_ms=%.1f schedule_lag_ms=%.1f",
                                (retry_started - started) * 1000, (started - scheduled) * 1000)
                    if not self.authority.allowed(retry_started):
                        raise
                    try:
                        data = await asyncio.wait_for(self.heartbeat(body), min(.2, remaining))
                    except TimeoutError:
                        if not self.authority.allowed(loop.time()):
                            raise
                        await asyncio.sleep(.015)
                        continue
                    started = retry_started
            except PendingDispatchError:
                if self.authority.fences is not None or loop.time() >= startup_deadline:
                    raise RuntimeError("dispatch not ready") from None
            else:
                if self.stopped.is_set():
                    return
                received = loop.time()
                if self._trace or received - started >= .08:
                    LOG.warning('RTC heartbeat grant rtt_ms=%.1f schedule_lag_ms=%.1f watchdog_lag_ms=%.1f',
                                (received - started) * 1000, max(0, started - scheduled) * 1000,
                                self._max_watchdog_lag_ms)
                    self._max_watchdog_lag_ms = 0.0
                self.authority.observe(data, identity, started, received)
                if self.authority.interrupted and not self.applied:
                    await self.cancel_output()
                    self.applied = True
                if not started_media:
                    self.output_task = asyncio.create_task(self.media.start(self.authority))
                    started_media = True
            scheduled = started + .10
            await asyncio.sleep(max(0, scheduled - loop.time()))

    async def _watchdog(self):
        loop = asyncio.get_running_loop()
        while not self.stopped.is_set():
            if self.authority.fences is not None and not self.authority.allowed(loop.time()):
                raise AuthorityExpiredError
            if self.output_task and self.output_task.done():
                self.output_task.result()
                raise RuntimeError("media stopped")
            expected = loop.time() + .01
            await asyncio.sleep(.01)
            if self._trace:
                self._max_watchdog_lag_ms = max(self._max_watchdog_lag_ms, (loop.time() - expected) * 1000)

    async def run(self):
        tasks = []
        started = asyncio.get_running_loop().time()
        try:
            identity = await asyncio.wait_for(self.media.connect(), 15)
            telemetry.observe(self.scope, 'room_connected',
                              {'elapsed_ms': (asyncio.get_running_loop().time() - started) * 1000})
            tasks = [asyncio.create_task(self._heartbeats(identity)), asyncio.create_task(self._watchdog()),
                     asyncio.create_task(self.stopped.wait())]
            done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for task in done:
                task.result()
        except asyncio.CancelledError:
            self.reason = "shutdown"
            raise
        except Exception as error:
            # Never log exception bodies: HTTP responses/job material may contain credentials.
            self.reason = "authority_or_media_lost_" + type(error).__name__
            telemetry.observe(self.scope, 'authority_lost' if isinstance(error, AuthorityExpiredError)
                              else 'session_failed', {})
        finally:
            self.stop()
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            try:
                await asyncio.wait_for(self.cancel_output(), 1)
            except Exception:
                self.cleanup_failed = True
            finally:
                try:
                    await asyncio.wait_for(self.media.close(), 2)
                except Exception:
                    self.cleanup_failed = True
                finally:
                    telemetry.observe(self.scope, 'job_closed', {'cleanup_failed': self.cleanup_failed})
                    self.finished.set()
