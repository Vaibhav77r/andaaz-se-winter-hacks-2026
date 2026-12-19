"""Provider abstraction for AI vision gesture/stage analysis, multimodal recipe generation, and translation."""

from __future__ import annotations

import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings
from app.schemas.processing_schema import TranscriptSegment
from app.schemas.recipe_schema import (
    ConfidenceSummarySchema,
    CookingStepSchema,
    IngredientSchema,
    StructuredRecipePayload,
    VisualCueSchema,
)
from app.utils.sync_utils import (
    find_nearest_visual_cue,
    find_nearest_visual_cue_for_segment,
    format_timestamp_mmss,
    get_cue_timestamp_seconds,
    get_segment_bounds,
)

logger = logging.getLogger(__name__)


class AIProviderError(RuntimeError):
    """Raised when the configured AI provider fails or returns invalid data."""


@dataclass
class FrameObservationInput:
    """Frame metadata paired with optional speech context and OpenCV quality metrics."""

    timestamp_label: str | None
    path: Path
    timestamp_seconds: float | None = None
    frame_url: str | None = None
    spoken_context: str | None = None
    brightness_score: float | None = None
    blur_score: float | None = None
    quality_warning: str | None = None


def normalize_frame_inputs(
    frame_paths: list[FrameObservationInput | tuple[str | None, Path]],
) -> list[FrameObservationInput]:
    """Normalize legacy (timestamp, path) tuples or FrameObservationInput instances."""
    normalized: list[FrameObservationInput] = []
    for item in frame_paths:
        if isinstance(item, FrameObservationInput):
            normalized.append(item)
        else:
            ts_label, path = item
            normalized.append(FrameObservationInput(timestamp_label=ts_label, path=path))
    return normalized


class AIProvider(ABC):
    """Model-agnostic interface so Bedrock models or alternative providers can be swapped easily."""

    @abstractmethod
    def analyze_visual_frames(
        self,
        frame_paths: list[FrameObservationInput | tuple[str | None, Path]],
        recipe_title: str,
        language: str,
    ) -> list[VisualCueSchema]:
        """Analyze sampled cooking frames or images for gestures, cooking stages, and visual cues."""

    @abstractmethod
    def generate_structured_recipe(
        self,
        *,
        recipe_title: str,
        cook_name: str | None,
        language: str,
        cuisine: str | None,
        description: str | None,
        transcript: str,
        transcript_segments: list[TranscriptSegment] | None = None,
        visual_cues: list[VisualCueSchema],
        warnings: list[str],
        synchronized_events: list[dict[str, Any]] | None = None,
    ) -> StructuredRecipePayload:
        """Synthesize a strictly validated audio-visual recipe payload without inventing missing quantities."""

    @abstractmethod
    def translate_recipe_content(
        self,
        *,
        title: str,
        transcript: str,
        steps: list[CookingStepSchema],
        source_language: str,
        target_language: str,
    ) -> str:
        """Translate transcript and cooking context cleanly to target language."""


