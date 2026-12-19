"""FamilyMemory database model preserving generational stories, techniques, and traditions."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class FamilyMemory(Base):
    """Stores cultural heritage, stories, and personal cooking memories for a recipe."""

    __tablename__ = "family_memories"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    recipe_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("recipes.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    cook_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    story_title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    family_story: Mapped[str | None] = mapped_column(Text, nullable=True)
    regional_tradition: Mapped[str | None] = mapped_column(String(200), nullable=True)

    special_techniques_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    secret_ingredients_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    personal_tips_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    audio_snippets_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    video_moments_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")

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
