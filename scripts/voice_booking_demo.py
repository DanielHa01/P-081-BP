"""Demo localhost Google STT → LLM → workflow booking → Google TTS."""
from __future__ import annotations

import argparse
import asyncio
import json
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.services.voice_booking.support import setting  # noqa: E402

MAX_UPLOAD = 6*1024*1024

class DemoState:
    def __init__(self, *, nlu=None):
        self.token = secrets.token_hex(24)
        self.gate = threading.Lock()
        self.booking = None
        self.nlu = nlu

    def config(self):
        return dict(token=self.token, default_engine='google', max_seconds=30,
                    booking_prototype=True, default_nlu_mode='llm',
                    booking_address_source=getattr(self.booking.flow.resolver, 'source', 'pending') if self.booking else None,
                    booking_places=getattr(self.booking.flow.resolver, 'entries', []) if self.booking else [],
                    booking_tts_provider=getattr(self.booking.tts, 'provider', 'pending') if self.booking else None,
                    booking_stt_provider='google')

    def close(self):
        if self.booking is not None:
            self.booking.close()
        if self.nlu is not None:
            self.nlu.close()


class DemoHandler(BaseHTTPRequestHandler):
    def log_message(self, message, *args):
        # Request body, transcript and local audio paths are never logged.
        pass

    @property
    def state(self):
        return self.server.state

    def allowed(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return (self.headers.get("Host") in hosts
                and (origin is None or origin in {f"http://{host}" for host in hosts}))

    def send(self, status, data, content_type="application/json; charset=utf-8"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Permissions-Policy", "microphone=(self), camera=()")
        self.send_header("Content-Security-Policy", f"default-src 'self'; script-src 'nonce-{self.state.token}'; style-src 'nonce-{self.state.token}'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802 - HTTP handler API.
        if not self.allowed():
            return self.send(403, dict(error="Chỉ cho phép origin localhost của demo"))
        target = urlsplit(self.path)
        try:
            if target.path == "/":
                html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
                return self.send(200, html.replace("__NONCE__", self.state.token).encode("utf-8"), "text/html; charset=utf-8")
            if target.path == "/api/config":
                return self.send(200, self.state.config())
            if target.path == "/favicon.ico":
                return self.send(204, b"", "image/x-icon")
            return self.send(404, dict(error="Không có tài nguyên này"))
        except (OSError, ValueError) as exc:
            return self.send(400, dict(error=str(exc)))

    def do_POST(self):  # noqa: N802 - HTTP handler API.
        if not self.allowed() or not secrets.compare_digest(self.headers.get("X-Demo-Token", ""), self.state.token):
            return self.send(403, dict(error="Origin hoặc token demo không hợp lệ; tải lại trang"))
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= MAX_UPLOAD:
                return self.send(413, dict(error="Dữ liệu rỗng hoặc vượt giới hạn 6 MiB"))
            self.connection.settimeout(15)
            body = self.rfile.read(length)
            if len(body) != length:
                raise ValueError("Chưa nhận đủ dữ liệu")
            path = urlsplit(self.path).path
            if path.startswith('/api/booking/'):
                return self.booking_request(path, body)
            return self.send(404, dict(error="Không có thao tác này"))
        except BlockingIOError as exc:
            return self.send(409, dict(error=str(exc)))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return self.send(400, dict(error=str(exc)))

    def booking_request(self, path, body):
        controller = self.state.booking
        if controller is None:
            return self.send(404, dict(error='Chưa bật booking prototype'))
        from src.services.voice_booking.contracts import ServiceError
        from src.services.voice_booking.stt import normalize_audio
        if not self.state.gate.acquire(blocking=False):
            return self.send(409, dict(error='Đang xử lý một lượt; hãy chờ kết quả'))
        try:
            if path == '/api/booking/start':
                return self.send(200, controller.start())
            if path == '/api/booking/audio':
                query = parse_qs(urlsplit(self.path).query)
                sid = query.get('session_id', [''])[0]
                controller.flow.session(sid)
                audio, diagnostic = normalize_audio(body, use_vad=query.get('vad', ['false'])[0] == 'true')
                result = asyncio.run(controller.audio(sid, audio))
                result['audio_diagnostics'] = diagnostic
                result.setdefault('trace', []).insert(0, dict(stage='audio', status='success', latency_ms=None, **diagnostic))
                return self.send(200, result)
            payload = json.loads(body)
            if not isinstance(payload, dict):
                raise ValueError('Cần JSON object')
            if path == '/api/booking/text':
                if not isinstance(payload.get('text'), str):
                    raise ValueError('Cần text dạng chuỗi')
                return self.send(200, asyncio.run(controller.text(payload['session_id'], payload['text'])))
            if path == '/api/booking/tts':
                reply = asyncio.run(controller.speak(payload['session_id'], payload['reply_id']))
                return self.send(200, reply.data, reply.mime)
            return self.send(404, dict(error='Không có thao tác booking này'))
        except ServiceError as exc:
            return self.send(502, dict(error=str(exc), code=exc.code, outcome_unknown=exc.outcome_unknown,
                                       trace=getattr(exc, 'trace', [dict(stage='audio', status='error', code=exc.code, latency_ms=None)])))
        except (OSError, ValueError, KeyError, TypeError):
            return self.send(400, dict(error='Dữ liệu hoặc session booking không hợp lệ'))
        finally:
            self.state.gate.release()

def build_booking_controller(args, nlu):
    sys.path.insert(0, str(ROOT))
    from src.agents.booking_understanding import LlmBookingUnderstanding
    from src.services.voice_booking.flow import VoiceBookingFlow
    from src.services.voice_booking.google import GoogleVoiceSettings, GoogleVoiceUsage
    from src.services.voice_booking.runtime import BookingController, PendingProvider
    from src.services.voice_booking.stt import GoogleCloudSttAdapter
    from src.services.voice_booking.tools import (
        GoogleAddressResolver,
        SeededAddressResolver,
        SqliteBookingRepository,
        TrialBudget,
    )
    from src.services.voice_booking.tts import GoogleCloudTtsAdapter

    budget = TrialBudget(ROOT/'.venv/voice-booking/provider-usage.jsonl',
                         dict(maps=args.maps_request_limit))
    resolver, tts = PendingProvider(), PendingProvider()
    address_provider = args.address_provider or ('google' if args.maps_live_confirmed else 'seed')
    if address_provider == 'seed':
        resolver = SeededAddressResolver(ROOT/'src/services/voice_booking/places.json')
    elif address_provider == 'google':
        if not args.maps_live_confirmed:
            raise ValueError('Google Maps live cần xác nhận quota')
        bounds = tuple(float(n) for n in args.service_bounds.split(','))
        if args.maps_request_limit <= 0:
            raise ValueError('Cần maps-request-limit được xác nhận trước live')
        resolver = GoogleAddressResolver(setting('GOOGLE_MAPS_API_KEY'), args.service_area, bounds, budget=budget)
    config = GoogleVoiceSettings.from_env(setting)
    usage = GoogleVoiceUsage(stt_seconds=config.stt_limit_seconds, tts_characters=config.tts_limit_characters)
    if args.tts_live_confirmed and args.tts_provider == 'google':
        tts = GoogleCloudTtsAdapter(config, usage)
    elif args.tts_live_confirmed:
        raise ValueError('MVP hiện dùng --tts-provider google; voice/cap cấu hình qua environment')
    stt = GoogleCloudSttAdapter(config, usage)
    flow = VoiceBookingFlow(LlmBookingUnderstanding(nlu, getattr(resolver, 'entries', ())), resolver,
                            SqliteBookingRepository(ROOT/'.venv/voice-booking/requests.sqlite3'))
    return BookingController(flow, stt, tts)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8768)
    parser.add_argument("--nlu-free-tier-confirmed", action="store_true")
    parser.add_argument('--address-provider', choices=('seed', 'google', 'pending'))
    parser.add_argument('--maps-live-confirmed', action='store_true')
    parser.add_argument('--maps-request-limit', type=int, default=0)
    parser.add_argument('--service-area', default='')
    parser.add_argument('--service-bounds', default='', help='south,west,north,east')
    parser.add_argument('--tts-provider', choices=('pending', 'google'), default='pending')
    parser.add_argument('--tts-live-confirmed', action='store_true')
    args = parser.parse_args()
    if not 0 < args.port <= 65535:
        parser.error("Port phải trong 1–65535")
    from src.agents.booking_understanding import GroqBookingClient
    try:
        nlu = GroqBookingClient(free_tier_confirmed=args.nlu_free_tier_confirmed)
    except ValueError as exc:
        parser.error(str(exc))
    state = DemoState(nlu=nlu)
    try:
        state.booking = build_booking_controller(args, nlu)
    except ValueError as exc:
        state.close()
        parser.error(str(exc))
    server = ThreadingHTTPServer(("127.0.0.1", args.port), DemoHandler)
    server.state = state
    print(f"Demo Google STT → LLM → Google TTS: http://127.0.0.1:{args.port} — Ctrl+C để dừng.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        state.close()

if __name__ == "__main__":
    main()
