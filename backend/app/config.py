"""Application configuration.

Reads environment variables (and backend/.env in development). Optional
services (Supabase, AI, voice) are validated at the point of use so the
service can start and serve /health even when a provider is not configured.
"""
from __future__ import annotations

from functools import lru_cache
from typing import List

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        protected_namespaces=("settings_",),
    )

    # --- Environment ---
    app_env: str = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENV", "ENV"),
    )
    host: str = Field(default="0.0.0.0", alias="HOST")
    port: int = Field(default=8000, alias="PORT")
    cors_origins: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")
    request_timeout_seconds: int = Field(default=30, alias="REQUEST_TIMEOUT_SECONDS")

    # --- Auth (required unless running health check only) ---
    jwt_secret: str = Field(alias="JWT_SECRET")
    jwt_access_minutes: int = Field(default=43200, alias="JWT_ACCESS_MINUTES")
    jwt_refresh_days: int = Field(default=180, alias="JWT_REFRESH_DAYS")
    otp_provider: str = Field(default="none", alias="OTP_PROVIDER")  # none|twilio|supabase

    # --- Supabase (server-side only) ---
    supabase_url: str = Field(default="", alias="SUPABASE_URL")
    supabase_secret_key: str = Field(
        default="",
        validation_alias=AliasChoices(
            "SUPABASE_SECRET_KEY", "SUPABASE_SERVICE_ROLE_KEY", "SUPABASE_KEY"
        ),
    )
    supabase_publishable_key: str = Field(
        default="",
        validation_alias=AliasChoices("SUPABASE_PUBLISHABLE_KEY", "SUPABASE_ANON_KEY"),
    )
    supabase_jwks_url: str = Field(default="", alias="SUPABASE_JWKS_URL")

    # --- AI services (optional depending on feature) ---
    sarvam_api_key: str = Field(default="", alias="SARVAM_API_KEY")
    llm_provider: str = Field(default="gemini", alias="LLM_PROVIDER")  # gemini|sarvam
    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")
    gemini_model: str = Field(default="gemini-flash-lite-latest", alias="GEMINI_MODEL")
    hf_token: str = Field(default="", alias="HF_TOKEN")
    enable_hf_classifier: bool = Field(default=True, alias="ENABLE_HF_CLASSIFIER")
    hf_potato_model_id: str = Field(
        default="ixrbhii/potato-disease-convnext",
        alias="HF_POTATO_MODEL_ID",
    )
    hf_potato_model_revision: str = Field(
        default="c14b0e9b3410078e16d9df8a001e8d5caad90f06",
        alias="HF_POTATO_MODEL_REVISION",
    )
    hf_local_model_dir: str = Field(default="", alias="HF_LOCAL_MODEL_DIR")
    hf_cache_dir: str = Field(default="", alias="HF_CACHE_DIR")
    hf_offline_only: bool = Field(default=False, alias="HF_OFFLINE_ONLY")
    disease_confidence_threshold: float = Field(default=0.45, alias="DISEASE_CONFIDENCE_THRESHOLD")
    disease_max_upload_mb: int = Field(default=10, alias="DISEASE_MAX_UPLOAD_MB")
    disease_min_width_px: int = Field(default=128, alias="DISEASE_MIN_WIDTH_PX")
    disease_min_height_px: int = Field(default=128, alias="DISEASE_MIN_HEIGHT_PX")
    disease_blur_threshold: float = Field(default=60.0, alias="DISEASE_BLUR_THRESHOLD")
    disease_dark_mean: float = Field(default=35.0, alias="DISEASE_DARK_MEAN")
    disease_bright_mean: float = Field(default=225.0, alias="DISEASE_BRIGHT_MEAN")
    disease_inference_timeout_s: float = Field(default=15.0, alias="DISEASE_INFERENCE_TIMEOUT_S")
    disease_max_concurrency: int = Field(default=2, alias="DISEASE_MAX_CONCURRENCY")

    # --- Data / models ---
    data_gov_api_key: str = Field(default="", alias="DATA_GOV_API_KEY")
    sachet_rss_url: str = Field(
        default="https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml",
        alias="SACHET_RSS_URL",
    )
    sachet_api_key: str = Field(default="", alias="SACHET_API_KEY")
    sachet_cache_ttl_minutes: int = Field(default=60, alias="SACHET_CACHE_TTL_MINUTES")
    heavy_rain_threshold_mm: float = Field(default=30.0, alias="HEAVY_RAIN_THRESHOLD_MM")
    model_bucket: str = Field(default="models", alias="MODEL_BUCKET")
    active_model_name: str = Field(default="yolo11n_blight_v1", alias="ACTIVE_MODEL_NAME")
    cron_secret: str = Field(default="", alias="CRON_SECRET")
    memory_retention_days: int = Field(default=180, alias="MEMORY_RETENTION_DAYS")
    max_upload_mb: int = Field(default=25, alias="MAX_UPLOAD_MB")

    # --- Pipeline thresholds (STARTING VALUES - calibrate on real aerial images) ---
    blur_laplacian_threshold: float = 120.0  # below this = blurry
    exposure_dark_mean: float = 35.0         # mean pixel below = too dark
    exposure_bright_mean: float = 220.0      # mean pixel above = too bright
    exg_plant_threshold: float = 20.0        # ExG above this = plant pixel (0-255 scale)
    zone_size_m: float = 7.5                 # target zone grid size in meters (5-10m)
    anomaly_z_exg_weight: float = 0.4
    anomaly_z_vari_weight: float = 0.3
    anomaly_yellow_weight: float = 0.15
    anomaly_brown_weight: float = 0.15
    change_worsen_threshold: float = 0.15    # relative worsening to flag
    yolo_confidence: float = 0.5
    yolo_nms_iou: float = 0.5
    yolo_tile_size: int = 640
    yolo_tile_overlap: float = 0.2
    dbscan_eps_m: float = 15.0
    dbscan_min_samples: int = 3
    evidence_escalate: float = 0.70
    evidence_review: float = 0.40
    # Fusion weights (STARTING VALUES, UNVALIDATED - shown to user)
    fusion_w_anomaly: float = 0.25
    fusion_w_change: float = 0.20
    fusion_w_weather: float = 0.15
    fusion_w_stage: float = 0.15
    fusion_w_neighbour: float = 0.15
    fusion_w_recency: float = 0.10

    @field_validator("jwt_secret")
    @classmethod
    def jwt_secret_min_length(cls, v: str) -> str:
        if len(v) < 32:
            raise ValueError("JWT_SECRET must be at least 32 characters")
        return v

    @field_validator("otp_provider")
    @classmethod
    def otp_provider_valid(cls, v: str) -> str:
        allowed = {"none", "twilio", "supabase"}
        if v not in allowed:
            raise ValueError(f"OTP_PROVIDER must be one of {sorted(allowed)}")
        return v

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def env(self) -> str:
        return self.app_env

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def supabase_configured(self) -> bool:
        url = (self.supabase_url or "").strip()
        key = (self.supabase_secret_key or "").strip()
        if not url or not key:
            return False
        bad = ("placeholder", "your-project", "replace-with-real", "example.supabase.co")
        return not any(b in url.lower() for b in bad) and not any(
            b in key.lower() for b in ("placeholder", "replace-with-real", "your-service-role-key")
        )

    @property
    def llm_configured(self) -> bool:
        if self.llm_provider == "sarvam":
            return bool(self.sarvam_api_key.strip())
        return bool(self.google_api_key.strip())

    @property
    def sarvam_configured(self) -> bool:
        return bool(self.sarvam_api_key.strip())


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