def _extract_json_block(raw_text: str) -> dict[str, Any]:
    """Parse JSON from a model response, stripping markdown code fences if present."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, flags=re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]
    return json.loads(cleaned)


def _format_mmss(seconds: float | None) -> str | None:
    if seconds is None:
        return None
    total = max(0, int(round(seconds)))
    mins, secs = divmod(total, 60)
    return f"{mins:02d}:{secs:02d}"


class BedrockAIProvider(AIProvider):
    """Amazon Bedrock Converse API implementation supporting configurable text and vision models."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = None

    @property
    def client(self):
        if self._client is None:
            boto_cfg = BotoConfig(
                read_timeout=self.settings.bedrock_timeout_seconds,
                connect_timeout=15,
                retries={"max_attempts": 2, "mode": "standard"},
            )
            self._client = boto3.client(
                "bedrock-runtime",
                region_name=self.settings.aws_region,
                config=boto_cfg,
            )
        return self._client

    def _converse(self, model_id: str, messages: list[dict[str, Any]], system_prompt: str) -> str:
        try:
            response = self.client.converse(
                modelId=model_id,
                system=[{"text": system_prompt}],
                messages=messages,
                inferenceConfig={
                    "maxTokens": self.settings.bedrock_max_tokens,
                    "temperature": 0.2,
                },
            )
            content_blocks = response.get("output", {}).get("message", {}).get("content", [])
            texts = [block["text"] for block in content_blocks if "text" in block]
            if not texts:
                raise AIProviderError("Amazon Bedrock returned an empty response.")
            return "\n".join(texts)
        except (BotoCoreError, ClientError) as exc:
            raise AIProviderError(
                f"Amazon Bedrock request failed for model '{model_id}' in region "
                f"'{self.settings.aws_region}': {exc}"
            ) from exc

    def analyze_visual_frames(
        self,
        frame_paths: list[FrameObservationInput | tuple[str | None, Path]],
        recipe_title: str,
        language: str,
    ) -> list[VisualCueSchema]:
        frames = normalize_frame_inputs(frame_paths)
        if not frames:
            return []

        content: list[dict[str, Any]] = [
            {
                "text": (
                    f"Analyze these sampled cooking frames for '{recipe_title}' (spoken language: {language}).\n"
                    "Identify ONLY clearly visible cooking actions, gestures, and stages:\n"
                    "- Gesture types: pinching_gesture (pinching fingers / chutki bhar), handful_gesture "
                    "(handful / mutthi bhar), spoon_measurement (teaspoon/tablespoon/karchi measure), pouring "
                    "(pouring ghee/milk/liquid), stirring, ingredient_addition (adding solids/spices directly), "
                    "approximate_hand_measure (showing small quantity / 'thoda sa' by hand), uncertain_or_not_visible\n"
                    "- Cooking stages (use cooking_stage_code): raw_ingredients (e.g., raw grated carrots), "
                    "heating (e.g., carrots being cooked / ghee heating), color_change (e.g., deepening color), "
                    "texture_change (e.g., carrots becoming soft/glossy), liquid_reduction (e.g., milk added & reducing), "
                    "mixing (e.g., folding sugar/spices), final_preparation (e.g., final halwa consistency / garnish), "
                    "uncertain (when stage cannot be determined clearly from the frame)\n"
                    "- Visibility: clearly_visible, partially_visible, uncertain, not_visible\n\n"
                    "STRICT ACCURACY RULES:\n"
                    "1. Distinguish strictly observed visual facts ('observation') from AI interpretation ('ai_interpretation').\n"
                    "2. Never invent exact quantities (grams, ml, teaspoons) without indisputable visual evidence; set 'approximate_quantity_cue' to null if unsupported.\n"
                    "3. If a gesture, small quantity, or stage is occluded, blurry, low-light, or out of frame, set visibility='uncertain' or 'not_visible', cooking_stage_code='uncertain', and explain why in 'uncertainty_explanation'.\n"
                    "4. When a frame carries a quality warning (poor lighting / blur), never report high confidence or invent invisible gestures.\n"
                    "5. Return exactly one visual_cues entry per input frame, in the same order.\n\n"
                    "Return strict JSON:\n"
                    '{"visual_cues": [{"timestamp": "00:10", "stage": "Ghee Heating", '
                    '"cooking_stage_code": "heating", "gesture_type": "pouring", '
                    '"observation": "Observed: cook pours yellow liquid from a small spoon into pan", '
                    '"ai_interpretation": "Matches spoken instruction to add a small spoonful of ghee", '
                    '"approximate_quantity_cue": "Small spoonful (exact volume not visible)", '
                    '"visibility": "clearly_visible", "confidence": "high|medium|low", '
                    '"uncertainty_explanation": null}]}'
                )
            }
        ]

        valid_frames: list[FrameObservationInput] = []
        for frame in frames:
            if not frame.path.exists():
                continue
            valid_frames.append(frame)
            ext = frame.path.suffix.lower().lstrip(".")
            img_format = "png" if ext == "png" else "jpeg"
            raw_bytes = frame.path.read_bytes()
            header_parts = [f"Frame {len(valid_frames)} at actual video timestamp {frame.timestamp_label or 'unknown'}"]
            if frame.timestamp_seconds is not None:
                header_parts[0] += f" ({frame.timestamp_seconds:.2f}s)"
            if frame.spoken_context:
                header_parts.append(f'Nearest spoken segment: "{frame.spoken_context}"')
            if frame.brightness_score is not None or frame.blur_score is not None:
                header_parts.append(
                    f"OpenCV frame metrics: brightness={frame.brightness_score}/255, sharpness={frame.blur_score}"
                )
            if frame.quality_warning:
                header_parts.append(f"QUALITY WARNING: {frame.quality_warning}")
            content.append({"text": " | ".join(header_parts)})
            content.append(
                {
                    "image": {
                        "format": img_format,
                        "source": {"bytes": raw_bytes},
                    }
                }
            )

        if not valid_frames:
            return []

        last_err: Exception | None = None
        cues_raw: list[Any] | None = None
        for attempt in range(1, 3):
            attempt_content = list(content)
            if attempt > 1:
                attempt_content.append(
                    {
                        "text": (
                            f"PREVIOUS OUTPUT FAILED JSON/SCHEMA VALIDATION ({last_err}). "
                            "Return ONLY strictly valid JSON matching the visual_cues schema."
                        )
                    }
                )
            raw = self._converse(
                model_id=self.settings.bedrock_vision_model_id,
                messages=[{"role": "user", "content": attempt_content}],
                system_prompt=(
                    "You are an honest culinary computer vision observer. Never invent invisible "
                    "gestures, cooking stages, or exact measurements. Output valid JSON only."
                ),
            )
            try:
                data = _extract_json_block(raw)
                parsed_list = data.get("visual_cues")
                if not isinstance(parsed_list, list):
                    raise ValueError("Missing 'visual_cues' array in vision model JSON output.")
                cues_raw = parsed_list
                break
            except Exception as exc:
                last_err = exc
                logger.warning("Bedrock vision JSON validation failed on attempt %s: %s", attempt, exc)

        if cues_raw is None:
            raise AIProviderError(
                f"Amazon Bedrock vision model returned invalid structured JSON after retries: {last_err}"
            )

        if len(cues_raw) != len(valid_frames):
            logger.warning(
                "Bedrock vision returned %s cue(s) for %s input frame(s); pairing strictly up to min count.",
                len(cues_raw),
                len(valid_frames),
            )

        results: list[VisualCueSchema] = []
        for idx, source_frame in enumerate(valid_frames):
            if idx >= len(cues_raw):
                results.append(
                    VisualCueSchema(
                        timestamp=source_frame.timestamp_label,
                        timestamp_seconds=source_frame.timestamp_seconds,
                        stage="Uncertain",
                        cooking_stage_code="uncertain",
                        gesture_type="uncertain_or_not_visible",
                        observation="No vision cue returned for this extracted frame.",
                        ai_interpretation="Manual inspection recommended for this video moment.",
                        approximate_quantity_cue=None,
                        visibility="uncertain",
                        frame_url=source_frame.frame_url,
                        confidence="low",
                        uncertainty_explanation="Vision model returned fewer entries than extracted frames.",
                        linked_step=idx + 1,
                    )
                )
                continue

            cue = VisualCueSchema.model_validate(cues_raw[idx])
            # Always lock timestamp and frame_url to the actual extracted frame metadata
            if source_frame.timestamp_seconds is not None:
                cue.timestamp_seconds = source_frame.timestamp_seconds
            if source_frame.timestamp_label:
                cue.timestamp = source_frame.timestamp_label
            if source_frame.frame_url:
                cue.frame_url = source_frame.frame_url

            # Enforce OpenCV quality & visibility honesty on model output
            if source_frame.quality_warning:
                cue.visibility = "uncertain"
                cue.confidence = "low"
                cue.cooking_stage_code = "uncertain"
                cue.gesture_type = "uncertain_or_not_visible"
                cue.approximate_quantity_cue = None
                q_note = f"OpenCV quality check flagged {source_frame.quality_warning}."
                cue.uncertainty_explanation = (
                    f"{q_note} {cue.uncertainty_explanation}" if cue.uncertainty_explanation else q_note
                )
            elif cue.visibility in {"uncertain", "not_visible"}:
                if cue.confidence == "high":
                    cue.confidence = "medium" if cue.visibility == "uncertain" else "low"
                if not cue.uncertainty_explanation:
                    cue.uncertainty_explanation = (
                        "Cooking gesture or stage could not be confirmed clearly from this frame."
                    )
            results.append(cue)
        return results

    def generate_structured_recipe(
        self,
        *,
        recipe_title: str,
        cook_name: str | None,
        language: str,
        cuisine: str | None,
        description: str | None,
        transcript: str,
        transcript_segments: list[TranscriptSegment] | None = None,
        visual_cues: list[VisualCueSchema],
        warnings: list[str],
        synchronized_events: list[dict[str, Any]] | None = None,
    ) -> StructuredRecipePayload:
        schema_hint = {
            "title": recipe_title,
            "cook_name": cook_name,
            "language": language,
            "cuisine": cuisine,
            "category": "Traditional Family Dish",
            "description": description,
            "prep_time": None,
            "cook_time": None,
            "servings": None,
            "ingredients": [
                {
                    "name": "string",
                    "quantity": "null when omitted",
                    "unit": "null when omitted",
                    "preparation_note": "optional string",
                    "confidence": "high | medium | low",
                    "source": "audio | visual | both",
                    "status": "explicitly_mentioned | ai_estimated | not_specified | needs_confirmation",
                }
            ],
            "steps": [
                {
                    "step_number": 1,
                    "instruction": "Clear synthesized instruction (e.g., Add a small amount of ghee.)",
                    "spoken_instruction": "Exact spoken quote from transcript or null",
                    "stage": "Human-readable cooking stage",
                    "cooking_stage_code": "raw_ingredients | heating | color_change | texture_change | liquid_reduction | mixing | final_preparation | uncertain",
                    "detected_action": "Strictly observed action from frame or 'Not visible'",
                    "gesture_type": "pinching_gesture | handful_gesture | spoon_measurement | pouring | stirring | ingredient_addition | approximate_hand_measure | uncertain_or_not_visible",
                    "ai_interpretation": "How AI links spoken instruction to visual evidence",
                    "visual_cue": "Observed visual cue or null",
                    "approximate_quantity": "Only if visually/verbally supported, else null",
                    "timestamp": "MM:SS or null",
                    "timestamp_seconds": 0.0,
                    "frame_url": "matching frame_url from visual_cues or null",
                    "visibility": "clearly_visible | partially_visible | uncertain | not_visible",
                    "duration_note": "string or null",
                    "duration_status": "explicitly_mentioned | ai_estimated | not_specified | needs_confirmation",
                    "confidence": "high | medium | low",
                    "uncertainty_explanation": "string or null",
                }
            ],
            "visual_cues": [cue.model_dump() for cue in visual_cues],
            "family_tips": ["string"],
            "uncertainties": ["string"],
            "warnings": warnings,
            "transcript": transcript,
            "translation": None,
            "confidence_summary": {
                "overall_confidence": "high | medium | low",
                "audio_clarity": "string",
                "visual_clarity": "string",
                "source_mode": "live",
                "notes": "string",
            },
        }

        segments_payload = [seg.model_dump() for seg in (transcript_segments or [])]
        sync_block = (
            f"(A+B) Pre-Aligned Timestamped Cooking Events:\n{json.dumps(synchronized_events, ensure_ascii=False)}\n\n"
            if synchronized_events
            else ""
        )
        prompt = (
            "Combine three sources—(A) timestamped speech transcript, (B) sampled video gesture & stage "
            "observations, and (C) cooking context—to build a synchronized Audio-Visual structured recipe.\n"
            "CRITICAL ACCURACY & ANTI-HALLUCINATION RULES:\n"
            "1. NEVER invent exact quantities, weights, temperatures, or cooking times not supported by audio or visible frames.\n"
            "2. NEVER claim to observe an invisible gesture. If no visual frame supports a step, set visibility='not_visible' or 'uncertain', gesture_type='uncertain_or_not_visible', and provide uncertainty_explanation.\n"
            "3. Distinguish strictly observed action ('detected_action') from interpretation ('ai_interpretation').\n"
            "4. Preserve exact frame_url and timestamp_seconds from the matching visual cue when linking steps to video moments.\n"
            "5. Preserve culturally specific Indian ingredient names and expressions (andaaz se, thoda sa, mutthi bhar, chutki bhar, dheemi aanch, achhe se pakao, ghee, elaichi, khoya, gul, poha).\n\n"
            f"Cooking Context: title={recipe_title}, cook_name={cook_name}, language={language}, cuisine={cuisine}, description={description}\n"
            f"(A) Full Transcript:\n{transcript or '[No spoken transcript available]'}\n\n"
            f"(A) Timestamped Segments:\n{json.dumps(segments_payload, ensure_ascii=False)}\n\n"
            f"(B) Visual Frame & Gesture Observations:\n{json.dumps([c.model_dump() for c in visual_cues], ensure_ascii=False)}\n\n"
            f"{sync_block}"
            f"Existing Warnings:\n{json.dumps(warnings, ensure_ascii=False)}\n\n"
            f"Target JSON Structure:\n{json.dumps(schema_hint, ensure_ascii=False)}"
        )

        last_err: Exception | None = None
        for attempt in range(1, 3):
            attempt_prompt = prompt if attempt == 1 else (
                f"{prompt}\n\nPREVIOUS OUTPUT FAILED JSON/SCHEMA VALIDATION ({last_err}). "
                "Return ONLY strictly valid JSON matching the exact schema keys."
            )
            raw = self._converse(
                model_id=self.settings.bedrock_model_id,
                messages=[{"role": "user", "content": [{"text": attempt_prompt}]}],
                system_prompt=(
                    "You are Andaaz Se's multimodal recipe preservation AI. Output strictly valid JSON "
                    "matching the schema. Do not include markdown prose outside JSON."
                ),
            )
            try:
                parsed = _extract_json_block(raw)
                parsed["transcript"] = transcript
                parsed.setdefault("warnings", [])
                for w in warnings:
                    if w not in parsed["warnings"]:
                        parsed["warnings"].append(w)
                summary = parsed.get("confidence_summary") or {}
                summary["source_mode"] = "live"
                parsed["confidence_summary"] = summary
                validated_payload = StructuredRecipePayload.model_validate(parsed)
                if not validated_payload.visual_cues and visual_cues:
                    validated_payload.visual_cues = visual_cues
                cue_map = {c.frame_url: c for c in validated_payload.visual_cues if c.frame_url}
                for step in validated_payload.steps:
                    if step.frame_url and step.frame_url in cue_map:
                        matched = cue_map[step.frame_url]
                        if matched.timestamp_seconds is not None:
                            step.timestamp_seconds = matched.timestamp_seconds
                            step.timestamp = matched.timestamp or format_timestamp_mmss(matched.timestamp_seconds)
                return validated_payload
            except Exception as exc:
                last_err = exc
                logger.warning("Bedrock recipe JSON validation failed on attempt %s: %s", attempt, exc)

        raise AIProviderError(
            f"Amazon Bedrock returned invalid structured JSON after retries: {last_err}"
        )

    def translate_recipe_content(
        self,
        *,
        title: str,
        transcript: str,
        steps: list[CookingStepSchema],
        source_language: str,
        target_language: str,
    ) -> str:
        prompt = (
            f"Translate the following traditional cooking transcript and context for '{title}' "
            f"from {source_language} into natural, warm {target_language}. Preserve cultural food "
            f"terms with brief explanations in parentheses when helpful.\n\n"
            f"Original Transcript:\n{transcript}\n\n"
            f"Cooking Steps Context:\n"
            + "\n".join(f"{s.step_number}. {s.instruction}" for s in steps)
        )
        return self._converse(
            model_id=self.settings.bedrock_model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            system_prompt="You are a culinary translator preserving family cooking nuances faithfully.",
        )


