"""Pydantic schemas for media uploads."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class UploadResponse(BaseModel):
    """Response returned after successful upload validation and storage."""

    job_id: str
    filename: str
    original_filename: str
    media_kind: Literal["video", "audio", "image"]
    file_size_bytes: int
    recipe_title: str
    cook_name: str | None = None
    language: str
    cuisine: str | None = None
    description: str | None = None
    mode: Literal["demo", "live"]
    status: str
    current_stage: str
    created_at: datetime


class SupportedFormatsInfo(BaseModel):
    """Metadata describing supported media extensions, max file size, and languages."""

    allowed_extensions: list[str] = Field(default_factory=list)
    max_upload_size_mb: int
    supported_languages: list[dict[str, str]] = Field(default_factory=list)
