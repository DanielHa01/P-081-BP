import asyncio
import os
import re
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg import Error as DatabaseError

from src.api.routes import router
from src.config import get_settings
from src.gsm import email_otp, phone_auth, web_session
from src.gsm.api import router as gsm_router
from src.gsm.contract import CONTRACT
from src.gsm.db import check_readiness
from src.gsm.livekit_api import qa_router as livekit_qa_router
from src.gsm.livekit_api import read_worker_state
from src.gsm.livekit_api import router as livekit_router
from src.gsm.livekit_authority import AuthorityReader
from src.gsm.livekit_media import configured as configure_livekit
from src.gsm.livekit_sessions import run_periodically as reconcile_voice_sessions
from src.gsm.native_release import validate_api as validate_native_api
from src.gsm.native_release import worker_ready as native_worker_ready
from src.gsm.openapi import install_openapi
from src.gsm.retention import run_periodically
from src.gsm.voice_capabilities import voice_capabilities, voice_runtime_mode
from src.observability import runtime as observability

API_PREFIX = "/api/v1"


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    print(f"Starting {settings.app_name} in {settings.app_env} mode")
    host = app.state.voice_host = None
    app.state.rtc_pipeline_calls = {}
    app.state.rtc_native_calls = {}
    app.state.rtc_authority = AuthorityReader(read_worker_state)
    warmups = ()
    runtime = voice_runtime_mode(settings)
    app.state.native_release = None
    if settings.livekit_production_enabled:
        app.state.native_release = validate_native_api(settings)
        configure_livekit()
        await app.state.rtc_authority.prepare()
    if settings.gsm_livekit_native_graph_qa:
        from src.services.voice_booking.host import configured_host

        await app.state.rtc_authority.prepare()
        host = app.state.voice_host = configured_host(settings)
    elif settings.app_env == "test" and settings.gsm_livekit_baseline_mode:
        # Isolated WAV comparison must not construct or warm any speech providers.
        pass
    elif runtime == "HUMAN_ONLY":
        from src.services.voice_booking.host import GsmVoiceStore, VoiceHost

        origins = {item.strip() for item in settings.cors_origins.split(",") if item.strip()}
        host = app.state.voice_host = VoiceHost(GsmVoiceStore(), None, None, None, origins=origins, human_only=True)
    elif runtime == "FULL" and settings.gsm_voice_ws_url:
        from src.services.voice_booking.host import configured_host

        host = app.state.voice_host = configured_host(settings)
        warmups = tuple(asyncio.create_task(warmup) for warmup in (
            host.stt.warmup(), host.tts.warmup(), host.prepare_capture(),
        ))
    purge = asyncio.create_task(run_periodically())  # Expire temporary address results.
    cleanup = None
    if settings.livekit_production_enabled or (settings.app_env in {"development", "test"} and settings.gsm_livekit_api_url):
        cleanup = asyncio.create_task(reconcile_voice_sessions())
    try:
        with observability.lifespan(settings):
            yield
    finally:
        purge.cancel()
        if cleanup is not None:
            cleanup.cancel()
            with suppress(asyncio.CancelledError):
                await cleanup
        try:
            with suppress(asyncio.CancelledError):
                await purge
        finally:
            try:
                if host is not None:
                    try:
                        await asyncio.gather(*warmups, return_exceptions=True)
                    finally:
                        host.close()
            finally:
                await app.state.rtc_authority.close()
                app.state.voice_host = None
                print("Shutting down...")


app = FastAPI(
    title="GSM-08 · Tổng đài đặt xe",
    description=(
        "Mở **Auth → requestPhoneOtp** và gửi mã nhận được cùng challenge_id vào **verifyPhoneOtp**. "
        "Tài khoản seed ở development cũng dùng được endpoint login cũ. Điền access_token vào "
        "**Authorize → BearerAuth**. Khách tạo call, chốt hai địa chỉ, lấy quote, chọn phương án "
        "và ghi nhận đã trình bày trước khi đồng ý đặt. Hãy thay ID, revision, timestamp và hash "
        "minh họa bằng giá trị hiện hành. Mỗi lệnh thay đổi dùng một UUID ổn định theo header được khai báo. "
        "Khi đặt xe, key bằng confirmation_request_id.\n\n"
        "NONVOICE_PILOT cho phép nhập tay. Cước PROJECT_DEMO tính ở backend, điều phối SIMULATED. "
        "Internal voice dành cho dịch vụ tin cậy. Giữ service token ở máy chủ."
    ),
    version=CONTRACT["info"]["version"],
    openapi_tags=[
        {"name": "Auth", "description": "Đăng nhập và kiểm tra danh tính."},
        {"name": "Voice", "description": "Phiên gọi, sự kiện, điểm đón và điểm đến."},
        {"name": "Booking", "description": "Báo giá, xác nhận, đặt xe và lịch sử."},
        {"name": "Reliability", "description": "Đối soát khi mất phản hồi."},
        {"name": "HITL", "description": "Chuyển ca, hàng chờ và hỗ trợ của tổng đài viên."},
        {"name": "Internal voice", "description": "Chỉ dùng giữa các dịch vụ có quyền."},
    ],
    swagger_ui_parameters={
        "filter": True,
        "docExpansion": "none",
        "defaultModelsExpandDepth": -1,
        "syntaxHighlight": False,
    },
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Retry-After", "X-GSM-Request-Time"],
)

