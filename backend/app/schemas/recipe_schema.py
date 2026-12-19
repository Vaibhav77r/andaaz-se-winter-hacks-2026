"""Strict Pydantic schemas for structured recipes, confidence indicators, and updates."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

QuantityStatus = Literal[
    "explicitly_mentioned",
    "visually_observed",
    "ai_estimated",
    "not_specified",
    "needs_confirmation",
]
VerificationStatus = Literal[
    "explicit",
    "visually_observed",
    "needs_confirmation",
]
ConfidenceLevel = Literal["high", "medium", "low"]
ObservationSource = Literal["audio", "visual", "both", "user"]
GestureType = Literal[
    "pinching_gesture",
    "handful_gesture",
    "spoon_measurement",
    "pouring",
    "stirring",
    "ingredient_addition",
    "approximate_hand_measure",
    "uncertain_or_not_visible",
]
CookingStageCode = Literal[
    "raw_ingredients",
    "heating",
    "color_change",
    "texture_change",
    "liquid_reduction",
    "mixing",
    "final_preparation",
    "uncertain",
]
ActionVisibility = Literal[
    "clearly_visible",
    "partially_visible",
    "uncertain",
    "not_visible",
]


class IngredientSchema(BaseModel):
    """Single recipe ingredient with explicit provenance and quantity uncertainty tracking."""

    name: str = Field(..., min_length=1, max_length=150)
    quantity: str | None = Field(default=None, max_length=60)
    unit: str | None = Field(default=None, max_length=60)
    preparation_note: str | None = Field(default=None, max_length=200)
    confidence: ConfidenceLevel = "medium"
    source: ObservationSource = "audio"
    status: QuantityStatus = "not_specified"

    @model_validator(mode="after")
    def enforce_quantity_honesty(self) -> "IngredientSchema":
        qty = (self.quantity or "").strip()
        if not qty:
            self.quantity = None
            if self.status == "explicitly_mentioned":
                self.status = "not_specified"
        return self


class CookingStepSchema(BaseModel):
    """Single cooking instruction synchronized with speech, detected gesture, stage, and frame."""

    speech_start: float | None = None
    speech_end: float | None = None
    needs_measure: bool = False
    step_number: int = Field(..., ge=1)
    instruction: str = Field(..., min_length=1, max_length=1000)
    spoken_instruction: str | None = Field(default=None, max_length=1000)
    stage: str | None = Field(default=None, max_length=100)
    cooking_stage_code: CookingStageCode | None = None
    detected_action: str | None = Field(default=None, max_length=500)
    gesture_type: GestureType | None = None
    ai_interpretation: str | None = Field(default=None, max_length=600)
    visual_cue: str | None = Field(default=None, max_length=400)
    approximate_quantity: str | None = Field(default=None, max_length=120)
    timestamp: str | None = Field(default=None, max_length=40)
    timestamp_seconds: float | None = Field(default=None, ge=0)
    frame_url: str | None = Field(default=None, max_length=500)
    visibility: ActionVisibility = "uncertain"
    duration_note: str | None = Field(default=None, max_length=120)
    duration_status: QuantityStatus = "not_specified"
    confidence: ConfidenceLevel = "medium"
    uncertainty_explanation: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def enforce_gesture_visibility_honesty(self) -> "CookingStepSchema":
        if self.visibility in {"uncertain", "not_visible"} and not (self.uncertainty_explanation or "").strip():
            self.uncertainty_explanation = (
                "Visual action was not clearly visible at this moment; confirm directly against the recording."
            )
        return self


class VisualCueSchema(BaseModel):
    """Visual cooking observation extracted from sampled video frames or photo."""

    timestamp: str | None = Field(default=None, max_length=40)
    timestamp_seconds: float | None = Field(default=None, ge=0)
    stage: str = Field(..., min_length=1, max_length=120)
    cooking_stage_code: CookingStageCode = "uncertain"
    gesture_type: GestureType = "uncertain_or_not_visible"
    observation: str = Field(..., min_length=1, max_length=500)
    ai_interpretation: str | None = Field(default=None, max_length=500)
    approximate_quantity_cue: str | None = Field(default=None, max_length=120)
    visibility: ActionVisibility = "uncertain"
    frame_url: str | None = Field(default=None, max_length=500)
    confidence: ConfidenceLevel = "medium"
    uncertainty_explanation: str | None = Field(default=None, max_length=400)
    linked_step: int | None = Field(default=None, ge=1)


class ConfidenceSummarySchema(BaseModel):
    """Summary of extraction certainty and source mode."""

    overall_confidence: ConfidenceLevel = "medium"
    audio_clarity: str = "Not assessed"
    visual_clarity: str = "Not assessed"
    source_mode: Literal["demo", "live"] = "demo"
    notes: str | None = None
    workflow: dict | None = None


class StructuredRecipePayload(BaseModel):
    """Validated AI output payload produced by the recipe agent."""

    title: str = Field(..., min_length=1, max_length=200)
    cook_name: str | None = Field(default=None, max_length=120)
    language: str = Field(..., min_length=2, max_length=50)
    cuisine: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=1000)
    prep_time: str | None = Field(default=None, max_length=80)
    cook_time: str | None = Field(default=None, max_length=80)
    servings: str | None = Field(default=None, max_length=80)
    ingredients: list[IngredientSchema] = Field(default_factory=list)
    steps: list[CookingStepSchema] = Field(default_factory=list)
    visual_cues: list[VisualCueSchema] = Field(default_factory=list)
    family_tips: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    transcript: str = ""
    translation: str | None = None
    confidence_summary: ConfidenceSummarySchema = Field(default_factory=ConfidenceSummarySchema)


class RecipeUpdateRequest(BaseModel):
    """Request body for reviewing, editing, and approving a saved recipe."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    cook_name: str | None = Field(default=None, max_length=120)
    language: str | None = Field(default=None, max_length=50)
    cuisine: str | None = Field(default=None, max_length=100)
    category: str | None = Field(default=None, max_length=80)
    description: str | None = Field(default=None, max_length=2000)
    prep_time: str | None = Field(default=None, max_length=80)
    cook_time: str | None = Field(default=None, max_length=80)
    servings: str | None = Field(default=None, max_length=80)
    ingredients: list[IngredientSchema] | None = None
    steps: list[CookingStepSchema] | None = None
    visual_cues: list[VisualCueSchema] | None = None
    family_tips: list[str] | None = None
    uncertainties: list[str] | None = None
    warnings: list[str] | None = None
    transcript: str | None = None
    translation: str | None = None
    is_approved: bool | None = None