class DemoMockAIProvider(AIProvider):
    """
    Clearly labeled deterministic Demo Mode AI provider simulating Audio-Visual gesture & stage analysis.

    Never presented as live AWS Bedrock output; strictly obeys anti-hallucination & visibility rules.
    """

    def analyze_visual_frames(
        self,
        frame_paths: list[FrameObservationInput | tuple[str | None, Path]],
        recipe_title: str,
        language: str,
    ) -> list[VisualCueSchema]:
        frames = normalize_frame_inputs(frame_paths)
        if not frames:
            return []

        lowered = recipe_title.lower()
        cues: list[VisualCueSchema] = []

        if "halwa" in lowered or "gajar" in lowered:
            templates = [
                {
                    "stage": "Raw Ingredients & Grating",
                    "code": "raw_ingredients",
                    "gesture": "handful_gesture",
                    "obs": "Observed: freshly grated red carrots heaped in a ceramic bowl alongside whole spices.",
                    "interp": "Supports verbal mention of 'ek bada katora' (large bowlful) of grated carrots.",
                    "qty": "1 large bowlful (approximate visual volume)",
                    "vis": "clearly_visible",
                    "conf": "high",
                    "uncert": None,
                },
                {
                    "stage": "Ghee Heating & Pouring",
                    "code": "heating",
                    "gesture": "spoon_measurement",
                    "obs": "Observed: golden ghee poured from a small spoon into a heated brass kadhai.",
                    "interp": "Aligns with verbal cue to warm a few spoonfuls of pure ghee before roasting.",
                    "qty": "2-3 small spoonfuls (approximate visual pour)",
                    "vis": "clearly_visible",
                    "conf": "high",
                    "uncert": None,
                },
                {
                    "stage": "Softening & Texture Change",
                    "code": "texture_change",
                    "gesture": "stirring",
                    "obs": "Observed: wooden ladle stirring glistening carrots as strands deepen in color and shrink.",
                    "interp": "Visual sheen and reduced volume verify carrots are softening before milk addition.",
                    "qty": None,
                    "vis": "clearly_visible",
                    "conf": "high",
                    "uncert": None,
                },
                {
                    "stage": "Milk Being Added",
                    "code": "liquid_reduction",
                    "gesture": "pouring",
                    "obs": "Observed: milk poured over softened carrot strands in the heavy kadhai.",
                    "interp": "Aligns with spoken cue to pour milk once carrots soften.",
                    "qty": None,
                    "vis": "partially_visible",
                    "conf": "medium",
                    "uncert": "Exact milk volume cannot be measured reliably from steam-softened frame alone.",
                },
                {
                    "stage": "Slow Milk Reduction",
                    "code": "liquid_reduction",
                    "gesture": "stirring",
                    "obs": "Observed: milk simmering around softened carrot strands with gentle steam rising.",
                    "interp": "Matches slow simmering until milk thickens and reduces.",
                    "qty": None,
                    "vis": "partially_visible",
                    "conf": "medium",
                    "uncert": "Steam partially softens fine pan-surface detail; rely on bubbling edge thickness.",
                },
                {
                    "stage": "Final Halwa Consistency & Garnish",
                    "code": "final_preparation",
                    "gesture": "pinching_gesture",
                    "obs": "Observed: cook adds crushed cardamom pinch and scatters chopped pistachios & cashews over glossy halwa.",
                    "interp": "Finishes dish once mixture pulls cleanly away from pan sides.",
                    "qty": "Pinch / handful garnish (exact gram weight not visible)",
                    "vis": "clearly_visible",
                    "conf": "high",
                    "uncert": None,
                },
            ]
        elif "puran" in lowered or "poli" in lowered:
            templates = [
                {
                    "stage": "Lentil Mash & Texture Check",
                    "code": "texture_change",
                    "gesture": "pinching_gesture",
                    "obs": "Observed: cooked yellow chana dal tested gently between thumb and index finger.",
                    "interp": "Verifies dal softness before mixing jaggery.",
                    "qty": None,
                    "vis": "clearly_visible",
                    "conf": "high",
                    "uncert": None,
                },
                {
                    "stage": "Puran Thickening & Stirring",
                    "code": "liquid_reduction",
                    "gesture": "stirring",
                    "obs": "Observed: thick golden dal-jaggery paste stirred steadily until spoon stands upright.",
                    "interp": "Demonstrates the traditional upright-spoon consistency check.",
                    "qty": None,
                    "vis": "clearly_visible",
                    "conf": "high",
                    "uncert": None,
                },
                {
                    "stage": "Tawa Roasting & Ghee Brush",
                    "code": "final_preparation",
                    "gesture": "pouring",
                    "obs": "Observed: puffed golden flatbread brushed lightly with melted ghee from a katori.",
                    "interp": "Indicates final roasting finish on medium heat.",
                    "qty": "Light spoon brush (approximate)",
                    "vis": "clearly_visible",
                    "conf": "high",
                    "uncert": None,
                },
            ]
        else:
            templates = [
                {
                    "stage": "Raw Ingredients Prep",
                    "code": "raw_ingredients",
                    "gesture": "ingredient_addition",
                    "obs": f"[DEMO MODE] Visual frame captured near {recipe_title} start; raw prep visible without clear scale reference.",
                    "interp": "Frame paired with opening spoken context; confirm exact ingredient proportions manually.",
                    "qty": None,
                    "vis": "partially_visible",
                    "conf": "medium",
                    "uncert": "Exact hand or spoon measure cannot be verified without close-up utensil scale.",
                },
                {
                    "stage": "Active Cooking & Mixing",
                    "code": "mixing",
                    "gesture": "stirring",
                    "obs": "[DEMO MODE] Pan contents appear mixed under heat; exact browning/softness detail requires confirmation.",
                    "interp": "Paired with mid-recording cooking instruction.",
                    "qty": None,
                    "vis": "uncertain",
                    "conf": "low",
                    "uncert": "Sampled frame does not show fine hand gesture clearly; review original video moment.",
                },
                {
                    "stage": "Final Dish Presentation",
                    "code": "final_preparation",
                    "gesture": "uncertain_or_not_visible",
                    "obs": "[DEMO MODE] Finished cooking stage frame sampled; pouring/pinching gesture not directly visible in this frame.",
                    "interp": "Marks end of cooking sequence for manual review.",
                    "qty": None,
                    "vis": "uncertain",
                    "conf": "low",
                    "uncert": "No clear hand gesture visible in final frame; do not assume exact garnish amount.",
                },
            ]

        for idx, frame in enumerate(frames):
            tpl = templates[min(idx, len(templates) - 1)]
            spoken_hint = f" (spoken: '{frame.spoken_context[:60]}...')" if frame.spoken_context else ""
            if frame.quality_warning:
                cues.append(
                    VisualCueSchema(
                        timestamp=frame.timestamp_label,
                        timestamp_seconds=frame.timestamp_seconds,
                        stage=tpl["stage"],
                        cooking_stage_code="uncertain",
                        gesture_type="uncertain_or_not_visible",
                        observation=f"Frame quality limited ({frame.quality_warning}); gesture cannot be verified reliably.",
                        ai_interpretation=f"Deferred visual interpretation due to low frame quality.{spoken_hint}",
                        approximate_quantity_cue=None,
                        visibility="uncertain",
                        frame_url=frame.frame_url,
                        confidence="low",
                        uncertainty_explanation=f"OpenCV quality check flagged {frame.quality_warning}. Confirm this moment directly.",
                        linked_step=idx + 1,
                    )
                )
                continue
            cues.append(
                VisualCueSchema(
                    timestamp=frame.timestamp_label,
                    timestamp_seconds=frame.timestamp_seconds,
                    stage=tpl["stage"],
                    cooking_stage_code=tpl["code"],  # type: ignore[arg-type]
                    gesture_type=tpl["gesture"],  # type: ignore[arg-type]
                    observation=tpl["obs"],
                    ai_interpretation=f"{tpl['interp']}{spoken_hint}",
                    approximate_quantity_cue=tpl["qty"],
                    visibility=tpl["vis"],  # type: ignore[arg-type]
                    frame_url=frame.frame_url,
                    confidence=tpl["conf"],  # type: ignore[arg-type]
                    uncertainty_explanation=tpl["uncert"],
                    linked_step=idx + 1,
                )
            )
        return cues

    def generate_structured_recipe(
        self,
        *,
        recipe_title: str,
        cook_name: str | None,
        language: str,
        cuisine: str | None,
        description: str | None,
        transcript: str,
        transcript_segments: list[TranscriptSegment] | None = None,
        visual_cues: list[VisualCueSchema],
        warnings: list[str],
        synchronized_events: list[dict[str, Any]] | None = None,
    ) -> StructuredRecipePayload:
        lowered_title = recipe_title.lower()
        lowered_transcript = (transcript or "").lower()
        combined_warnings = list(warnings)
        demo_notice = (
            "DEMO MODE SIMULATION: Generated using local sample AI logic because LIVE AWS mode is not active."
        )
        if demo_notice not in combined_warnings:
            combined_warnings.insert(0, demo_notice)

        segments = transcript_segments or []

        if "halwa" in lowered_title or "gajar" in lowered_transcript or "गाजर" in transcript:
            ingredients = [
                IngredientSchema(
                    name="Fresh Red Carrots (Gajar)",
                    quantity=None,
                    unit=None,
                    preparation_note="Washed, peeled, and finely grated",
                    confidence="high",
                    source="both",
                    status="not_specified",
                ),
                IngredientSchema(
                    name="Pure Ghee",
                    quantity="2-3",
                    unit="small spoonfuls (visual pour)",
                    preparation_note="Poured from a small spoon into heated kadhai",
                    confidence="medium",
                    source="both",
                    status="ai_estimated",
                ),
                IngredientSchema(
                    name="Full-Cream Milk",
                    quantity="1/2",
                    unit="litre",
                    preparation_note="Added once carrots soften and release moisture",
                    confidence="high",
                    source="audio",
                    status="explicitly_mentioned",
                ),
                IngredientSchema(
                    name="Sugar (Cheeni)",
                    quantity=None,
                    unit=None,
                    preparation_note="Added to taste after milk reduces",
                    confidence="medium",
                    source="audio",
                    status="needs_confirmation",
                ),
                IngredientSchema(
                    name="Green Cardamom (Elaichi)",
                    quantity=None,
                    unit=None,
                    preparation_note="Pinch of freshly crushed seeds",
                    confidence="high",
                    source="both",
                    status="not_specified",
                ),
                IngredientSchema(
                    name="Almonds, Cashews & Pistachios",
                    quantity=None,
                    unit=None,
                    preparation_note="Handful of slivered dry fruits",
                    confidence="medium",
                    source="both",
                    status="not_specified",
                ),
            ]
            steps = _build_halwa_synchronized_steps(segments, visual_cues)
            family_tips = [
                "Always grate red winter carrots by hand rather than pulsing in a mixer so the halwa keeps its heirloom texture.",
                "Add sugar only after the milk reduces—adding sugar too early prevents carrots from softening properly.",
                "Never rush on high flame; slow simmering in a heavy kadhai gives natural khoya richness.",
            ]
            uncertainties = [
                "Exact weight of grated carrots was described as 'ek bada katora' (large bowlful)—confirm exact grams before scaling.",
                "Sugar quantity was expressed by taste ('andaaz se'); adjust depending on carrot sweetness.",
                "Total simmering time varies by pan thickness and moisture content; rely on visual thickening cues.",
            ]
            return StructuredRecipePayload(
                title=recipe_title,
                cook_name=cook_name or "Family Elder",
                language=language,
                cuisine=cuisine or "North Indian",
                category="Traditional Dessert",
                description=description or "Slow-simmered family heirloom carrot halwa preserved from audio-visual kitchen guidance.",
                prep_time="Needs confirmation",
                cook_time="Needs confirmation (visual thickening cue)",
                servings="Not specified",
                ingredients=ingredients,
                steps=steps,
                visual_cues=visual_cues,
                family_tips=family_tips,
                uncertainties=uncertainties,
                warnings=combined_warnings,
                transcript=transcript,
                translation=None,
                confidence_summary=ConfidenceSummarySchema(
                    overall_confidence="high" if transcript and visual_cues else "medium",
                    audio_clarity="Clear conversational audio (Demo Fixture)" if transcript else "No audio transcript",
                    visual_clarity="Speech-synchronized frames analyzed" if visual_cues else "Audio-only recording (no video frames)",
                    source_mode="demo",
                    notes="Demo mode audio-visual simulation preserving strict non-hallucinated quantity and visibility labels.",
                ),
            )

        # Generic honest synchronized extraction for custom uploads in DEMO MODE
        tokens = [
            line.strip()
            for line in re.split(r"[.\n।]+", transcript or "")
            if line.strip()
        ]
        if not tokens and not visual_cues:
            steps = [
                CookingStepSchema(
                    step_number=1,
                    instruction="Review the uploaded media directly and add missing spoken steps.",
                    spoken_instruction=None,
                    stage="Manual Review",
                    cooking_stage_code="uncertain",
                    detected_action="Not visible — neither clear speech nor video frames were extracted.",
                    gesture_type="uncertain_or_not_visible",
                    ai_interpretation="Cannot infer cooking gestures without audio or visible frames.",
                    visual_cue=None,
                    approximate_quantity=None,
                    timestamp=None,
                    timestamp_seconds=None,
                    frame_url=None,
                    visibility="not_visible",
                    duration_note=None,
                    duration_status="needs_confirmation",
                    confidence="low",
                    uncertainty_explanation="Both audio transcript and visual frames were unavailable.",
                )
            ]
            ingredients = [
                IngredientSchema(
                    name="Primary ingredient (confirm from recording)",
                    quantity=None,
                    unit=None,
                    preparation_note="Audio transcript was missing or unclear",
                    confidence="low",
                    source="audio",
                    status="needs_confirmation",
                )
            ]
            uncertainties = [
                "No clear spoken transcript or video cues were available; ingredient quantities and steps require manual confirmation."
            ]
        elif not tokens and visual_cues:
            # Silent video or image upload: rely strictly on observed frames without inventing spoken words
            steps = [
                CookingStepSchema(
                    step_number=idx,
                    instruction=f"Follow observed {cue.stage.lower()} action (confirm exact timing and seasoning verbally).",
                    spoken_instruction=None,
                    stage=cue.stage,
                    cooking_stage_code=cue.cooking_stage_code,
                    detected_action=cue.observation,
                    gesture_type=cue.gesture_type,
                    ai_interpretation=cue.ai_interpretation or "Visual-only observation; no spoken narration detected.",
                    visual_cue=cue.observation,
                    approximate_quantity=cue.approximate_quantity_cue,
                    timestamp=cue.timestamp,
                    timestamp_seconds=cue.timestamp_seconds,
                    frame_url=cue.frame_url,
                    visibility=cue.visibility,
                    duration_note=None,
                    duration_status="needs_confirmation",
                    confidence=cue.confidence,
                    uncertainty_explanation=cue.uncertainty_explanation
                    or "No spoken audio track accompanied this visual frame.",
                )
                for idx, cue in enumerate(visual_cues, start=1)
            ]
            ingredients = [
                IngredientSchema(
                    name="Visually observed ingredients (confirm names & amounts)",
                    quantity=None,
                    unit=None,
                    preparation_note="Extracted from visual frames without spoken audio",
                    confidence="low",
                    source="visual",
                    status="needs_confirmation",
                )
            ]
            uncertainties = [
                "No spoken audio track was detected; ingredient names and quantities must be confirmed manually."
            ]
        else:
            steps = []
            if segments:
                for idx, seg in enumerate(segments[:8], start=1):
                    seg_start, seg_end = get_segment_bounds(seg)
                    cue, _delta = find_nearest_visual_cue_for_segment(
                        seg_start,
                        seg_end,
                        visual_cues,
                        max_distance_seconds=15.0,
                    )
                    cue_sec = get_cue_timestamp_seconds(cue) if cue else None
                    ts_sec = cue_sec if cue_sec is not None else seg_start
                    ts_lbl = (cue.timestamp if cue else None) or format_timestamp_mmss(ts_sec)
                    steps.append(
                        CookingStepSchema(
                            step_number=idx,
                            instruction=seg.text,
                            spoken_instruction=seg.text,
                            stage=cue.stage if cue else "Spoken Instruction",
                            cooking_stage_code=cue.cooking_stage_code if cue else "uncertain",
                            detected_action=cue.observation
                            if cue
                            else "No video frame available at this timestamp (audio-only or outside sampled frames).",
                            gesture_type=cue.gesture_type if cue else "uncertain_or_not_visible",
                            ai_interpretation=cue.ai_interpretation
                            if cue
                            else "Derived from spoken audio alone; visual confirmation unavailable.",
                            visual_cue=cue.observation if cue else None,
                            approximate_quantity=cue.approximate_quantity_cue if cue else None,
                            timestamp=ts_lbl,
                            timestamp_seconds=ts_sec,
                            frame_url=cue.frame_url if cue else None,
                            visibility=cue.visibility if cue else "not_visible",
                            duration_note=None,
                            duration_status="not_specified",
                            confidence=cue.confidence if cue else "medium",
                            uncertainty_explanation=(
                                cue.uncertainty_explanation
                                if cue
                                else "Visual gesture was not captured because no frame fell within this timestamp window."
                            ),
                        )
                    )
            else:
                for idx, sentence in enumerate(tokens[:8], start=1):
                    steps.append(
                        CookingStepSchema(
                            step_number=idx,
                            instruction=sentence,
                            spoken_instruction=sentence,
                            stage="Spoken Instruction",
                            cooking_stage_code="uncertain",
                            detected_action="No timestamped transcript segments available to align video frames accurately.",
                            gesture_type="uncertain_or_not_visible",
                            ai_interpretation="Derived from spoken audio alone; timestamp alignment unavailable.",
                            visual_cue=None,
                            approximate_quantity=None,
                            timestamp=None,
                            timestamp_seconds=None,
                            frame_url=None,
                            visibility="not_visible",
                            duration_note=None,
                            duration_status="not_specified",
                            confidence="medium",
                            uncertainty_explanation="Speech timestamps were unavailable; frame pairing skipped to avoid inaccurate alignment.",
                        )
                    )
            ingredients = _extract_heuristic_ingredients(transcript)
            uncertainties = [
                "Quantities not explicitly spoken in the recording are marked 'Not specified' or 'Needs confirmation'.",
                "Verify regional ingredient terms and gesture-derived cues before marking this recipe as Approved.",
            ]

        return StructuredRecipePayload(
            title=recipe_title,
            cook_name=cook_name,
            language=language,
            cuisine=cuisine or "Regional Indian Home Kitchen",
            category="Home Recipe",
            description=description,
            prep_time="Not specified",
            cook_time="Not specified",
            servings="Not specified",
            ingredients=ingredients,
            steps=steps,
            visual_cues=visual_cues,
            family_tips=[
                "Add personal family secrets or sensory cues (aroma, sizzle, color change) during recipe review."
            ],
            uncertainties=uncertainties,
            warnings=combined_warnings,
            transcript=transcript,
            translation=None,
            confidence_summary=ConfidenceSummarySchema(
                overall_confidence="medium" if transcript else "low",
                audio_clarity="Demo transcript parsed" if transcript else "No audio transcript detected",
                visual_clarity="Sampled frames analyzed (Demo)" if visual_cues else "No visual frames available",
                source_mode="demo",
                notes="Demo mode audio-visual simulation; configure LIVE AWS mode for real Amazon Transcribe and Bedrock.",
            ),
        )

    def translate_recipe_content(
        self,
        *,
        title: str,
        transcript: str,
        steps: list[CookingStepSchema],
        source_language: str,
        target_language: str,
    ) -> str:
        if source_language.lower() == target_language.lower():
            return transcript or "Original content is already in the requested language."

        if "गाजर" in transcript or "gajar" in transcript.lower() or "halwa" in title.lower():
            return (
                "[DEMO TRANSLATION to English] Start by washing and finely grating fresh red winter "
                "carrots into a bowl. Warm a few spoonfuls of pure ghee in a heavy kadhai, then add "
                "the grated carrots and roast gently until the color deepens and raw smell disappears. "
                "Pour in half a litre of full-cream milk and let it simmer slowly until the carrots "
                "soften completely and the milk thickens. Add sugar by taste ('andaaz se'), stir until "
                "glossy, and finish with freshly crushed cardamom and roasted dry fruits."
            )

        if "पुरण" in transcript or "puran" in transcript.lower():
            return (
                "[DEMO TRANSLATION to English] Soak chana dal and boil until soft enough to mash "
                "effortlessly between two fingers. Mix with grated jaggery over gentle heat until "
                "the puran thickens enough for a spoon to stand upright, then perfume with cardamom "
                "and nutmeg. Stuff into soft rested wheat dough, roll gently, and roast on a warm "
                "tawa brushed with pure ghee."
            )

        step_summary = " ".join(f"Step {s.step_number}: {s.instruction}" for s in steps)
        return (
            f"[DEMO TRANSLATION from {source_language} to {target_language}] "
            f"Recipe '{title}' translated summary: {step_summary or transcript}"
        )


