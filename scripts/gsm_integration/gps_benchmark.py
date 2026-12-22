"""Compare the GPS browser flow using a disposable PostgreSQL schema and public test point."""

import argparse
import json
import os
import secrets
import socket
import statistics
import subprocess
import tempfile
from pathlib import Path
from threading import Thread
from time import perf_counter, sleep
from urllib.parse import quote, urlsplit
from uuid import uuid4

import httpx
import psycopg
import uvicorn
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
SOURCE_FILES = {"BookingPanel.tsx", "RoutePlanner.tsx", "useBookingController.ts", "pickup-position.ts"}


def reserve_origins():
    with socket.socket() as ui, socket.socket() as api:
        ui.bind(("127.0.0.1", 0))
        api.bind(("127.0.0.1", 0))
        return tuple(f"http://127.0.0.1:{listener.getsockname()[1]}" for listener in (ui, api))


def wait_ready(url, process=None):
    for _ in range(50):
        if process and process.poll() is not None:
            break
        try:
            response = httpx.get(url, timeout=1, trust_env=False)
            if response.status_code == 200:
                return response
        except httpx.HTTPError:
            pass
        sleep(0.24)
    raise RuntimeError("Benchmark service did not become ready")


def summarize(records, fields):
    return {field: [round(statistics.median(values)), round(min(values)), round(max(values))]
            for field in fields if (values := [record[field] for record in records if record.get(field) is not None])}


def run(args, pool):
    from src.config import get_settings
    from src.gsm import providers
    from src.gsm.db import migrate, seed
    from src.main import app

    cfg = get_settings()
    if args.provider == "vietmap" and not cfg.vietmap_api_key.get_secret_value():
        raise RuntimeError("VietMap key is not configured")
    migrate()
    seed()
    reverse_durations = []
    real_reverse = providers.reverse

    def measured_reverse(point):
        started = perf_counter()
        try:
            if args.provider == "vietmap":
                return real_reverse(point)
            sleep(0.08)
            return [{"display_address": "Địa chỉ GPS thử nghiệm", "provider": "VIETMAP", "place_ref": "gps-fixture",
                     "location": point, "source": "DEVICE_LOCATION"}]
        finally:
            reverse_durations.append((perf_counter() - started) * 1000)

    providers.reverse = measured_reverse
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=urlsplit(API).port, access_log=False, log_level="warning"))
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    try:
        ready = wait_ready(API + "/ready").json()
        expected = {"max_age_s": cfg.gsm_location_max_age_s, "max_accuracy_m": cfg.gsm_location_max_accuracy_m,
                    "future_skew_s": cfg.gsm_location_future_skew_s}
        assert ready["capabilities"]["pickup_location"] == expected
        print(json.dumps({"runtime": {"ui": UI, "api": API, "pickup_location": expected}, "provider": args.provider}))
        for variant in (["before", "after"] if args.baseline_dir else ["after"]):
            for profile in args.profile:
                with tempfile.TemporaryDirectory(prefix="gsm08-gps-config-") as folder:
                    write_config(Path(folder) / "vite-gps.mjs", args.baseline_dir if variant == "before" else None)
                    reverse_durations.clear()
                    records = browser_run(Path(folder) / "vite-gps.mjs", variant, profile, args.samples, pool)
                    fields = ("openToClick", "openToSuggestion", "permission", "device", "create", "restore", "address", "fixToRequest", "render", "total")
                    provider_stages = {"first": [], "repeat": []}
                    calls = iter(reverse_durations)
                    for sample in records:
                        for stage in provider_stages:
                            provider_stages[stage].extend(next(calls) for _ in range(sample[stage]["reverse"]))
                    assert next(calls, None) is None
                    print(json.dumps({"variant": variant, "profile": profile, "n": len(records), "median_min_max_ms": {
                        "first": summarize([sample["first"] for sample in records], fields),
                        "repeat": summarize([sample["repeat"] for sample in records], fields),
                        "restore_after_navigation": summarize(records, ("restore",))["restore"],
                        "provider_first": summarize([{"ms": value} for value in provider_stages["first"]], ("ms",)).get("ms"),
                        "provider_repeat": summarize([{"ms": value} for value in provider_stages["repeat"]], ("ms",)).get("ms"),
                    }, "device_calls_and_reverse": [[sample["first"]["native"], sample["first"]["reverse"],
                                                      sample["repeat"]["reverse"]] for sample in records]}))
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        providers.reverse = real_reverse