if settings.app_env != "production":
    app.include_router(router, prefix=API_PREFIX, tags=["Agent development"])
    app.include_router(livekit_qa_router, prefix=API_PREFIX)
if settings.app_env != "production" or settings.livekit_production_enabled:
    app.include_router(livekit_router, prefix=API_PREFIX)
app.include_router(gsm_router, prefix=API_PREFIX)
install_openapi(app, API_PREFIX)


@app.websocket(f"{API_PREFIX}/voice-stream")
async def voice_stream(websocket: WebSocket):
    host = getattr(websocket.app.state, "voice_host", None)
    if host is None:
        await websocket.close(code=1013)
        return
    await host.handle(websocket)


@app.get("/health", tags=["Vận hành"], summary="Kiểm tra tiến trình FastAPI")
async def health():
    return {"status": "ok", "env": settings.app_env}


@app.get(
    "/ready",
    tags=["Vận hành"],
    summary="Kiểm tra PostgreSQL, migration và cấu hình provider",
    responses={503: {"description": "PostgreSQL, migration, web session hoặc email OTP chưa sẵn sàng."}},
)
def ready(request: Request = None):
    config = get_settings()
    try:
        check_readiness()
    except (DatabaseError, ValueError):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    vietmap = bool(config.vietmap_api_key.get_secret_value())
    configured = vietmap if config.gsm_map_provider == "VIETMAP" else bool(
        config.gsm_geocoder_url and config.gsm_router_url
    )
    email_ready = email_otp.available(config)
    web_ready = web_session.ready(config)
    auth_unavailable = ((not email_ready and (config.app_env == "production" or email_otp.configured(config)))
                        or (config.app_env == "production" and not web_ready))
    application = request.app if request is not None else app
    voice = voice_capabilities(application, config)
    if config.livekit_production_enabled:
        expected = getattr(application.state, "native_release", None)
        if not (expected and voice.get("ai_voice_transport") == "LIVEKIT" and native_worker_ready(expected)):
            voice.pop("ai_voice_transport", None)
            voice["ai_voice_available"] = False
    payload = {
        "status": "unavailable" if auth_unavailable else "ready",
        "capabilities": {
            "map_provider": config.gsm_map_provider,
            "maps_configured": configured,
            "vietmap_configured": vietmap,
            "voice_configured": voice["ai_voice_available"],
            "human_relay_qa": config.gsm_human_relay_qa,
            **voice,
            "phone_auth_mode": phone_auth.effective_mode(config),
            "email_otp_ready": email_ready,
            "web_session_ready": web_ready,
            "pickup_location_can_start_call": config.gsm_manual_input_policy == "NONVOICE_PILOT" or (
                config.gsm_manual_input_policy == "VOICE_FIRST" and bool(config.gsm_voice_ws_url)
                and config.gsm_map_provider == "VIETMAP" and vietmap
            ),
            "pickup_location": {
                "max_age_s": config.gsm_location_max_age_s,
                "max_accuracy_m": config.gsm_location_max_accuracy_m,
                "future_skew_s": config.gsm_location_future_skew_s,
            },
        },
        "release": release_info(),
    }
    return JSONResponse(payload, status_code=503) if auth_unavailable else payload


_RELEASE_SHA = re.compile(r"[0-9a-f]{7,40}(-dirty)?")
_RELEASE_TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def release_info():
    """Commit and build time baked into the image, so a deployment can be traced to source.

    A "-dirty" suffix means the image was built from a working tree with uncommitted changes.
    """
    sha = os.environ.get("GSM_RELEASE_SHA", "").strip().lower()
    built_at = os.environ.get("GSM_RELEASE_BUILT_AT", "").strip()
    return {"sha": sha if _RELEASE_SHA.fullmatch(sha) else "unknown",
            "built_at": built_at if _RELEASE_TIME.fullmatch(built_at) else None}
