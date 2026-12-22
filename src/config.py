import warnings
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.gsm.voice_capabilities import voice_endpoint_origin

HANOI_PILOT_BOUNDS = (105.65, 20.85, 106.05, 21.23)
VIETNAM_BOUNDS = (102.0, 8.0, 118.0, 24.0)



def _http_loopback_origin(value: str) -> bool:
    try:
        origin = urlsplit(value)
        origin.port
    except ValueError:
        return False
    return (
        origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1", "::1"}
        and origin.username is None and origin.password is None
        and not origin.path and not origin.query and not origin.fragment
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    # App
    app_name: str = "AI20K Agent"
    app_env: Literal["development", "production", "test"] = "development"
    app_port: int = Field(default=8000, ge=1, le=65535)
    app_host: str = "0.0.0.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    vite_cloudinary_cloud_name: str = "kvl1ks7t"

    # LLM — cascade router: mỗi task type một model (bài học cost-management:
    # không đốt model mạnh cho việc classify). Judge PHẢI khác model generator
    # để tránh self-preference bias (bài học team 002 — eval judge riêng).
    openai_api_key: str = ""
    model_name: str = "gpt-4o"  # legacy alias cho model_generate
    model_classify: str = "gpt-4o-mini"  # cheap: classify / route / quyết định tool
    model_generate: str = "gpt-4o"  # strong: sinh câu trả lời cuối
    model_judge: str = "gpt-4o-mini"  # judge: khác model_generate mặc định
    llm_temperature: float = Field(default=0.7, ge=0.0, le=2.0)

    # Agent loop — escape hatch chống loop vô hạn (bài học team 011:
    # luôn phải có một đường tới END dù LLM cứ đòi gọi tool mãi)
    agent_max_iterations: int = Field(default=8, ge=1, le=50)

    # Database
    database_url: str = "postgresql://localhost:5432/gsm08"
    gsm_jwt_secret: SecretStr = SecretStr("")
    gsm_web_session_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    gsm_web_session_allow_http_loopback: bool = True
    gsm_web_session_customer_ttl_seconds: int = Field(default=604_800, ge=900, le=2_592_000)
    gsm_web_session_operator_ttl_seconds: int = Field(default=43_200, ge=900, le=604_800)
    gsm_phone_auth_mode: Literal["DISABLED", "EMULATOR", "FIREBASE"] = "DISABLED"
    gsm_production_sms_enabled: bool = False
    gsm_firebase_project_id: str = ""
    gsm_firebase_web_api_key: SecretStr = SecretStr("")
    gsm_auth_emulator_host: str = Field(default="127.0.0.1", pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,252}$")
    gsm_auth_emulator_port: int = Field(default=9099, ge=1, le=65535)
    gsm_emulator_otp_hourly_limit: int = Field(default=10, ge=1, le=120)
    gsm_sms_daily_limit: int = Field(default=0, ge=0, le=10)
    redis_url: SecretStr = SecretStr("")
    otp_hmac_secret: SecretStr = SecretStr("")
    smtp_host: str = ""
    smtp_port: int = Field(default=465, ge=1, le=65535)
    smtp_user: str = ""
    smtp_app_password: SecretStr = SecretStr("")
    smtp_from_name: str = "GSM-08"
    gsm_voice_ws_url: str = ""
    gsm_obs_enabled: bool = False
    gsm_obs_environment: Literal["pilot", "qa"] = "pilot"
    gsm_obs_otlp_endpoint: str = ""
    gsm_obs_spool_directory: str = "/var/lib/gsm08-observability"
    gsm_obs_qa_full_sample: bool = False
    gsm_obs_semantic_debug: bool = False
    gsm_obs_semantic_retention_hours: int = Field(default=24, ge=1, le=168)
    gsm_obs_gcp_project: str = Field(default="", pattern=r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$|^$")
    gsm_obs_sampling_rate: float = Field(default=0.1, ge=0, le=0.25)
    gsm_release_voice_mode: Literal["FULL", "HUMAN_ONLY", "OFF"] | None = None
    gsm_human_relay_qa: bool = False
    gsm_human_relay_enabled: bool = False
    gsm_voice_service_ips: str = "127.0.0.1,::1"
    gsm_voice_service_secret: SecretStr = SecretStr("")
    gsm_livekit_enabled: bool = False
    gsm_livekit_consent_qa: bool = False
    gsm_livekit_baseline_mode: Literal["", "legacy", "native", "barge", "barge-resume", "vietnote"] = ""
    gsm_livekit_baseline_wav: str = ""
    gsm_livekit_url: str = ""
    gsm_livekit_api_url: str = ""
    gsm_livekit_api_key: str = ""
    gsm_livekit_api_secret: SecretStr = SecretStr("")
    gsm_livekit_agent_name: str = "gsm-transport-qa"
    gsm_livekit_pipeline_qa: bool = False
    gsm_livekit_native_graph_qa: bool = False
    gsm_livekit_worker_token: SecretStr = SecretStr("")
    gsm_seed_customer_email: str = ""
    gsm_seed_customer_password: SecretStr = SecretStr("")
    gsm_seed_operator_email: str = ""
    gsm_seed_operator_password: SecretStr = SecretStr("")
    gsm_geocoder_url: str = ""
    gsm_router_url: str = ""
    gsm_manual_input_policy: Literal["VOICE_FIRST", "NONVOICE_PILOT"] = "VOICE_FIRST"
    gsm_service_region: str = "VIETNAM"
    gsm_service_bounds: tuple[float, float, float, float] = (105.65, 20.85, 106.05, 21.23)
    gsm_geocoder_country_codes: str = "vn"
    gsm_geocoder_token: SecretStr = SecretStr("")
    gsm_router_token: SecretStr = SecretStr("")
    gsm_provider_timeout_s: float = Field(default=5, gt=0, le=15)
    gsm_map_provider: Literal["VIETMAP", "NOMINATIM_OSRM"] = "VIETMAP"
    gsm_nlu_map_judge_provider: Literal["DEEPSEEK", "JEV"] = "DEEPSEEK"
    gsm_nlu_consent_provider: Literal["DEEPSEEK", "JEV"] = "DEEPSEEK"
    vietmap_api_key: SecretStr = SecretStr("")
    vietmap_autocomplete_cache_ttl_s: int = Field(default=0, ge=0, le=3600)
    vietmap_place_cache_ttl_s: int = Field(default=0, ge=0, le=3600)
    # Provider search results are purged from receipts/snapshots after this many seconds
    # (candidate sets themselves expire after 5 minutes). Interval 0 disables the in-app job.
    gsm_provider_result_retention_s: int = Field(default=3600, ge=600, le=86400)
    gsm_provider_result_purge_interval_s: int = Field(default=600, ge=0, le=86400)
    gsm_location_max_age_s: int = Field(default=120, ge=1, le=600)
    gsm_location_max_accuracy_m: float = Field(default=200, gt=0, le=1000)
    gsm_location_future_skew_s: int = Field(default=30, ge=0, le=120)
    gsm_enable_mock: bool = False

    @field_validator("gsm_map_provider", mode="before")
    @classmethod
    def migrate_map_provider(cls, value):
        if value == "GOOGLE":
            warnings.warn(
                "Old GSM_MAP_PROVIDER value; using VIETMAP. Update your .env.",
                stacklevel=2,
            )
            return "VIETMAP"
        return value

    @property
    def catalog_region(self) -> str:
        """Region used by the pilot catalog and QA tools."""
        return self.gsm_service_region

    @model_validator(mode="after")
    def retain_hanoi_pilot_bounds(self):
        if self.gsm_service_region == "HANOI" and "gsm_service_bounds" not in self.model_fields_set:
            self.gsm_service_bounds = HANOI_PILOT_BOUNDS
        return self

    @field_validator("gsm_service_bounds")
    @classmethod
    def validate_service_bounds(cls, value):
        west, south, east, north = value
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ValueError("Service bounds require west,south,east,north in increasing order")
        return value

    @model_validator(mode="after")
    def validate_livekit_baseline(self):
        if self.gsm_livekit_baseline_mode and (
            self.app_env != "test" or not self.gsm_livekit_enabled or not self.gsm_livekit_pipeline_qa
            or not self.gsm_livekit_baseline_wav
            or (self.gsm_livekit_consent_qa != (self.gsm_livekit_baseline_mode == "legacy")
                and not (self.gsm_livekit_native_graph_qa and self.gsm_livekit_baseline_mode == "vietnote"))
        ):
            raise ValueError("LiveKit baseline requires isolated test settings")
        if self.gsm_livekit_native_graph_qa and self.gsm_livekit_baseline_mode != "vietnote":
            raise ValueError("Native LiveKit graph QA requires the isolated VietNote baseline")
        return self

    @property
    def livekit_production_enabled(self) -> bool:
        return self.app_env == "production" and self.gsm_livekit_enabled

    @model_validator(mode="after")
    def validate_production_livekit(self):
        if not self.livekit_production_enabled:
            return self
        if (self.gsm_release_voice_mode != "FULL" or self.gsm_livekit_pipeline_qa
                or self.gsm_livekit_native_graph_qa or self.gsm_livekit_consent_qa or self.gsm_livekit_baseline_wav):
            raise ValueError("Production LiveKit requires FULL release voice without QA fixtures")
        worker_token = self.gsm_livekit_worker_token.get_secret_value()
        api_secret = self.gsm_livekit_api_secret.get_secret_value()
        if (len(worker_token) < 32 or worker_token in {api_secret, self.gsm_voice_service_secret.get_secret_value()}
                or not self.gsm_livekit_api_key or len(api_secret) < 32 or not self.gsm_livekit_agent_name.strip()):
            raise ValueError("Production LiveKit requires separate worker and SFU credentials")
        return self

    @model_validator(mode="after")
    def validate_release_voice(self):
        if self.gsm_release_voice_mode is None:
            return self
        if self.app_env != "production" or self.gsm_enable_mock or self.gsm_web_session_allow_http_loopback:
            raise ValueError("Release voice requires production, real calls and HTTPS browser sessions")
        if self.gsm_release_voice_mode == "OFF":
            return self
        endpoint = voice_endpoint_origin(self)
        if not endpoint or not endpoint.startswith("wss://"):
            raise ValueError("Release voice requires a WSS endpoint at /api/v1/voice-stream")
        origin = "https://" + endpoint.removeprefix("wss://")
        if self.cors_origins.strip() != origin or self.gsm_web_session_origins.strip() != origin:
            raise ValueError("Release voice requires the same HTTPS origin for the web, sessions and WSS")
        return self

    @model_validator(mode="after")
    def validate_human_relay_qa(self):
        if not self.gsm_human_relay_qa:
            return self
        if self.app_env == "production" or self.gsm_manual_input_policy != "NONVOICE_PILOT":
            raise ValueError("Human relay QA requires development/test with NONVOICE_PILOT")
        try:
            endpoint = urlsplit(self.gsm_voice_ws_url)
            endpoint.port
        except ValueError:
            raise ValueError("Invalid human relay QA WebSocket endpoint") from None
        if (not endpoint.hostname or endpoint.username is not None or endpoint.password is not None
                or endpoint.path != "/api/v1/voice-stream" or endpoint.query or endpoint.fragment
                or endpoint.scheme not in {"ws", "wss"}
                or (endpoint.scheme == "ws" and endpoint.hostname not in {"localhost", "127.0.0.1", "::1"})):
            raise ValueError("Human relay QA requires a loopback ws:// or secure wss:// voice endpoint")
        scheme = "https" if endpoint.scheme == "wss" else "http"
        origin = f"{scheme}://{endpoint.netloc}"
        cors = {item.strip() for item in self.cors_origins.split(",") if item.strip()}
        sessions = {item.strip() for item in self.gsm_web_session_origins.split(",") if item.strip()}
        if cors != {origin} or sessions != {origin} or (scheme == "http" and not self.gsm_web_session_allow_http_loopback):
            raise ValueError("Human relay QA requires the same single browser, session and WebSocket origin")
        return self

    @model_validator(mode="after")
    def validate_local_human_relay(self):
        if not self.gsm_human_relay_enabled:
            return self
        if self.app_env == "production" or self.gsm_manual_input_policy != "NONVOICE_PILOT":
            raise ValueError("Local human relay requires development/test with NONVOICE_PILOT")
        endpoint = voice_endpoint_origin(self)
        if not endpoint or not endpoint.startswith("ws://"):
            raise ValueError("Local human relay requires a loopback ws:// voice endpoint")
        origin = "http://" + endpoint.removeprefix("ws://")
        cors = {item.strip() for item in self.cors_origins.split(",") if item.strip()}
        sessions = {item.strip() for item in self.gsm_web_session_origins.split(",") if item.strip()}
        if (origin not in cors or origin not in sessions or not self.gsm_web_session_allow_http_loopback
                or not all(_http_loopback_origin(value) for value in cors | sessions)):
            raise ValueError("Local human relay requires the endpoint origin in both loopback origin allowlists")
        return self

    # Vector Store
    chroma_persist_dir: str = "./data/chroma"


@lru_cache
def get_settings() -> Settings:
    return Settings()
