"""Serve the independent browser voice QA client on an isolated local backend."""

import argparse
import os
import sys
from pathlib import Path

import httpx
import uvicorn
from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.services.voice_booking.audio import RATE, VadDecision  # noqa: E402


class ManualEndpoint:
    """Keep the complete PCM turn until the QA client commits it."""

    retained_start = 0

    def __init__(self):
        self.samples = 0

    def feed(self, samples):
        self.samples += len(samples)
        if self.samples > RATE * 30:
            return (VadDecision("repeat", "max_duration", self.samples, 0, self.samples),)
        return ()

    def flush(self):
        if self.samples < RATE // 5:
            return (VadDecision("repeat", "no_speech", self.samples, 0, self.samples),)
        return (VadDecision("utterance", "manual_pcm", self.samples, 0, self.samples, 0, self.samples),)


def is_local_qa_request(request: Request, port: int) -> bool:
    host = f"127.0.0.1:{port}"
    return (
        request.client is not None and request.client.host == "127.0.0.1"
        and request.headers.get("host") == host and request.headers.get("origin") == f"http://{host}"
        and request.headers.get("x-voice-qa") == "1"
    )


def build_app(port: int, *, manual_endpoint: bool = False, transcript_probe: bool = False,
              full_transcript: bool = False):
    if not 1024 <= port <= 65535:
        raise ValueError("Pick a non-privileged local port.")
    from eval.voice.voice_replay import qa_database

    dsn = os.environ["GSM_VOICE_EVAL_QA_DB_DSN"]
    db_name = qa_database(dsn)
    if full_transcript and (transcript_probe or not db_name.startswith("gsm08_eval_full_transcript_")):
        raise ValueError("Full transcript mode requires its own loopback QA database and process.")
    origin = f"http://127.0.0.1:{port}"
    os.environ.update(
        APP_ENV="development", DATABASE_URL=dsn, CORS_ORIGINS=origin,
        GSM_MANUAL_INPUT_POLICY="VOICE_FIRST", GSM_VOICE_WS_URL=f"ws://127.0.0.1:{port}/api/v1/voice-stream",
        GSM_ENABLE_MOCK="0", GSM_VOICE_LIVE_CAPTIONS="1", GSM_VOICE_AUTO_BARGE_IN="0",
    )
    from src.config import get_settings
    from src.main import app

    if manual_endpoint:
        from src.services.voice_booking import host

        configured_host = host.configured_host

        def configure_for_manual_qa(settings):
            voice = configured_host(settings)
            voice.detector_factory = ManualEndpoint
            return voice

        host.configured_host = configure_for_manual_qa

    get_settings.cache_clear()
    settings = get_settings()
    email = settings.gsm_seed_customer_email
    password = settings.gsm_seed_customer_password.get_secret_value()
    if not email or not password:
        raise ValueError("Configure and seed a QA customer before launching the UI.")

    @app.middleware("http")
    async def secure_qa_page(request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/voice-qa"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
            if response.status_code == 200 and request.url.path.endswith((".mjs", ".js")):
                response.headers["Content-Type"] = "text/javascript; charset=utf-8"
            response.headers["Permissions-Policy"] = "microphone=(self), camera=()"
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; connect-src 'self' " + origin.replace("http:", "ws:") + "; "
                "object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
            )
        return response

    @app.post("/voice-qa/session", include_in_schema=False)
    async def start_qa_session(request: Request):
        if not is_local_qa_request(request, port):
            return JSONResponse({"detail": "Local QA origin required."}, status_code=403)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=origin) as client:
            result = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
        if not result.is_success:
            return JSONResponse({"detail": "QA login failed. Check the seeded database."}, status_code=result.status_code)
        return {"data": {"access_token": result.json()["data"]["access_token"],
                         "endpoint_mode": ("transcript" if full_transcript else
                                           "manual" if manual_endpoint else "auto")}}

    if transcript_probe:
        from scripts.voice_ui_qa_transcript import mount_transcript_probe

        if settings.gsm_map_provider != "VIETMAP":
            raise ValueError("The transcript probe requires VietMap.")
        mount_transcript_probe(app, port, email)
    if full_transcript:
        from scripts.voice_ui_qa_full_transcript import mount_full_transcript

        if settings.gsm_map_provider != "VIETMAP":
            raise ValueError("Full transcript mode requires VietMap.")
        mount_full_transcript(app, port, ManualEndpoint)
    app.mount("/voice-qa", StaticFiles(directory=Path(__file__).with_suffix(""), html=True), name="voice-qa")
    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8020)
    parser.add_argument("--manual-endpoint", action="store_true", help="Submit complete PCM on explicit commit.")
    parser.add_argument("--transcript-probe", action="store_true", help="Enable the local transcript-to-map probe.")
    parser.add_argument("--full-transcript", action="store_true", help="Enable local transcript-only voice booking QA.")
    args = parser.parse_args()
    uvicorn.run(build_app(args.port, manual_endpoint=args.manual_endpoint, transcript_probe=args.transcript_probe,
                          full_transcript=args.full_transcript),
                host="127.0.0.1", port=args.port,
                access_log=False, ws_max_size=4096, ws_max_queue=16)


if __name__ == "__main__":
    main()