def write_config(path, baseline):
    frontend = ROOT / "frontend"
    lines = [f"import base from {json.dumps((frontend / 'vite.config.ts').as_posix())};"]
    if baseline:
        contents = {filename: (baseline / filename).read_text(encoding="utf-8-sig") for filename in SOURCE_FILES}
        lines += [f"const baseline = {json.dumps(contents)};",
                  "const applyBaseline = {name:'gps-before', enforce:'pre', transform(_,id) {"
                  " const tag=id.split('?')[0].replaceAll('\\\\','/');"
                  " if(tag.includes('/src/modules/booking/')) return baseline[tag.split('/').pop()] ?? null; }};",
                  "export default {...base, plugins:[applyBaseline, ...base.plugins]};"]
    else:
        lines.append("export default base;")
    path.write_text("\n".join(lines), encoding="utf8")


def browser_run(config, variant, profile, samples, credentials):
    frontend = ROOT / "frontend"
    env = {**os.environ, **credentials, "GSM_GPS_VARIANT": variant, "GSM_GPS_PROFILE": profile, "GSM_GPS_UI": UI,
           "GSM_GPS_SAMPLES": str(samples), "VITE_API_BASE_URL": API, "VITE_GSM_WEB_SESSION": "1", "VITE_VIETMAP_TILEMAP_KEY": ""}
    with subprocess.Popen(["node", "node_modules/vite/bin/vite.js", "--host", "127.0.0.1", "--port", str(urlsplit(UI).port), "--strictPort",
                           "--config", str(config)], cwd=frontend, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        try:
            wait_ready(UI + "/login", proc)
            output = subprocess.run(["node", "tests/live/measure-pickup.cjs"], cwd=frontend, env=env, text=True,
                                    capture_output=True, timeout=100, check=False)
            if output.returncode:
                raise RuntimeError("Chromium benchmark failed. " + output.stderr.strip())
            return [json.loads(line) for line in output.stdout.splitlines()]
        finally:
            proc.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("fixture", "vietmap"), default="fixture")
    parser.add_argument("--profile", choices=("prompt", "prepared"), action="append")
    parser.add_argument("--samples", type=int, default=2, choices=(1, 2, 3))
    parser.add_argument("--baseline-dir", type=Path)
    args = parser.parse_args()
    UI, API = reserve_origins()
    args.profile = args.profile or ["prompt"]
    db = os.environ["GSM_TEST_DATABASE_URL"]
    schema = "gps_latency_" + uuid4().hex
    password = secrets.token_hex(16)
    email = "gps-customer@example.test"
    db_uri = db + ("&" if "?" in db else "?") + "options=" + quote("-csearch_path=" + schema)
    os.environ.update(DATABASE_URL=db_uri, APP_ENV="test", GSM_JWT_SECRET=secrets.token_hex(32),
                      GSM_SEED_CUSTOMER_EMAIL=email, GSM_SEED_CUSTOMER_PASSWORD=password, GSM_SEED_OPERATOR_EMAIL="gps-operator@example.test",
                      GSM_SEED_OPERATOR_PASSWORD=secrets.token_hex(16), GSM_MAP_PROVIDER="VIETMAP",
                      GSM_MANUAL_INPUT_POLICY="NONVOICE_PILOT", GSM_ENABLE_MOCK="false", GSM_VOICE_WS_URL="",
                      GSM_PROVIDER_RESULT_PURGE_INTERVAL_S="0", CORS_ORIGINS=UI, GSM_WEB_SESSION_ORIGINS=UI,
                      GSM_WEB_SESSION_ALLOW_HTTP_LOOPBACK="true", SMTP_HOST="", OTP_HMAC_SECRET="", REDIS_URL="")
    with psycopg.connect(db, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            run(args, {"GSM_GPS_ACCOUNT": email, "GSM_GPS_PASSWORD": password})
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
