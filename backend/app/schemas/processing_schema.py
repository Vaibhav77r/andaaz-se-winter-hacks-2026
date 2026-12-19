"""Pydantic schemas for asynchronous processing jobs, status polling, and transcription."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

PROCESSING_STAGES: list[tuple[str, str]] = [
    ("uploading_media", "Uploading media"),
    ("extracting_audio", "Extracting audio"),
    ("transcribing_conversation", "Transcribing conversation"),
    ("analyzing_cooking_visuals", "Analyzing cooking visuals"),
    ("extracting_ingredients", "Extracting ingredients"),
    ("generating_recipe", "Generating recipe"),
    ("preparing_final_recipe", "Preparing final recipe"),
]


class StageStatusItem(BaseModel):
    """Progress details for an individual pipeline stage."""

    key: str
    label: str
    status: Literal["pending", "in_progress", "completed", "skipped", "failed"] = (
        "pending"
    )
    message: str | None = None
    updated_at: datetime | None = None


class ProcessStartResponse(BaseModel):
    """Response returned immediately when background processing begins."""

    job_id: str
    status: str
    current_stage: str
    mode: Literal["demo", "live"]
    message: str


class ProcessingStatusResponse(BaseModel):
    """Real backend processing job status polled by the UI."""

    job_id: str
    filename: str
    original_filename: str
    media_kind: Literal["video", "audio", "image"]
    recipe_title: str
    cook_name: str | None = None
    language: str
    mode: Literal["demo", "live"]
    status: Literal["uploaded", "processing", "completed", "failed"]
    current_stage: str
    progress_percent: int = Field(ge=0, le=100)
    status_message: str
    stages: list[StageStatusItem] = Field(default_factory=list)
    error_message: str | None = None
    recipe_id: str | None = None
    created_at: datetime
    updated_at: datetime


class TranscriptSegment(BaseModel):
    """Time-aligned transcript segment."""

    start_time: str | None = None
    end_time: str | None = None
    start_seconds: float | None = None
    end_seconds: float | None = None
    text: str
    cue_seconds: float | None = Field(default=None, ge=0)
    confidence: float | None = None


class TranscriptionResponse(BaseModel):
    """Transcript and metadata retrieved for a processing job."""

    job_id: str
    recipe_title: str
    language: str
    mode: Literal["demo", "live"]
    transcript: str
    segments: list[TranscriptSegment] = Field(default_factory=list)
    transcription_job_name: str | None = None
    warnings: list[str] = Field(default_factory=list)