def _build_halwa_synchronized_steps(
    segments: list[TranscriptSegment],
    visual_cues: list[VisualCueSchema],
) -> list[CookingStepSchema]:
    """Construct synchronized Audio + Visual cooking steps for Gajar Ka Halwa demo recordings."""
    base_steps = [
        {
            "keywords": ("ताज़े लाल गाजर", "कद्दूकस", "किसून", "grate"),
            "instruction": "Wash, peel, and hand-grate a large bowlful of fresh red winter carrots.",
            "spoken_fallback": "सबसे पहले ताज़े लाल गाजर धोकर छील लीजिए और कद्दूकस कर लीजिए, एक बड़ा कटोरा भर के।",
            "stage": "Preparation",
            "stage_code": "raw_ingredients",
            "action": "Observed: freshly grated bright red carrots gathered into a ceramic bowl.",
            "gesture": "handful_gesture",
            "interp": "Connects spoken 'ek bada katora' to visible bowl volume without inventing exact grams.",
            "cue": "Bright red-orange finely grated carrot strands",
            "approx_qty": "1 large bowlful (approximate)",
            "default_ts": 0.0,
            "default_conf": "high",
        },
        {
            "keywords": ("घी", "तूप", "ghee"),
            "instruction": "Warm a small amount of pure ghee in a heavy-bottomed kadhai on gentle heat.",
            "spoken_fallback": "भारी कड़ाही में थोड़ा शुद्ध घी गरम कीजिए, दो-तीन चम्मच अंदाज़ से।",
            "stage": "Ghee Heating",
            "stage_code": "heating",
            "action": "Observed: golden ghee poured from a small spoon into the heated brass kadhai.",
            "gesture": "spoon_measurement",
            "interp": "Matches spoken 'thoda shuddh ghee / do-teen chammach andaaz se' with visible spoon pour.",
            "cue": "Ghee melts into a gentle golden sheen without smoking",
            "approx_qty": "2-3 small spoonfuls (visual pour)",
            "default_ts": 10.6,
            "default_conf": "high",
        },
        {
            "keywords": ("भूनिए", "परता", "saute", "color deepens"),
            "instruction": "Sauté the grated carrots slowly until their raw aroma fades and strands soften and darken.",
            "spoken_fallback": "कद्दूकस किए गाजर डालिए और धीमी आंच पर भूनिए जब तक रंग थोड़ा गहरा न हो जाए।",
            "stage": "Color & Texture Change",
            "stage_code": "texture_change",
            "action": "Observed: carrots stirred continuously as strands turn glossy and compact in the kadhai.",
            "gesture": "stirring",
            "interp": "Confirms carrots begin softening and changing color prior to adding milk.",
            "cue": "Carrots shift from matte bright orange-red to deeper glossy crimson",
            "approx_qty": None,
            "default_ts": 16.0,
            "default_conf": "high",
        },
        {
            "keywords": ("दूध", "milk"),
            "instruction": "Pour in 1/2 litre full-cream milk and simmer slowly until the milk reduces and thickens.",
            "spoken_fallback": "जब गाजर नरम होने लगें, तब आधा लीटर फुल क्रीम दूध डालिए और दूध गाढ़ा होने तक चलाते रहिए।",
            "stage": "Liquid Reduction",
            "stage_code": "liquid_reduction",
            "action": "Observed: milk poured over softened carrots and simmered with gentle bubbling.",
            "gesture": "pouring",
            "interp": "Combines explicit spoken 'aadha litre doodh' with observed gentle simmer reduction.",
            "cue": "Gentle steam and milky reduction clinging to carrot strands",
            "approx_qty": "1/2 litre (explicitly spoken)",
            "default_ts": 22.1,
            "default_conf": "high",
        },
        {
            "keywords": ("चीनी", "साखर", "sugar"),
            "instruction": "Stir in sugar to taste only after the milk has thickened, then cook until glossy.",
            "spoken_fallback": "जब दूध लगभग सूख जाए, तब स्वादानुसार चीनी डालिए—पहले चीनी मत डालना वरना गाजर नरम नहीं होंगे।",
            "stage": "Mixing & Caramelizing",
            "stage_code": "mixing",
            "action": "Observed: sugar folded into thick halwa base as mixture turns glossy.",
            "gesture": "ingredient_addition",
            "interp": "Preserves critical timing rule: sugar added only post-reduction; exact sweetness is 'andaaz se'.",
            "cue": "Halwa pulls away cleanly from kadhai sides",
            "approx_qty": None,
            "default_ts": 34.9,
            "default_conf": "medium",
        },
        {
            "keywords": ("इलायची", "वेलची", "cardamom", "बादाम", "nuts"),
            "instruction": "Finish with a pinch of freshly crushed green cardamom and a handful of slivered nuts; serve warm.",
            "spoken_fallback": "आखिर में कुटी हुई हरी इलायची और बादाम-पिस्ता डालकर गरमा-गरम परोसिए।",
            "stage": "Final Preparation",
            "stage_code": "final_preparation",
            "action": "Observed: pinching crushed cardamom and scattering chopped pistachios/almonds on top.",
            "gesture": "pinching_gesture",
            "interp": "Hand-pinch & garnish scatter observed; exact spice/nut grams remain unspecified.",
            "cue": "Glossy amber halwa speckled with green pistachios and cardamom",
            "approx_qty": "Pinch & handful garnish (approximate)",
            "default_ts": 42.0,
            "default_conf": "high",
        },
    ]

    steps: list[CookingStepSchema] = []
    for idx, item in enumerate(base_steps, start=1):
        seg = next(
            (s for s in segments if any(kw.lower() in (s.text or "").lower() for kw in item["keywords"])),
            None,
        )
        seg_start, seg_end = get_segment_bounds(seg) if seg is not None else (None, None)
        if seg is not None and (seg_start is not None or seg_end is not None):
            cue, _delta = find_nearest_visual_cue_for_segment(
                seg_start,
                seg_end,
                visual_cues,
                max_distance_seconds=15.0,
            )
            step_anchor_ts = seg_start if seg_start is not None else seg_end
        elif visual_cues:
            cue, _delta = find_nearest_visual_cue(
                item["default_ts"],
                visual_cues,
                max_distance_seconds=15.0,
            )
            step_anchor_ts = item["default_ts"]
        else:
            cue = None
            step_anchor_ts = item["default_ts"]

        has_visual = cue is not None
        cue_sec = get_cue_timestamp_seconds(cue) if cue is not None else None
        ts_sec = cue_sec if cue_sec is not None else step_anchor_ts
        ts_lbl = (cue.timestamp if cue and cue.timestamp else None) or format_timestamp_mmss(ts_sec)

        steps.append(
            CookingStepSchema(
                step_number=idx,
                instruction=item["instruction"],
                spoken_instruction=seg.text if seg else item["spoken_fallback"],
                stage=item["stage"],
                cooking_stage_code=item["stage_code"],  # type: ignore[arg-type]
                detected_action=cue.observation if cue else "Audio-only recording or no frame within timestamp window; visual action not captured.",
                gesture_type=cue.gesture_type if cue else "uncertain_or_not_visible",  # type: ignore[arg-type]
                ai_interpretation=cue.ai_interpretation if (cue and cue.ai_interpretation) else (item["interp"] if has_visual else f"{item['interp']} (Note: inferred from audio; no video frame available)."),
                visual_cue=cue.observation if cue else item["cue"],
                approximate_quantity=cue.approximate_quantity_cue if (cue and cue.approximate_quantity_cue) else item["approx_qty"],
                timestamp=ts_lbl,
                timestamp_seconds=ts_sec,
                frame_url=cue.frame_url if cue else None,
                visibility=cue.visibility if cue else "not_visible",
                duration_note="Until visual cue reached" if idx in {3, 4} else None,
                duration_status="needs_confirmation" if idx in {3, 4} else "not_specified",
                confidence=cue.confidence if cue else "medium",  # type: ignore[arg-type]
                uncertainty_explanation=(
                    cue.uncertainty_explanation
                    if cue
                    else "Audio-only source or no video frame sampled inside this spoken timestamp window."
                ),
            )
        )
    return steps


