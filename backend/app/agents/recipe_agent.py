"""Strands-powered Audio-Visual Recipe Preservation Agent coordinating speech, frames, gestures, and validation."""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any

from strands import Agent
from strands.models import BedrockModel

from app.agents.tools import (
    analyze_cooking_frames,
    extract_cooking_steps,
    extract_transcript,
    generate_structured_recipe,
    identify_family_tips,
    identify_ingredients,
    synchronize_speech_and_actions,
    validate_recipe,
)
from app.config import Settings
from app.schemas.processing_schema import TranscriptSegment
from app.schemas.recipe_schema import StructuredRecipePayload, VisualCueSchema
from app.services.ai_provider import FrameObservationInput

logger = logging.getLogger(__name__)

StageCallback = Callable[[str, str, str], None]
FrameSamplerCallback = Callable[[list[TranscriptSegment]], tuple[list[FrameObservationInput], list[str]]]


class RecipeAgentError(RuntimeError):
    """Raised when the Strands recipe agent workflow fails in live mode."""


class RecipePreservationAgent:
    """
    Coordinates the multi-tool audio-visual recipe extraction pipeline using Strands Agents.

    - Extracts speech transcript with timestamps first.
    - Invokes speech-aligned video frame sampling around spoken timestamps.
    - Analyzes sampled frames for cooking gestures & stages.
    - Synchronizes speech + visual evidence + context into validated structured instructions.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(
        self,
        *,
        job_id: str,
        storage_key: str,
        media_format: str,
        media_kind: str,
        recipe_title: str,
        cook_name: str | None,
        language: str,
        cuisine: str | None,
        description: str | None,
        has_audio: bool,
        media_duration_seconds: float | None = None,
        sampled_frames: list[FrameObservationInput] | None = None,
        frame_sampler: FrameSamplerCallback | None = None,
        pre_warnings: list[str] | None = None,
        on_stage: StageCallback | None = None,
    ) -> tuple[StructuredRecipePayload, str, list[TranscriptSegment], str | None]:
        """Execute all extraction, synchronization, analysis, synthesis, and validation stages."""
        warnings = list(pre_warnings or [])

        # Stage 3: Transcribing conversation (preserving segment timestamps)
        if on_stage:
            on_stage(
                "transcribing_conversation",
                "in_progress",
                "Transcribing spoken cooking story with timestamps..."
                if self.settings.is_live_mode
                else "Generating timestamped DEMO transcript from fixture...",
            )

        transcript_result = extract_transcript(
            job_id=job_id,
            storage_key=storage_key,
            media_format=media_format,
            language=language,
            recipe_title=recipe_title,
            has_audio=has_audio,
            media_duration_seconds=media_duration_seconds,
        )
        transcript_text = transcript_result.get("transcript", "")
        segments = [TranscriptSegment.model_validate(s) for s in transcript_result.get("segments", [])]
        transcription_job_name = transcript_result.get("transcription_job_name")
        warnings.extend(transcript_result.get("warnings", []))

        if on_stage:
            on_stage(
                "transcribing_conversation",
                "completed",
                f"Captured {len(segments)} timestamped speech segment(s)."
                if transcript_text
                else "Completed with missing audio warning.",
            )

        # Stage 4: Sample frames around speech timestamps (if video) & analyze gestures/stages
        if on_stage:
            on_stage(
                "analyzing_cooking_visuals",
                "in_progress",
                "Sampling video frames around speech timestamps & analyzing cooking gestures...",
            )

        active_frames: list[FrameObservationInput] = list(sampled_frames or [])
        if frame_sampler is not None:
            sampled_by_speech, sampler_warnings = frame_sampler(segments)
            active_frames.extend(sampled_by_speech)
            warnings.extend(sampler_warnings)

        frame_records = [
            {
                "timestamp": frame.timestamp_label,
                "timestamp_seconds": frame.timestamp_seconds,
                "path": str(frame.path),
                "frame_url": frame.frame_url,
                "spoken_context": frame.spoken_context,
                "brightness_score": frame.brightness_score,
                "blur_score": frame.blur_score,
                "quality_warning": frame.quality_warning,
            }
            for frame in active_frames
        ]
        vision_result = analyze_cooking_frames(
            frame_records_json=json.dumps(frame_records, ensure_ascii=False),
            recipe_title=recipe_title,
            language=language,
        )
        visual_cues = [
            VisualCueSchema.model_validate(cue) for cue in vision_result.get("visual_cues", [])
        ]
        warnings.extend(vision_result.get("warnings", []))

        if on_stage:
            on_stage(
                "analyzing_cooking_visuals",
                "completed" if active_frames else "skipped",
                f"Analyzed {len(visual_cues)} visual gesture & stage observation(s)."
                if active_frames
                else "Audio-only upload; visual frame & gesture analysis skipped.",
            )

        # Stage 5: Synchronize speech & actions + extract ingredients & family tips
        if on_stage:
            on_stage(
                "extracting_ingredients",
                "in_progress",
                "Synchronizing speech segments with gestures and extracting ingredients...",
            )

        cues_json = json.dumps([c.model_dump() for c in visual_cues], ensure_ascii=False)
        segments_json = json.dumps([s.model_dump() for s in segments], ensure_ascii=False)

        sync_result = synchronize_speech_and_actions(
            segments_json=segments_json,
            visual_cues_json=cues_json,
        )
        sync_json = json.dumps(sync_result, ensure_ascii=False)
        hint_ingredients = identify_ingredients(transcript=transcript_text, visual_cues_json=cues_json)
        hint_steps = extract_cooking_steps(
            transcript=transcript_text,
            visual_cues_json=cues_json,
            segments_json=segments_json,
        )
        hint_tips = identify_family_tips(transcript=transcript_text)

        if on_stage:
            on_stage(
                "extracting_ingredients",
                "completed",
                f"Synchronized {len(sync_result.get('synchronized_events', []))} moment(s), "
                f"{len(sync_result.get('frame_to_segment_matches', []))} frame match(es), and "
                f"{len(hint_ingredients.get('ingredients', []))} ingredient signal(s).",
            )

        # Stage 6: Multimodal Recipe Generation
        if on_stage:
            on_stage(
                "generating_recipe",
                "in_progress",
                "Orchestrating Strands Audio-Visual Recipe Agent with Amazon Bedrock..."
                if self.settings.is_live_mode
                else "Synthesizing synchronized audio-visual recipe via Demo AI Provider...",
            )

        if self.settings.is_live_mode:
            generated_dict = self._run_live_strands_agent(
                recipe_title=recipe_title,
                cook_name=cook_name,
                language=language,
                cuisine=cuisine,
                description=description,
                transcript=transcript_text,
                segments_json=segments_json,
                cues_json=cues_json,
                visual_cues=visual_cues,
                sync_json=sync_json,
                warnings=warnings,
                hint_ingredients=hint_ingredients,
                hint_steps=hint_steps,
                hint_tips=hint_tips,
            )
        else:
            generated_dict = generate_structured_recipe(
                recipe_title=recipe_title,
                cook_name=cook_name,
                language=language,
                cuisine=cuisine,
                description=description,
                transcript=transcript_text,
                visual_cues_json=cues_json,
                warnings_json=json.dumps(warnings, ensure_ascii=False),
                transcript_segments_json=segments_json,
                synchronized_events_json=sync_json,
            )

        if on_stage:
            on_stage("generating_recipe", "completed", "Audio-visual recipe synthesized.")

        # Stage 7: Validation against anti-hallucination & visibility accuracy rules
        if on_stage:
            on_stage(
                "preparing_final_recipe",
                "in_progress",
                "Validating gesture visibility honesty, quantities, and confidence badges...",
            )

        validated_dict = validate_recipe(recipe_json=json.dumps(generated_dict, ensure_ascii=False))
        final_payload = StructuredRecipePayload.model_validate(validated_dict)

        if on_stage:
            on_stage("preparing_final_recipe", "completed", "Synchronized timeline ready for review.")

        return final_payload, transcript_text, segments, transcription_job_name

    def _run_live_strands_agent(
        self,
        *,
        recipe_title: str,
        cook_name: str | None,
        language: str,
        cuisine: str | None,
        description: str | None,
        transcript: str,
        segments_json: str,
        cues_json: str,
        visual_cues: list[VisualCueSchema],
        sync_json: str,
        warnings: list[str],
        hint_ingredients: dict[str, Any],
        hint_steps: dict[str, Any],
        hint_tips: dict[str, Any],
    ) -> dict[str, Any]:
        """Run Strands Agent backed by Amazon BedrockModel in LIVE mode."""
        try:
            model = BedrockModel(
                region_name=self.settings.aws_region,
                model_id=self.settings.bedrock_model_id,
                max_tokens=self.settings.bedrock_max_tokens,
                temperature=0.2,
            )
            agent = Agent(
                model=model,
                # Do not expose filesystem or AWS tools to model-generated arguments.
                tools=[identify_ingredients, extract_cooking_steps, identify_family_tips],
                system_prompt=(
                    "You are the Andaaz Se Audio-Visual Cooking Understanding Agent. "
                    "Connect what the cook says (speech segments) with what they visibly do "
                    "(gestures, pouring, stirring, pinching, stage changes). NEVER invent exact "
                    "quantities or claim to see invisible gestures. Distinguish observed actions "
                    "from AI interpretations and preserve exact frame_url & timestamps."
                ),
                callback_handler=None,
            )
            prompt = (
                f"Create the validated Audio-Visual structured recipe for '{recipe_title}'.\n"
                f"Cook Name: {cook_name or 'Not specified'}\n"
                f"Language: {language}\n"
                f"Cuisine: {cuisine or 'Traditional Indian'}\n"
                f"User Description: {description or 'None'}\n\n"
                f"(A) Full Transcript:\n{transcript or '[No transcript available]'}\n\n"
                f"(A) Timestamped Segments:\n{segments_json}\n\n"
                f"(B) Visual Frame & Gesture Observations:\n{cues_json}\n\n"
                f"(A+B) Pre-Aligned Speech-Action Pairs:\n{sync_json}\n\n"
                f"Preliminary Ingredient Signals:\n{json.dumps(hint_ingredients, ensure_ascii=False)}\n\n"
                f"Preliminary Step Signals:\n{json.dumps(hint_steps, ensure_ascii=False)}\n\n"
                f"Preliminary Family Tip Signals:\n{json.dumps(hint_tips, ensure_ascii=False)}\n\n"
                f"Existing Warnings:\n{json.dumps(warnings, ensure_ascii=False)}"
            )
            result = agent(prompt, structured_output_model=StructuredRecipePayload)
            if result.structured_output is not None:
                payload = StructuredRecipePayload.model_validate(result.structured_output.model_dump())
                payload.transcript = transcript
                payload.confidence_summary.source_mode = "live"
                if not payload.visual_cues and visual_cues:
                    payload.visual_cues = visual_cues
                for w in warnings:
                    if w not in payload.warnings:
                        payload.warnings.append(w)
                return payload.model_dump()
        except Exception as exc:
            logger.warning(
                "Strands structured_output invocation failed, falling back to direct Bedrock JSON synthesis: %s",
                exc,
            )

        try:
            return generate_structured_recipe(
                recipe_title=recipe_title,
                cook_name=cook_name,
                language=language,
                cuisine=cuisine,
                description=description,
                transcript=transcript,
                visual_cues_json=cues_json,
                warnings_json=json.dumps(warnings, ensure_ascii=False),
                transcript_segments_json=segments_json,
                synchronized_events_json=sync_json,
            )
        except Exception as exc:
            raise RecipeAgentError(f"Live recipe generation failed on Amazon Bedrock: {exc}") from exc
