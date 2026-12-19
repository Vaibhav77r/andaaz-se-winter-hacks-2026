"""Visual cooking-stage and gesture analysis service for sampled video frames and uploaded images."""

from __future__ import annotations

import logging
from pathlib import Path

from app.config import Settings
from app.schemas.recipe_schema import VisualCueSchema
from app.services.ai_provider import (
    AIProvider,
    AIProviderError,
    FrameObservationInput,
    get_ai_provider,
)

logger = logging.getLogger(__name__)


class VisionService:
    """Analyzes sampled video frames or standalone photos using the configured multimodal AI provider."""

    def __init__(self, settings: Settings, provider: AIProvider | None = None) -> None:
        self.settings = settings
        self.provider = provider or get_ai_provider(settings)

    def analyze_frames(
        self,
        *,
        frame_paths: list[FrameObservationInput | tuple[str | None, Path]],
        recipe_title: str,
        language: str,
    ) -> tuple[list[VisualCueSchema], list[str]]:
        """
        Inspect sampled cooking frames/images and return gesture/stage observations + warnings.
        """
        if not frame_paths:
            return [], [
                "No visual frames or photos were present; cooking gestures and visual cues could not be observed."
            ]

        try:
            cues = self.provider.analyze_visual_frames(
                frame_paths=frame_paths,
                recipe_title=recipe_title,
                language=language,
            )
            warnings: list[str] = []
            if not cues:
                warnings.append("Visual model could not identify distinct cooking stages in the sampled frames.")
            elif any(c.visibility in {"uncertain", "not_visible"} for c in cues):
                warnings.append(
                    "Some visual frames had partial or uncertain gesture visibility; review flagged moments manually."
                )
            return cues, warnings
        except AIProviderError:
            raise
        except Exception as exc:
            logger.exception("Unexpected error during vision analysis")
            raise AIProviderError(f"Visual frame analysis failed: {exc}") from exc
