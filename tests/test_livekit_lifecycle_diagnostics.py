import asyncio
import logging
import sys
from types import SimpleNamespace

import pytest

from src.services.livekit_worker.worker import worker_options


def test_vietnote_configures_one_native_idle_process(monkeypatch):
    sdk = SimpleNamespace(WorkerOptions=SimpleNamespace, WorkerPermissions=SimpleNamespace)
    rtc = SimpleNamespace(TrackSource=SimpleNamespace(SOURCE_MICROPHONE=1))
    monkeypatch.setitem(sys.modules, "livekit", SimpleNamespace(agents=sdk, rtc=rtc))
    config = SimpleNamespace(agent_name="voice", server_url="ws://localhost", api_key="key",
                             api_secret="secret", vietnote=True, consent=True)
    options = worker_options(config, None, None)
    assert options.num_idle_processes == 1
    assert options.prewarm_fnc.__name__ == "prewarm"


def test_lifecycle_diagnostics_identify_timeout_without_logging_payload(monkeypatch, caplog):
    from src.services.livekit_worker.lifecycle import stage

    monkeypatch.setenv("GSM_LIVEKIT_LIFECYCLE_DIAGNOSTICS", "1")

    async def pending_participant():
        with stage("wait_for_participant"):
            await asyncio.sleep(30)

    with pytest.raises(TimeoutError), caplog.at_level(logging.WARNING):
        asyncio.run(asyncio.wait_for(pending_participant(), .01))
    assert "stage=wait_for_participant outcome=cancelled" in caplog.text

    with pytest.raises(ValueError), caplog.at_level(logging.WARNING):
        with stage("room_connect"):
            raise ValueError("private room or token")
    assert "stage=room_connect outcome=error" in caplog.text
    assert "private room or token" not in caplog.text

    monkeypatch.delenv("GSM_LIVEKIT_LIFECYCLE_DIAGNOSTICS")
    caplog.clear()
    with stage("room_connect"):
        pass
    assert not caplog.records