class RecipeResponse(BaseModel):
    """Serialized recipe response returned to the frontend."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    title: str
    cook_name: str | None = None
    language: str
    cuisine: str | None = None
    category: str | None = None
    description: str | None = None
    prep_time: str | None = None
    cook_time: str | None = None
    servings: str | None = None
    media_url: str | None = None
    cover_image_url: str | None = None
    transcript: str
    translation: str | None = None
    ingredients: list[IngredientSchema] = Field(default_factory=list)
    steps: list[CookingStepSchema] = Field(default_factory=list)
    visual_cues: list[VisualCueSchema] = Field(default_factory=list)
    family_tips: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    confidence_summary: ConfidenceSummarySchema = Field(default_factory=ConfidenceSummarySchema)
    source_mode: Literal["demo", "live"] = "demo"
    is_demo: bool = False
    is_approved: bool = False
    share_token: str | None = None
    created_at: datetime
    updated_at: datetime


class TranslateRecipeRequest(BaseModel):
    """Request to translate a recipe transcript/instructions into a target language."""

    target_language: str = Field(default="English", min_length=2, max_length=50)


class ShareRecipeResponse(BaseModel):
    """Response containing a generated unguessable share token and path."""

    recipe_id: str
    share_token: str
    share_path: str


class CookingEventResponse(BaseModel):
    """Synchronized audio-visual cooking event stored in the database."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    recipe_id: str
    event_index: int
    timestamp: str | None = None
    timestamp_seconds: float | None = None
    transcript: str | None = None
    translated_transcript: str | None = None
    detected_action: str | None = None
    gesture_type: str | None = None
    ingredient: str | None = None
    quantity_description: str | None = None
    visual_evidence: str | None = None
    frame_url: str | None = None
    cooking_stage: str | None = None
    visual_cue: str | None = None
    ai_interpretation: str | None = None
    confidence: ConfidenceLevel = "medium"
    source: ObservationSource = "both"
    verification_status: VerificationStatus = "needs_confirmation"
    visibility: ActionVisibility = "uncertain"
    uncertainty: str | None = None
    user_edited: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CookingEventUpdateRequest(BaseModel):
    """Request to edit/correct an AI-generated synchronized CookingEvent."""

    transcript: str | None = Field(default=None, max_length=1500)
    translated_transcript: str | None = Field(default=None, max_length=1500)
    detected_action: str | None = Field(default=None, max_length=255)
    gesture_type: GestureType | None = None
    ingredient: str | None = Field(default=None, max_length=180)
    quantity_description: str | None = Field(default=None, max_length=160)
    visual_evidence: str | None = Field(default=None, max_length=600)
    cooking_stage: str | None = Field(default=None, max_length=120)
    visual_cue: str | None = Field(default=None, max_length=500)
    ai_interpretation: str | None = Field(default=None, max_length=800)
    confidence: ConfidenceLevel | None = None
    verification_status: VerificationStatus | None = None
    visibility: ActionVisibility | None = None
    uncertainty: str | None = Field(default=None, max_length=500)


