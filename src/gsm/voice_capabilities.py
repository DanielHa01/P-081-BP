"""Runtime voice capabilities shared by readiness and web invitation policy."""

from urllib.parse import urlsplit


def voice_runtime_mode(settings):
    """Choose the audio host independently of the customer's right to type a route."""
    if settings.gsm_release_voice_mode is not None:
        return settings.gsm_release_voice_mode
    if settings.gsm_manual_input_policy == "VOICE_FIRST":
        return "FULL"
    if settings.gsm_human_relay_qa or settings.gsm_human_relay_enabled:
        return "HUMAN_ONLY"
    return "OFF"


def voice_endpoint_origin(settings):
    try:
        endpoint = urlsplit(settings.gsm_voice_ws_url)
        port = endpoint.port
    except ValueError:
        return None
    if (not endpoint.hostname or endpoint.username is not None or endpoint.password is not None
            or endpoint.query or endpoint.fragment or endpoint.path != "/api/v1/voice-stream"):
        return None
    if endpoint.scheme != "wss" and not (
        endpoint.scheme == "ws" and settings.app_env != "production"
        and endpoint.hostname in {"localhost", "127.0.0.1", "::1"}
    ):
        return None
    hostname = f"[{endpoint.hostname}]" if ":" in endpoint.hostname else endpoint.hostname
    default = 443 if endpoint.scheme == "wss" else 80
    return f"{endpoint.scheme}://{hostname}" + (f":{port}" if port is not None and port != default else "")


def voice_capabilities(app, settings):
    origin = voice_endpoint_origin(settings)
    host = getattr(app.state, "voice_host", None)
    human = host is not None and origin is not None
    ai = human and not host.human_only
    capabilities = {
        "human_audio_available": human,
        "ai_voice_available": ai,
        "voice_endpoint_origin": origin if human else None,
    }
    if ai and settings.livekit_production_enabled:
        capabilities["ai_voice_transport"] = "LIVEKIT"
    return capabilities
