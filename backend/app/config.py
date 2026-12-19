"""Centralized configuration for Andaaz Se backend."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Andaaz Se API"
    app_env: str = "development"
    ec2_hosted: bool = False
    debug: bool = False
    app_mode: Literal["demo", "live"] = "demo"

    api_host: str = "127.0.0.1"
    api_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'andaaz_se.db').as_posix()}"

    max_upload_size_mb: int = 200
    allowed_extensions: str = "mp4,mov,webm,mp3,wav,m4a,jpg,jpeg,png"
    frame_sample_interval_seconds: int = 10
    max_sampled_frames: int = Field(default=18, ge=1, le=20)
    use_bedrock_vision: bool = False

    local_storage_dir: str = str(BACKEND_ROOT / "storage")
    temp_processing_dir: str = str(BACKEND_ROOT / "tmp")
    demo_fixtures_dir: str = str(BACKEND_ROOT / "demo_fixtures")

    rate_limit_requests_per_minute: int = 120

    # AWS configuration (used in live mode)
    aws_region: str = "us-east-1"
    s3_bucket_name: str = ""
    s3_presigned_url_expiry_seconds: int = 900
    transcribe_output_bucket: str = ""
    transcribe_poll_interval_seconds: int = 3
    transcribe_timeout_seconds: int = 300

    ai_provider: str = "bedrock"
    bedrock_model_id: str = ""
    bedrock_vision_model_id: str = ""
    bedrock_timeout_seconds: int = 60
    bedrock_max_tokens: int = 2048

    @field_validator("app_mode", mode="before")
    @classmethod
    def normalize_mode(cls, value: str) -> str:
        if isinstance(value, str):
            normalized = value.strip().lower()
            if normalized in {"demo", "live"}:
                return normalized
        raise ValueError("APP_MODE must be either 'demo' or 'live'")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def allowed_extension_set(self) -> set[str]:
        return {
            ext.strip().lower().lstrip(".")
            for ext in self.allowed_extensions.split(",")
            if ext.strip()
        }

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def is_live_mode(self) -> bool:
        return self.app_mode == "live"

    @property
    def storage_path(self) -> Path:
        path = Path(self.local_storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def temp_path(self) -> Path:
        path = Path(self.temp_processing_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def has_aws_credentials(self) -> bool:
        """Check whether AWS credentials appear configured without exposing values."""
        if os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SECRET_ACCESS_KEY"):
            return True
        if os.environ.get("AWS_PROFILE") or os.environ.get("AWS_WEB_IDENTITY_TOKEN_FILE"):
            return True
        if os.environ.get("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI"):
            return True
        aws_creds = Path.home() / ".aws" / "credentials"
        return aws_creds.exists() and aws_creds.stat().st_size > 0


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