class FamilyMemoryResponse(BaseModel):
    """Database-backed Family Recipe Memory story, techniques, and heirloom notes."""

    model_config = ConfigDict(from_attributes=True)

    recipe_id: str
    cook_name: str | None = None
    story_title: str | None = None
    family_story: str | None = None
    regional_tradition: str | None = None
    special_techniques: list[str] = Field(default_factory=list)
    secret_ingredients: list[str] = Field(default_factory=list)
    personal_tips: list[str] = Field(default_factory=list)
    audio_snippets: list[dict[str, str | float | None]] = Field(default_factory=list)
    video_moments: list[dict[str, str | float | None]] = Field(default_factory=list)
    updated_at: datetime | None = None


class FamilyMemoryUpdateRequest(BaseModel):
    """Update request for Family Recipe Memory."""

    cook_name: str | None = Field(default=None, max_length=120)
    story_title: str | None = Field(default=None, max_length=200)
    family_story: str | None = Field(default=None, max_length=4000)
    regional_tradition: str | None = Field(default=None, max_length=200)
    special_techniques: list[str] | None = None
    secret_ingredients: list[str] | None = None
    personal_tips: list[str] | None = None
    audio_snippets: list[dict[str, str | float | None]] | None = None
    video_moments: list[dict[str, str | float | None]] | None = None


class FrameMetadataItem(BaseModel):
    """Metadata and OpenCV lighting/sharpness quality indicators for an extracted frame."""

    frame_name: str
    frame_url: str
    timestamp: str | None = None
    timestamp_seconds: float | None = None
    cooking_stage: str | None = None
    gesture_type: str | None = None
    brightness_score: float | None = None
    blur_score: float | None = None
    quality_warning: str | None = None
    matched_segment_index: int | None = None
    matched_segment_text: str | None = None
    matched_segment_start_seconds: float | None = None
    matched_segment_end_seconds: float | None = None
    timestamp_delta_seconds: float | None = None


class RecipeTranscriptResponse(BaseModel):
    """Original transcript, optional translation, segments, and preserved cultural terms."""

    recipe_id: str
    language: str
    transcript: str
    translation: str | None = None
    segments: list[dict] = Field(default_factory=list)
    cultural_expressions: list[dict[str, str]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class TimelineResponse(BaseModel):
    """Synchronized Audio + Visual recipe timeline backed by DB CookingEvent records."""

    recipe_id: str
    title: str
    language: str
    source_mode: Literal["demo", "live"] = "demo"
    media_url: str | None = None
    transcript: str
    translation: str | None = None
    cooking_events: list[CookingEventResponse] = Field(default_factory=list)
    frames: list[FrameMetadataItem] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class RecipeVerifyRequest(BaseModel):
    """Request to verify/approve a recipe and optionally mark confirmed events."""

    approved: bool = True
    mark_all_events_verified: bool = False
    verification_note: str | None = Field(default=None, max_length=500)
