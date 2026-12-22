"""Exercise an already-built release image using an isolated production-mode Compose project."""

import argparse
import base64
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from http.client import HTTPConnection
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REHEARSAL_ORIGIN = "https://rehearsal.invalid"
PR53_SCHEMA = "010_operator_workspace"


def check_web(address, version, expected_sha):
    """Exercise the shipped Nginx routes and a real upgrade, without starting a voice session."""
    for path in ("/login", "/customer/call", "/operator/queue"):
        with urlopen(f"http://{address}{path}", timeout=10) as response:
            assert response.headers.get_content_type() == "text/html"
            html = response.read().decode("utf-8")
            assert 'id="root"' in html
            assert f'<meta name="gsm-release-sha" content="{expected_sha}">' in html
            assert response.headers.get("Cache-Control") == "no-cache"
    with urlopen(f"http://{address}/openapi.json", timeout=10) as response:
        assert json.load(response)["info"]["version"] == version
    # The public TLS ingress overwrites this header before forwarding to loopback.
    for scheme, expected_status in (("https", 401), ("http", 403)):
        edge = HTTPConnection(address, timeout=10)
        try:
            edge.request("POST", "/api/v1/auth/session", headers={
                "Host": "rehearsal.invalid", "Origin": REHEARSAL_ORIGIN,
                "X-GSM-Web-Session": "1", "X-Forwarded-Proto": scheme,
            })
            assert edge.getresponse().status == expected_status
        finally:
            edge.close()
    socket = HTTPConnection(address, timeout=10)
    try:
        socket.request("GET", "/api/v1/voice-stream", headers={
            "Upgrade": "websocket", "Connection": "Upgrade", "Origin": REHEARSAL_ORIGIN,
            "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": base64.b64encode(secrets.token_bytes(16)).decode(),
        })
        assert socket.getresponse().status == 101
    finally:
        socket.close()


