"""CookingEvent database model for synchronized audio-visual cooking moments."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class CookingEvent(Base):
    """Stores a single synchronized speech + visual cooking event linked to a recipe."""

    __tablename__ = "cooking_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recipe_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("recipes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    event_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    timestamp: Mapped[str | None] = mapped_column(String(40), nullable=True)
    timestamp_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    translated_transcript: Mapped[str | None] = mapped_column(Text, nullable=True)
    detected_action: Mapped[str | None] = mapped_column(String(255), nullable=True)
    gesture_type: Mapped[str | None] = mapped_column(String(80), nullable=True)
    ingredient: Mapped[str | None] = mapped_column(String(180), nullable=True)
    quantity_description: Mapped[str | None] = mapped_column(String(160), nullable=True)
    visual_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    frame_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    cooking_stage: Mapped[str | None] = mapped_column(String(120), nullable=True)
    visual_cue: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_interpretation: Mapped[str | None] = mapped_column(Text, nullable=True)

    confidence: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="both")
    verification_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="needs_confirmation"
    )
    visibility: Mapped[str] = mapped_column(String(30), nullable=False, default="uncertain")
    uncertainty: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