def _extract_heuristic_ingredients(transcript: str) -> list[IngredientSchema]:
    """Extract basic culinary keywords in demo mode without ever fabricating quantities."""
    known_terms = [
        ("ghee", "Ghee"),
        ("घी", "Pure Ghee"),
        ("तूप", "Tup (Clarified Ghee)"),
        ("carrot", "Carrots"),
        ("gajar", "Red Carrots (Gajar)"),
        ("गाजर", "Red Carrots (Gajar)"),
        ("milk", "Milk"),
        ("doodh", "Full-Cream Milk"),
        ("दूध", "Milk"),
        ("sugar", "Sugar"),
        ("cheeni", "Sugar"),
        ("गुळ", "Jaggery (Gul)"),
        ("jaggery", "Jaggery"),
        ("cardamom", "Green Cardamom (Elaichi)"),
        ("elaichi", "Green Cardamom (Elaichi)"),
        ("वेलची", "Green Cardamom (Velchi)"),
        ("dal", "Lentils (Dal)"),
        ("turmeric", "Turmeric (Haldi)"),
        ("haldi", "Turmeric (Haldi)"),
        ("jeera", "Cumin Seeds (Jeera)"),
        ("cumin", "Cumin Seeds (Jeera)"),
        ("mustard", "Mustard Seeds (Rai)"),
        ("onion", "Onions"),
        ("tomato", "Tomatoes"),
        ("ginger", "Ginger"),
        ("garlic", "Garlic"),
        ("salt", "Salt"),
        ("namak", "Salt"),
        ("oil", "Cooking Oil"),
        ("water", "Water"),
    ]
    lowered = transcript.lower()
    found: list[IngredientSchema] = []
    seen: set[str] = set()
    for token, display in known_terms:
        if token in lowered and display not in seen:
            seen.add(display)
            found.append(
                IngredientSchema(
                    name=display,
                    quantity=None,
                    unit=None,
                    preparation_note="Detected in transcript (Demo Mode)",
                    confidence="medium",
                    source="audio",
                    status="not_specified",
                )
            )
    if not found:
        found.append(
            IngredientSchema(
                name="Spoken ingredients (review transcript)",
                quantity=None,
                unit=None,
                preparation_note="Confirm ingredient names and quantities manually",
                confidence="low",
                source="audio",
                status="needs_confirmation",
            )
        )
    return found


def get_ai_provider(settings: Settings) -> AIProvider:
    """Factory returning the configured AI provider for LIVE or DEMO mode."""
    if settings.is_live_mode:
        if settings.ai_provider.lower() == "bedrock":
            return BedrockAIProvider(settings)
        raise AIProviderError(f"Unsupported AI provider '{settings.ai_provider}'.")
    return DemoMockAIProvider()
