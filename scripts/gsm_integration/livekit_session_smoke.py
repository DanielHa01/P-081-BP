"""One local backend-to-SFU smoke, adapted from the existing LiveKit worker SDK probe."""

import json
import os
import subprocess
from time import monotonic, sleep
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx
import jwt
from websockets.sync.client import connect as connect_ws

from src.config import get_settings
from src.gsm.db import connect
from src.gsm.livekit_media import LiveKitMedia

# The original probe also publishes audio and waits for the worker. This phase
# reuses its SDK connect/disconnect flow with the API token passed via stdin.
SDK_PROBE = """
import asyncio
import json
import sys
from livekit import rtc

async def main():
    session = json.load(sys.stdin)
    room = rtc.Room()
    try:
        await asyncio.wait_for(room.connect(session["server_url"], session["participant_token"]), 15)
        assert room.isconnected()
        assert room.name == session["room_name"]
        assert room.local_participant.identity == session["participant_identity"]
    finally:
        await asyncio.wait_for(room.disconnect(), 5)
    assert not room.isconnected()

asyncio.run(main())
"""


def main():
    settings = get_settings()
    base_url = os.getenv("GSM_RTC_SMOKE_URL", "http://127.0.0.1:18081")
    if (settings.app_env != "test" or urlsplit(base_url).hostname != "127.0.0.1"
            or urlsplit(settings.database_url).hostname != "127.0.0.1"
            or urlsplit(settings.database_url).path != "/gsm08_rtc"):
        raise SystemExit("Use the isolated loopback gsm08_rtc test environment.")
    probe = os.getenv("GSM_RTC_SMOKE_PROBE_CONTAINER", "gsm08-rtc-probe")

    with httpx.Client(base_url=base_url, timeout=8, trust_env=False) as http:
        def request(method, path, expected, **kwargs):
            response = http.request(method, "/api/v1" + path, **kwargs)
            assert response.status_code == expected, (method, path, response.status_code)
            return response.json()["data"]

        assert http.get("/ready").status_code == 200, "Backend not ready"
        login = request("POST", "/auth/login", 200, json={
            "email": settings.gsm_seed_customer_email,
            "password": settings.gsm_seed_customer_password.get_secret_value(),
        })
        http.headers["Authorization"] = "Bearer " + login["access_token"]

        def new_call():
            return request("POST", "/calls", 201, headers={"Idempotency-Key": str(uuid4())},
                           json={"voice_mode": "LIVE", "locale": "vi-VN"})

        call = new_call()
        route = f"/calls/{call['call_session_id']}"
        session_id = uuid4()
        session = request("POST", route + "/livekit/join", 200, json={
            "request_id": str(session_id), "expected_context_revision": call["context_revision"],
            "expected_audio_epoch": call["audio_epoch"],
        })
        room_name = "gsm-" + session_id.hex
        release_path = route + f"/livekit/sessions/{session_id}"
        try:
            claims = jwt.decode(
                session["participant_token"], settings.gsm_livekit_api_secret.get_secret_value(),
                algorithms=["HS256"], issuer=settings.gsm_livekit_api_key,
                options={"require": ["iss", "sub", "nbf", "exp", "video"]},
            )
            assert claims["sub"] == session["participant_identity"] == f"customer-{session_id}"
            assert claims["video"] == {
                "room": room_name, "roomJoin": True, "canPublish": True, "canSubscribe": True,
                "canPublishData": False, "canPublishSources": ["microphone"],
                "canUpdateOwnMetadata": False,
            }
            assert session["room_name"] == room_name and not session["consent_enabled"]
            assert claims["exp"] - claims["nbf"] == 60
            with connect() as db:
                owner = db.execute(
                    "SELECT actor_id, owner_id, active, dispatch_state FROM call_voice_owners WHERE call_id=%s",
                    (call["call_session_id"],),
                ).fetchone()
            assert owner == {
                "actor_id": UUID(login["user"]["user_id"]), "owner_id": session_id,
                "active": True, "dispatch_state": "READY",
            }
            print("API 200: signed room token, limited grants and authenticated ownership", flush=True)

            result = subprocess.run(
                ["docker", "exec", "-i", probe, "python", "-c", SDK_PROBE],
                input=json.dumps({
                    key: session[key] for key in ("server_url", "participant_token", "room_name", "participant_identity")
                }),
                capture_output=True, text=True, timeout=25, check=False,
            )
            if result.returncode != 0:
                raise AssertionError(f"LiveKit SDK join/disconnect failed (exit {result.returncode})")
            print("SDK joined the expected room with the expected identity and disconnected", flush=True)
        finally:
            assert request("DELETE", release_path, 200) == {"released": True}

        deadline = monotonic() + 10
        media = LiveKitMedia()
        while True:
            with connect() as db:
                owner = db.execute(
                    "SELECT active, dispatch_state FROM call_voice_owners WHERE owner_id=%s", (session_id,),
                ).fetchone()
                cleanup = db.execute(
                    "SELECT 1 FROM voice_room_cleanup WHERE room_name=%s", (room_name,),
                ).fetchone()
            if owner == {"active": False, "dispatch_state": "CLOSED"} and not cleanup and not media._room_exists(room_name):
                break
            assert monotonic() < deadline, "Session or SFU room did not clean up"
            sleep(0.25)
        print("DELETE 200: owner CLOSED, cleanup completed, SFU room absent", flush=True)

        ws_call = new_call()
        ws_id = ws_call["call_session_id"]
        ticket = request("POST", f"/calls/{ws_id}/stream-tickets", 200,
                         headers={"Idempotency-Key": str(uuid4())})
        assert urlsplit(ticket["websocket_url"]).hostname == "127.0.0.1"
        with connect_ws(ticket["websocket_url"], origin=base_url, open_timeout=5, proxy=None) as socket:
            socket.send(json.dumps({
                "version": "1.0", "type": "client.session.start", "event_id": str(uuid4()),
                "call_session_id": ws_id,
                "payload": {"ticket": ticket["ticket"], "resume_after_seq": ticket["resume_after_seq"]},
            }))
            ready = json.loads(socket.recv(timeout=5))
            assert ready["type"] == "server.session.ready" and ready["call_session_id"] == ws_id
        print("Existing WebSocket returned server.session.ready on a separate authenticated call", flush=True)


if __name__ == "__main__":
    main()
