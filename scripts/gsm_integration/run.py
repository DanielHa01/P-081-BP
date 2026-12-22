"""Run Chromium against local Vite, FastAPI and a disposable PostgreSQL database."""

import json
import os
import subprocess
import sys
import threading
import time
from contextlib import nullcontext
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import parse_qs, urlsplit, urlunsplit
from uuid import uuid4

import httpx
import psycopg
from psycopg import sql

from src.gsm.db import migrate, seed

ROOT = Path(__file__).resolve().parents[2]
API = "http://127.0.0.1:58081"


PLACES = {
    "Diem A": (21.028, 105.852, "11"),
    "Diem B": (21.025, 105.841, "12"),
    "Diem xa": (21.20, 105.99, "13"),
    "Bảo tàng Đà Nẵng": (16.0736, 108.2222, "14"),
    "Cầu Rồng": (16.0611, 108.2275, "15"),
    "Lê Văn Thêm": (21.004, 105.804, "16"),
}


def _fixture_route(points):
    """Return a deterministic synthetic road shape with turns for visual tests."""
    (a_lat, a_lng), (b_lat, b_lng) = points
    mid_lng = (a_lng + b_lng) / 2
    return [(a_lat, a_lng), (a_lat, mid_lng), (b_lat, mid_lng), (b_lat, b_lng)]


class FixtureProvider(BaseHTTPRequestHandler):
    """Serve deterministic synthetic VietMap v4 responses for both vehicles."""

    def log_message(self, *_args):
        pass

    def _send_json(self, data):
        payload = json.dumps(data).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        target = urlsplit(self.path)
        query = parse_qs(target.query)
        if target.path == "/api/autocomplete/v4":
            text = query.get("text", [""])[0]
            if text == "Địa chỉ QA lỗi nhà cung cấp":
                self.send_error(503)
                return
            data = [
                {"ref_id": f"auto:{item[2]}", "name": name, "display": f"{name} (fixture)"}
                for name, item in PLACES.items() if name == text or (name == "Lê Văn Thêm" and text == "02 Lê Văn Thêm")
            ]
            if text == "Cho trung ten":
                data = [
                    {"ref_id": "auto:fixture.street." + "x" * 260 + str(index),
                     "name": "Chợ thử nghiệm", "display": f"Chợ thử nghiệm, {address}, Hà Nội"}
                    for index, address in enumerate(["12 Phố A", "24 Phố B"])
                ]
        elif target.path == "/api/place/v4":
            ref = query.get("refid", [""])[0]
            data = next(
                ({"display": f"{name} (fixture)", "lat": point[0], "lng": point[1]}
                 for name, point in PLACES.items() if ref == f"auto:{point[2]}"),
                None,
            )
            if data is None and ref.startswith("auto:fixture.street."):
                index = int(ref[-1])
                address, lat, lng = [("12 Phố A", 21.026, 105.845), ("24 Phố B", 21.030, 105.861)][index]
                data = {"display": f"Chợ thử nghiệm, {address}, Hà Nội", "lat": lat, "lng": lng}
            if data is None:
                self.send_error(404)
                return
        elif target.path == "/api/reverse/v4":
            data = [{"ref_id": "reverse:synthetic-nearby", "display": "Vi tri gan day (fixture)"}]
        elif target.path == "/api/route/v4":
            coordinates = [[float(v) for v in pair.split(",")] for pair in query["point"]]
            far = any(lng == 105.99 for _, lng in coordinates)
            vehicle = query.get("vehicle", [None])[0]
            if vehicle not in {"car", "motorcycle"}:
                self.send_error(400)
                return
            car = vehicle == "car"
            route = {
                "distance": 50000 if far else (3100 if car else 2700),
                "time": 780000 if car else 600000,
                "points_encoded": False,
                "points": {
                    "type": "LineString",
                    "coordinates": [[lng, lat] for lat, lng in _fixture_route(coordinates)],
                },
            }
            data = {"code": "OK", "paths": [route]}
        else:
            self.send_error(404)
            return
        self._send_json(data)


def _wait_for_api(process, log_path):
    expected_source = f"Loaded Uvicorn app from {ROOT / 'src' / 'main.py'}"
    with httpx.Client(timeout=2, trust_env=False) as client:
        for _ in range(60):
            if process.poll() is not None:
                raise RuntimeError(f"Uvicorn exited. See {log_path}")
            try:
                ready = client.get(f"{API}/health").status_code == 200
            except httpx.HTTPError:
                ready = False
            log = log_path.read_text(encoding="utf8")
            if (
                ready
                and expected_source in log
                and "Uvicorn running on http://127.0.0.1:58081" in log
                and process.poll() is None
            ):
                print(expected_source, flush=True)
                return
            time.sleep(0.25)
    raise RuntimeError(f"Uvicorn failed to start. See {log_path}")