def rehearse(image, expected_sha, web=False):
    """Run migrations, initialize pilot data twice, check the API and remove the disposable volumes."""
    reference = json.loads((ROOT / "docs/contracts/reference/openapi.json").read_text(encoding="utf8"))
    project = "gsm-rehearsal-" + secrets.token_hex(8)
    with tempfile.TemporaryDirectory() as directory:
        config = Path(directory) / "rehearsal.env"
        adc = Path(directory) / "offline-adc.json"
        adc.write_text(json.dumps({
            "type": "authorized_user", "client_id": "offline", "client_secret": "offline",
            "refresh_token": "offline",
        }), encoding="utf8")
        # Only these ten migrations were installed by the earlier release.
        baseline = Path(directory) / "pr53"
        baseline.mkdir()
        migrations = sorted((ROOT / "src/gsm/migrations").glob("*.sql"))
        for migration in migrations:
            if migration.stem <= PR53_SCHEMA:
                shutil.copyfile(migration, baseline / migration.name)
        config.write_text(
            f"GSM_PG_PASSWORD={secrets.token_hex(24)}\n"
            f"GSM_JWT_SECRET={secrets.token_hex(32)}\n"
            f"OTP_HMAC_SECRET={secrets.token_hex(32)}\n"
            "SMTP_HOST=smtp.invalid\nSMTP_USER=qa@example.test\nSMTP_APP_PASSWORD=rehearsal-only\n"
            "DEEPSEEK_API_KEY=rehearsal-only\nVIETMAP_API_KEY=rehearsal-only\nGOOGLE_CLOUD_PROJECT=offline-qa\n"
            "GSM_SERVICE_REGION=VIETNAM\n",
            encoding="utf8",
        )
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("COMPOSE_", "GSM_"))}
        env.update(GSM_PILOT_ENV_FILE=str(config), GSM_RELEASE_IMAGE=image,
                   GSM_RELEASE_ORIGIN=REHEARSAL_ORIGIN, GSM_PILOT_API_PORT="0", GSM_RELEASE_WEB_PORT="0",
                   GSM_RELEASE_VOICE_MODE="FULL", GSM_GOOGLE_ADC_FILE=str(adc),
                   GSM_VOICE_WS_URL="wss://rehearsal.invalid/api/v1/voice-stream")
        base = ["docker", "compose", "--env-file", str(config), "-p", project,
                "-f", "compose.pilot.yml", "-f", "compose.production.yml", "-f", "compose.google-adc.yml"]
        if web:
            base += ["-f", "compose.web.yml"]

        def compose(*args, capture=False):
            return subprocess.run(base + list(args), cwd=ROOT, env=env, check=True,
                                  stdout=subprocess.PIPE if capture else None, text=True).stdout

        def sql(query):
            return compose("exec", "-T", "postgres", "psql", "-X", "-v", "ON_ERROR_STOP=1",
                           "-U", "gsm08", "-d", "gsm08", "-At", "-c", query, capture=True).strip()

        try:
            services = json.loads(compose("--profile", "legacy", "config", "--format", "json", capture=True))["services"]
            for name in ("migrate", "api", "worker"):
                service = services[name]
                assert service["image"] == image
                assert service["environment"]["GSM_SERVICE_REGION"] == "VIETNAM"
                assert service["environment"]["APP_ENV"] == "production"
            compose("pull", "--policy", "missing", "postgres", "redis")
            compose("up", "-d", "--wait", "postgres", "redis")
            compose("run", "--rm", "--no-deps", "-v", f"{baseline}:/app/src/gsm/migrations:ro", "migrate")
            assert sql("SELECT max(version) FROM gsm_migrations") == PR53_SCHEMA
            customer = "00000000-0000-4000-8000-000000000053"
            sql(f"INSERT INTO users (id, role, display_name, email_otp_address) "
                f"VALUES ('{customer}', 'CUSTOMER', 'Upgrade fixture', 'upgrade@example.test')")
            catalog = ["python", "-m", "src.gsm.db", "seed-pilot-catalog"]
            # Populate the legacy schema directly. Current catalog seeding reads
            # measurement columns introduced after this baseline.
            sql("""
                INSERT INTO fleet_vehicles (
                    vehicle_ref, vehicle_category, region_code, approach_m,
                    remaining_range_m, reserve_m, eta_s, available, driver_display_name, lat, lng
                )
                SELECT 'SIMV-HN-REHEARSAL-' || lpad(i::text, 2, '0'), 'CAR', 'HANOI', i * 100,
                       75000, 10000, 120, i <> 1, 'Legacy driver', 21.03, 105.85
                FROM generate_series(1, 48) AS series(i)
            """)
            legacy_query = """
                SELECT count(*), count(*) FILTER (WHERE available) FROM fleet_vehicles WHERE region_code='HANOI'
            """
            legacy_vehicle_query = """
                SELECT region_code, available, driver_display_name, lat, lng FROM fleet_vehicles
                WHERE vehicle_ref='SIMV-HN-REHEARSAL-01'
            """
            assert sql(legacy_query) == "48|47"
            legacy_vehicle = sql(legacy_vehicle_query)
            assert legacy_vehicle == "HANOI|f|Legacy driver|21.03|105.85"
            compose("run", "--rm", "--no-deps", "migrate")
            assert sql("SELECT max(version) FROM gsm_migrations") == migrations[-1].stem
            assert sql("SELECT id FROM users WHERE email_otp_address='upgrade@example.test'") == customer
            active_profile = "from src.config import get_settings; assert get_settings().gsm_service_region == 'VIETNAM'"
            for service in ("migrate", "worker"):
                compose("run", "--rm", "--no-deps", service, "python", "-c", active_profile)
            national = "region_code='VIETNAM'"
            catalog_query = (
                f"SELECT (SELECT count(*) FROM fleet_vehicles WHERE {national}), "
                f"(SELECT count(DISTINCT service_code) FROM fleet_vehicles WHERE {national} AND available), "
                f"(SELECT count(DISTINCT (lat, lng)) FROM fleet_vehicles WHERE {national}), "
                f"(SELECT count(NULLIF(btrim(driver_display_name), '')) FROM fleet_vehicles WHERE {national}), "
                "(SELECT count(DISTINCT s.id) FROM pricing_policies p JOIN service_types s ON s.id=p.service_type_id "
                "WHERE s.enabled AND p.is_active AND p.region_code='VIETNAM' AND p.basis='PROJECT_DEMO' "
                "AND p.effective_at<=now() AND (p.expires_at IS NULL OR p.expires_at>now()))"
            )
            for _ in range(2):
                compose("run", "--rm", "--no-deps", "migrate", *catalog)
                assert sql(catalog_query) == "3000|4|71|3000|4"
                assert sql(legacy_query) == "48|47"
                assert sql(legacy_vehicle_query) == legacy_vehicle
                assert sql("SELECT id FROM users WHERE email_otp_address='upgrade@example.test'") == customer
                assert sql("SELECT count(*) FROM users") == "1"
            compose("up", "-d", "--no-build", "--pull", "never", "--wait", "--wait-timeout", "120", "api")
            compose("exec", "-T", "api", "python", "-c", active_profile)
            compose("exec", "-T", "api", "python", "-m", "scripts.gsm_auth.preflight", "--voice-providers")
            address = compose("port", "api", "8000", capture=True).strip()
            if not address.startswith("127.0.0.1:"):
                raise RuntimeError("Expected a loopback-only rehearsal API")
            with urlopen(f"http://{address}/ready", timeout=10) as response:
                ready = json.load(response)
                assert ready["release"]["sha"] == expected_sha
                assert ready["release"]["built_at"]
                caps = ready["capabilities"]
                assert caps["email_otp_ready"] and caps["web_session_ready"] and caps["phone_auth_mode"] == "DISABLED"
                assert caps["human_audio_available"] and caps["ai_voice_available"]
                assert caps["voice_endpoint_origin"] == "wss://rehearsal.invalid"
                assert caps["pickup_location_can_start_call"] and caps["maps_configured"]
            with urlopen(f"http://{address}/openapi.json", timeout=10) as response:
                schema = json.load(response)
                assert schema["info"]["version"] == reference["info"]["version"]
            for path in ("/bookings", "/internal/voice/booking-confirmations"):
                assert "201" in schema["paths"]["/api/v1" + path]["post"]["responses"]
            assert "delete" in schema["paths"]["/api/v1/auth/session"]
            for path, operations in reference["paths"].items():
                if path.startswith("/operator/"):
                    assert operations.keys() <= schema["paths"]["/api/v1" + path].keys()
            if web:
                compose("pull", "--policy", "missing", "web")
                compose("up", "-d", "--no-build", "--pull", "never", "--wait", "web")
                web_address = compose("port", "api", "80", capture=True).strip()
                assert web_address.startswith("127.0.0.1:")
                check_web(web_address, schema["info"]["version"], expected_sha)
                print("Frontend SHA, proxied OpenAPI, HTTPS session policy and WebSocket HTTP 101 passed.")
            print(f"PR53 upgrade OK: {PR53_SCHEMA} -> {migrations[-1].stem}, existing customer retained. "
                  f"API SHA {expected_sha}, OpenAPI {schema['info']['version']}, FULL voice and manual pickup. "
                  "Before API startup: 3,000 named national vehicles, 71 hubs, four service classes and four fares. "
                  "Repeated seed retained the 48 Hanoi fixture vehicles and the unavailable vehicle's details.")
        finally:
            compose("down", "--volumes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", help="Local release image tag or digest")
    parser.add_argument("--expected-sha", required=True, help="Commit SHA built into the API and web")
    parser.add_argument("--web", action="store_true", help="Also exercise the built frontend/dist through Nginx")
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{7,40}(-dirty)?", args.expected_sha):
        parser.error("--expected-sha must be a commit SHA with an optional -dirty suffix")
    rehearse(args.image, args.expected_sha, args.web)
