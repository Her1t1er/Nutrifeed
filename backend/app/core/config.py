"""Application settings, loaded from environment variables (and an optional .env file)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # --- General -----------------------------------------------------------
    app_name: str = "NutriFeed API"
    environment: Literal["development", "test", "production"] = "development"
    api_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # --- Security ----------------------------------------------------------
    secret_key: str = Field(default="change-me-development-only-secret-key-0000", min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14
    password_reset_expire_minutes: int = 30
    image_url_expire_minutes: int = 10
    cors_origins: str = "http://localhost:5173"
    # Requests per window (seconds) for sensitive endpoints, per client IP.
    rate_limit_auth: str = "10/60"
    rate_limit_upload: str = "30/60"
    rate_limit_enabled: bool = True

    # --- Database ----------------------------------------------------------
    database_url: str = "postgresql+psycopg://nutrifeed:nutrifeed@localhost:5432/nutrifeed"
    database_echo: bool = False

    # --- Storage -----------------------------------------------------------
    storage_backend: Literal["local", "s3"] = "local"
    storage_dir: Path = BACKEND_DIR / "uploads"
    s3_bucket: str | None = None
    s3_region: str | None = None
    s3_endpoint_url: str | None = None
    s3_prefix: str = "nutrifeed/"

    # --- Image upload ------------------------------------------------------
    max_upload_mb: float = 10.0
    min_image_dimension: int = 64
    max_image_pixels: int = 40_000_000
    stored_image_max_dimension: int = 1600
    # 0 = keep meal photos until the user deletes them.
    meal_image_retention_days: int = 0

    # --- AI ----------------------------------------------------------------
    model_dir: Path = BACKEND_DIR / "models"
    ai_top_k: int = 3
    # Development/test only: use a clearly labelled mock recognizer when no trained model is deployed.
    ai_allow_mock: bool = True

    # Criteria a newly evaluated model must meet before it can be deployed.
    # Kept low on purpose for the first pilot models: every suggestion is confirmed by the user anyway.
    model_deploy_min_top1_accuracy: float = 0.50
    model_deploy_min_top3_accuracy: float = 0.0  # 0 = not required
    model_deploy_max_regression: float = 0.0

    # --- Dataset preparation ----------------------------------------------
    dataset_min_dimension: int = 128
    dataset_min_brightness: float = 15.0
    dataset_max_brightness: float = 240.0
    dataset_min_sharpness: float = 20.0
    dataset_near_duplicate_distance: int = 6
    dataset_split_validation: float = 0.15
    dataset_split_test: float = 0.15

    # --- Background jobs ---------------------------------------------------
    # Leave empty to run background tasks in-process (development).
    celery_broker_url: str | None = None
    celery_result_backend: str | None = None

    # --- E-mail (password reset) ------------------------------------------
    email_backend: Literal["console", "smtp"] = "console"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from: str = "NutriFeed <no-reply@nutrifeed.local>"
    frontend_url: str = "http://localhost:5173"

    # ----------------------------------------------------------------------
    @field_validator("database_url", mode="after")
    @classmethod
    def _psycopg_driver(cls, v: str) -> str:
        """Hosted databases (Neon, Supabase, Render...) give ``postgres://`` URLs; use the installed psycopg 3 driver."""
        for prefix in ("postgres://", "postgresql://"):
            if v.startswith(prefix):
                return "postgresql+psycopg://" + v[len(prefix):]
        return v

    @field_validator("storage_dir", "model_dir", mode="after")
    @classmethod
    def _absolute(cls, v: Path) -> Path:
        return v if v.is_absolute() else (BACKEND_DIR / v).resolve()

    @model_validator(mode="after")
    def _production_checks(self) -> "Settings":
        if self.environment == "production":
            if self.secret_key.startswith("change-me"):
                raise ValueError("SECRET_KEY must be set to a strong random value in production")
            if self.ai_allow_mock:
                raise ValueError("AI_ALLOW_MOCK must be false in production")
            if "*" in self.cors_origin_list:
                raise ValueError("CORS_ORIGINS must list explicit origins in production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return int(self.max_upload_mb * 1024 * 1024)


@lru_cache
def get_settings() -> Settings:
    return Settings()
