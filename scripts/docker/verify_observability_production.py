"""One authorized synthetic production voice turn, without any booking action."""
import asyncio
import base64
from datetime import timedelta
import hmac
import json
from pathlib import Path
import sys
import time
from urllib.request import Request, urlopen
from uuid import UUID, uuid4
import wave

from websockets.asyncio.client import connect
from src.config import get_settings
from src.gsm.auth import issue_session, now
from src.gsm.db import connect as db_connect

ORIGIN = "https://g08va.duckdns.org"


async def exercise(path):
    with wave.open(str(path)) as source:
        assert (source.getnchannels(), source.getsampwidth(), source.getframerate()) == (1, 2, 16000)
        assert 320 <= source.getnframes() <= 48000
        pcm = source.readframes(source.getnframes())
    user_id = uuid4()
    call_id = None
    with db_connect() as db:
        row = db.execute(
            """INSERT INTO users (id,email,password_hash,display_name,role)
               VALUES (%s,%s,'!','Synthetic observability','CUSTOMER') RETURNING *""",
            (user_id, f"obs-{user_id}@example.invalid"),
        ).fetchone()
    token = issue_session(row, expires_at=now() + timedelta(minutes=4))["access_token"]

    def post(path, body):
        request = Request(
            "http://127.0.0.1:8000/api/v1" + path,
            data=json.dumps(body).encode() if body is not None else b"",
            headers={"Authorization": "Bearer " + token, "Origin": ORIGIN,
                     "Content-Type": "application/json", "Idempotency-Key": str(uuid4())},
            method="POST",
        )
        with urlopen(request, timeout=12) as response:
            return json.load(response)["data"]

    try:
        call_id = post("/calls", {"voice_mode": "LIVE", "locale": "vi-VN"})["call_session_id"]
        ticket = post(f"/calls/{call_id}/stream-tickets", None)["ticket"]
        secret = get_settings().gsm_jwt_secret.get_secret_value().encode()
        key = hmac.digest(secret, b"gsm08:observability-reference:v1", "sha256")
        timestamp = str(int(time.time()))
        signature = hmac.digest(key, b"synthetic:" + UUID(call_id).bytes + timestamp.encode(), "sha256").hex()
        async with connect(
            "ws://127.0.0.1:8000/api/v1/voice-stream", origin=ORIGIN,
            additional_headers={"x-gsm-synthetic-marker": timestamp + "." + signature},
        ) as ws:
            async def send(kind, **payload):
                await ws.send(json.dumps({"version": "1.0", "type": "client." + kind,
                                          "event_id": str(uuid4()), "call_session_id": call_id,
                                          "payload": payload}))

            async def read(kind):
                while True:
                    event = json.loads(await ws.recv())
                    if event["type"] == "server.error":
                        raise RuntimeError(event["payload"].get("error_code", "voice_error"))
                    if event["type"] == "server." + kind:
                        return event["payload"]

            await send("session.start", ticket=ticket, resume_after_seq=0)
            await read("session.ready")
            await send("playback.finished", **(await read("response.finished")))
            turn = str(uuid4())
            await send("audio.start", turn_id=turn)
            frames = [pcm[offset:offset + 640].ljust(640, b"\0") for offset in range(0, len(pcm), 640)]
            for index, frame in enumerate(frames):
                await send("audio.append", turn_id=turn, chunk_index=index,
                           pcm_s16le_base64=base64.b64encode(frame).decode())
            await send("audio.commit", turn_id=turn, last_chunk_index=len(frames)-1)
            assert (await read("transcript.final"))["turn_id"] == turn
            await send("playback.finished", **(await read("response.finished")))
        with db_connect() as db:
            assert db.execute("SELECT count(*) AS n FROM bookings WHERE call_session_id=%s",
                              (call_id,)).fetchone()["n"] == 0
        print("Synthetic voice turn completed with zero bookings.")
    finally:
        try:
            if call_id:
                post(f"/calls/{call_id}/end", {"reason": "CUSTOMER_ENDED"})
        finally:
            with db_connect() as db:
                db.execute("UPDATE users SET status='DISABLED' WHERE id=%s", (user_id,))


async def main():
    async with asyncio.timeout(65):
        await exercise(Path(sys.argv[1]))


if __name__ == "__main__":
    asyncio.run(main())
