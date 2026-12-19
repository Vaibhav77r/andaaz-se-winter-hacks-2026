"""Recipe database model."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class Recipe(Base):
    """Stores preserved structured recipes, transcripts, and AI provenance metadata."""

    __tablename__ = "recipes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    cook_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    language: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    cuisine: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    category: Mapped[str | None] = mapped_column(String(80), nullable=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    prep_time: Mapped[str | None] = mapped_column(String(80), nullable=True)
    cook_time: Mapped[str | None] = mapped_column(String(80), nullable=True)
    servings: Mapped[str | None] = mapped_column(String(80), nullable=True)

    media_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    media_key: Mapped[str | None] = mapped_column(String(500), nullable=True)
    cover_image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)

    transcript: Mapped[str] = mapped_column(Text, nullable=False, default="")
    translation: Mapped[str | None] = mapped_column(Text, nullable=True)

    ingredients_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    instructions_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    visual_cues_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    family_tips_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    uncertainties_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    warnings_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    confidence_summary_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")

    source_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="demo")
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_approved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    share_token: Mapped[str | None] = mapped_column(String(120), unique=True, nullable=True, index=True)

    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id"), nullable=True)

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