def _exercise_browser(output, backend_env, timeout_s):
    startup = (
        "from pathlib import Path; import sys, uvicorn; from src import main; "
        "from scripts.gsm_integration.maps_fixture import install; install(); "
        "actual=Path(main.__file__).resolve(); assert actual == Path(sys.argv[1]).resolve(); "
        "print(f'Loaded Uvicorn app from {actual}', flush=True); "
        "uvicorn.run(main.app, host='127.0.0.1', port=58081, access_log=False)"
    )
    log_path = output / "uvicorn.log"
    with log_path.open("w", encoding="utf8") as log:
        process = subprocess.Popen(
            [sys.executable, "-c", startup, str(ROOT / "src" / "main.py")],
            cwd=ROOT,
            env=backend_env,
            stdout=log,
            stderr=log,
        )
        try:
            _wait_for_api(process, log_path)
            subprocess.run(
                ["node", str(Path(__file__).with_name("browser.cjs"))],
                cwd=ROOT,
                env=backend_env,
                check=True,
                timeout=timeout_s,
            )
        finally:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main():
    """Provision, test and remove only the database created for this run."""
    timeout_error = "GSM_INTEGRATION_BROWSER_TIMEOUT_S must be an integer from 1 to 900"
    try:
        browser_timeout_s = int(os.getenv("GSM_INTEGRATION_BROWSER_TIMEOUT_S", "240"))
    except ValueError as error:
        raise ValueError(timeout_error) from error
    if not 1 <= browser_timeout_s <= 900:
        raise ValueError(timeout_error)
    admin = os.environ.get("GSM_INTEGRATION_DB_ADMIN", "")
    target = urlsplit(admin)
    if (
        target.scheme not in {"postgres", "postgresql"}
        or target.hostname not in {"127.0.0.1", "localhost", "::1"}
        or not target.path.strip("/")
        or target.query
        or target.fragment
    ):
        raise ValueError("Set GSM_INTEGRATION_DB_ADMIN to a disposable loopback PostgreSQL URI with a database name")
    ui = urlsplit(os.getenv("GSM_INTEGRATION_UI", "http://127.0.0.1:5173"))
    if (
        ui.scheme != "http"
        or ui.hostname not in {"127.0.0.1", "localhost", "::1"}
        or ui.port is None
        or ui.username is not None
        or ui.path
        or ui.query
        or ui.fragment
    ):
        raise ValueError("GSM_INTEGRATION_UI must be a loopback HTTP origin with a port")
    mode = os.getenv("GSM_INTEGRATION_MODE", "fixture")
    if mode not in ("fixture", "pilot-fixture", "pilot-provider"):
        raise ValueError("GSM_INTEGRATION_MODE must be fixture, pilot-fixture or pilot-provider")
    real = mode == "pilot-provider"
    if real:
        from src.config import get_settings

        settings = get_settings()
        required = {
            "VIETMAP_API_KEY": settings.vietmap_api_key.get_secret_value(),
            "GSM_PILOT_PICKUP": os.getenv("GSM_PILOT_PICKUP"),
            "GSM_PILOT_DROPOFF": os.getenv("GSM_PILOT_DROPOFF"),
        }
        missing = [name for name, value in required.items() if not value]
        if missing:
            raise ValueError("Pilot provider run requires " + ", ".join(missing))
    db_name = f"gsm08_integration_{uuid4().hex}"
    output = Path(mkdtemp(prefix="gsm08-integration-"))
    print(f"Integration artifacts ({mode}): {output}", flush=True)
    with psycopg.connect(admin, autocommit=True) as db:
        db.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(db_name)))
        try:
            upstream = nullcontext() if real else ThreadingHTTPServer(("127.0.0.1", 0), FixtureProvider)
            with upstream as fixture:
                if fixture:
                    threading.Thread(target=fixture.serve_forever, daemon=True).start()
                try:
                    provider = f"http://127.0.0.1:{fixture.server_port}" if fixture else None
                    env = dict(
                        os.environ,
                        DATABASE_URL=urlunsplit(target._replace(path=f"/{db_name}")),
                        APP_ENV="development",
                        GSM_JWT_SECRET=uuid4().hex + uuid4().hex,
                        GSM_ENABLE_MOCK="false",
                        GSM_SEED_CUSTOMER_EMAIL="test-customer@example.test",
                        GSM_SEED_OPERATOR_EMAIL="test-operator@example.test",
                        GSM_SEED_CUSTOMER_PASSWORD=uuid4().hex,
                        GSM_SEED_OPERATOR_PASSWORD=uuid4().hex,
                        GSM_MANUAL_INPUT_POLICY="VOICE_FIRST" if mode == "fixture" else "NONVOICE_PILOT",
                        GSM_INTEGRATION_MODE=mode,
                        GSM_MAP_PROVIDER="VIETMAP",
                        GSM_INTEGRATION_MAPS_FIXTURE=provider or "",
                        GSM_VOICE_WS_URL="",
                        GSM_VOICE_SERVICE_SECRET="",
                        GSM_INTEGRATION_UI=ui.geturl(),
                        CORS_ORIGINS=ui.geturl(),
                        GSM_WEB_SESSION_ORIGINS=ui.geturl(),
                        GSM_WEB_SESSION_ALLOW_HTTP_LOOPBACK="true",
                        GSM_PY=sys.executable,
                        GSM_REPO=str(ROOT),
                        GSM_INTEGRATION_OUTPUT=str(output),
                    )
                    if fixture:
                        env.update(VIETMAP_API_KEY="synthetic-fixture-only")
                    else:
                        env.setdefault("GSM_INTEGRATION_SCENARIO", "provider-smoke")
                    os.environ.update(env)
                    if real:
                        # Discard the preflight settings so migration targets the disposable DB.
                        get_settings.cache_clear()
                    migrate()
                    seed()
                    _exercise_browser(output, env, browser_timeout_s)
                finally:
                    if fixture:
                        fixture.shutdown()
        finally:
            db.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(db_name)))


if __name__ == "__main__":
    main()
