"""Check browser sessions, SMTP and production voice setup without sending mail or audio."""

import argparse
import base64
import hashlib
import secrets
import smtplib
from urllib.parse import urlsplit

import httpx

from src.config import get_settings
from src.gsm.contract import CONTRACT
from src.gsm.otp_mail import verified_transport
from src.gsm.web_session import HEADER


def voice_providers():
    """Check the release container's credentials without running inference."""
    try:
        from src.services.voice_booking.google import GoogleVoiceSettings, create_google_client
        from src.services.voice_booking.support import setting

        if not setting("DEEPSEEK_API_KEY"):
            print("DeepSeek: missing server key")
            return False
        settings = GoogleVoiceSettings.from_env(setting)
        for service in ("stt", "tts"):
            client, _ = create_google_client(service, settings)
            client.transport.close()
    except Exception as error:
        # SDK exceptions may include host paths or credential details.
        print(f"AI voice configuration: FAIL ({type(error).__name__})")
        return False
    print("AI voice configuration: DeepSeek key present, Google STT/TTS clients initialized using ADC")
    return True


def smtp_auth():
    config = get_settings()
    if not config.smtp_host or not config.smtp_user or not config.smtp_app_password.get_secret_value():
        print("SMTP TLS/AUTH: BLOCKED (settings missing)")
        return False
    try:
        with verified_transport(config) as connection:
            print("SMTP TLS: PASS")
            status, _ = connection.login(config.smtp_user, config.smtp_app_password.get_secret_value())
    except smtplib.SMTPResponseException as error:
        print(f"SMTP TLS/AUTH: FAIL (SMTP {error.smtp_code})")
        return False
    except (OSError, smtplib.SMTPException) as error:
        print(f"SMTP TLS/AUTH: FAIL ({type(error).__name__})")
        return False
    print(f"SMTP AUTH: {'PASS' if status == 235 else 'FAIL'} (SMTP {status})")
    return status == 235


def release_capabilities(capabilities, origin, mode):
    """Check advertised production features before the two-device acceptance call."""
    audio = mode != "OFF"
    expected = {
        "human_audio_available": audio,
        "ai_voice_available": mode == "FULL",
        "voice_endpoint_origin": "wss://" + urlsplit(origin).netloc if audio else None,
        "pickup_location_can_start_call": True,
        "maps_configured": True,
    }
    missing = [key for key, value in expected.items() if key not in capabilities or capabilities[key] != value]
    print(f"Release {mode}: " + ("unexpected " + ", ".join(missing) if missing else "PASS"))
    return not missing


def websocket_upgrade(browser, origin):
    """Verify the public proxy upgrade without requesting a ticket or sending audio."""
    key = base64.b64encode(secrets.token_bytes(16)).decode("ascii")
    accept = hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode("ascii")).digest()
    with browser.stream("GET", "/api/v1/voice-stream", headers={
        "Origin": origin, "Upgrade": "websocket", "Connection": "Upgrade",
        "Sec-WebSocket-Version": "13", "Sec-WebSocket-Key": key,
    }) as response:
        print(f"Public WSS upgrade: HTTP {response.status_code}")
        return (response.status_code == 101
                and response.headers.get("sec-websocket-accept") == base64.b64encode(accept).decode("ascii"))


def https_boundary(origin, voice_mode=None):
    try:
        url = urlsplit(origin)
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.path or url.query or url.fragment:
            print("HTTPS: BLOCKED (supply an exact HTTPS origin)")
            return False
        with httpx.Client(base_url=origin, timeout=8, follow_redirects=False) as browser:
            ready = browser.get("/ready")
            schema = browser.get("/openapi.json")
            allowed = browser.post("/api/v1/auth/session", headers={HEADER: "1", "Origin": origin})
            denied = browser.post("/api/v1/auth/session", headers={HEADER: "1"})
            capabilities = ready.json().get("capabilities", {})
            version = schema.json().get("info", {}).get("version")
            expected = CONTRACT["info"]["version"]
            print(f"HTTPS /ready: {ready.status_code}; OpenAPI {expected if version == expected else 'unexpected'}")
            print(f"HTTPS restore without cookie: {allowed.status_code}; without Origin: {denied.status_code}")
            print(f"SMS disabled: {'YES' if capabilities.get('phone_auth_mode') == 'DISABLED' else 'NO'}")
            release_ok = voice_mode is None or release_capabilities(capabilities, origin, voice_mode)
            if release_ok and voice_mode in ("FULL", "HUMAN_ONLY") and version == expected:
                release_ok = websocket_upgrade(browser, origin)
            return (ready.status_code == 200 and schema.status_code == 200 and version == expected
                    and allowed.status_code == 401 and denied.status_code == 403
                    and release_ok
                    and capabilities.get("email_otp_ready") is True
                    and capabilities.get("web_session_ready") is True
                    and capabilities.get("phone_auth_mode") == "DISABLED")
    except (httpx.HTTPError, ValueError, AttributeError) as error:
        print(f"HTTPS: FAIL ({type(error).__name__})")
        return False


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smtp-auth", action="store_true")
    parser.add_argument("--voice-providers", action="store_true")
    parser.add_argument("--pilot-origin")
    parser.add_argument("--voice-mode", choices=("FULL", "HUMAN_ONLY", "OFF"))
    options = parser.parse_args()
    if not (options.smtp_auth or options.pilot_origin or options.voice_providers):
        parser.error("select --smtp-auth, --voice-providers or --pilot-origin")
    if options.voice_mode and not options.pilot_origin:
        parser.error("--voice-mode requires --pilot-origin")
    results = []
    if options.voice_providers:
        results.append(voice_providers())
    if options.smtp_auth:
        results.append(smtp_auth())
    if options.pilot_origin:
        results.append(https_boundary(options.pilot_origin, options.voice_mode))
    raise SystemExit(0 if all(results) else 1)
