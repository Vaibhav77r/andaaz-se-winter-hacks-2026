"""Modular Strands Agent tools for Andaaz Se audio-visual recipe preservation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from strands import tool

from app.config import get_settings
from app.schemas.processing_schema import TranscriptSegment
from app.schemas.recipe_schema import (
    IngredientSchema,
    StructuredRecipePayload,
    VisualCueSchema,
)
from app.services.ai_provider import FrameObservationInput, get_ai_provider
from app.services.transcription_service import TranscriptionService
from app.services.vision_service import VisionService
from app.utils.sync_utils import (
    find_nearest_visual_cue,
    find_nearest_visual_cue_for_segment,
    format_timestamp_mmss,
    get_cue_timestamp_seconds,
    get_segment_bounds,
    get_segment_midpoint,
    get_segment_text,
    match_timestamp_to_nearest_segment,
)


@tool
def extract_transcript(
    job_id: str,
    storage_key: str,
    media_format: str,
    language: str,
    recipe_title: str,
    has_audio: bool = True,
    media_duration_seconds: float | None = None,
) -> dict[str, Any]:
    """
    Extract speech transcript with preserved timestamps from uploaded audio or extracted video audio.

    Uses Amazon Transcribe in LIVE mode and clearly labeled fixtures in DEMO mode.
    """
    settings = get_settings()
    service = TranscriptionService(settings)
    result = service.transcribe_media(
        job_id=job_id,
        s3_key=storage_key,
        media_format=media_format,
        language=language,
        recipe_title=recipe_title,
        has_audio=has_audio,
        media_duration_seconds=media_duration_seconds,
    )
    return {
        "transcript": result.transcript,
        "segments": [seg.model_dump() for seg in result.segments],
        "transcription_job_name": result.transcription_job_name,
        "warnings": result.warnings,
    }


@tool
def analyze_cooking_frames(
    frame_records_json: str,
    recipe_title: str,
    language: str,
) -> dict[str, Any]:
    """
    Analyze sampled video frames or food images for gestures, cooking stages, and visual cues.

    frame_records_json expects a JSON array of objects:
    [{"timestamp": "00:10", "timestamp_seconds": 10.0, "path": "...", "frame_url": "...", "spoken_context": "..."}].
    """
    settings = get_settings()
    records = json.loads(frame_records_json or "[]")
    frame_inputs: list[FrameObservationInput] = [
        FrameObservationInput(
            timestamp_label=item.get("timestamp"),
            path=Path(item["path"]),
            timestamp_seconds=item.get("timestamp_seconds"),
            frame_url=item.get("frame_url"),
            spoken_context=item.get("spoken_context"),
            brightness_score=item.get("brightness_score"),
            blur_score=item.get("blur_score"),
            quality_warning=item.get("quality_warning"),
        )
        for item in records
        if item.get("path")
    ]
    vision = VisionService(settings)
    cues, warnings = vision.analyze_frames(
        frame_paths=frame_inputs,
        recipe_title=recipe_title,
        language=language,
    )
    return {
        "visual_cues": [cue.model_dump() for cue in cues],
        "warnings": warnings,
    }


@tool
def synchronize_speech_and_actions(
    segments_json: str,
    visual_cues_json: str,
    max_alignment_gap_seconds: float = 15.0,
) -> dict[str, Any]:
    """
    Align every extracted video frame to its nearest transcript segment by actual timestamp,
    and pair each timestamped speech segment with its nearest visual cue within tolerance.

    Never falls back to list position when timestamps are missing or out of range.
    """
    segments = [TranscriptSegment.model_validate(s) for s in json.loads(segments_json or "[]")]
    cues = [VisualCueSchema.model_validate(c) for c in json.loads(visual_cues_json or "[]")]

    # 1. Match EVERY extracted frame/cue to its nearest transcript segment using its actual timestamp
    frame_to_segment_matches: list[dict[str, Any]] = []
    for frame_idx, cue in enumerate(cues, start=1):
        cue_sec = get_cue_timestamp_seconds(cue)
        seg_idx, nearest_seg, delta_sec = match_timestamp_to_nearest_segment(
            cue_sec,
            segments,
        )
        seg_start, seg_end = get_segment_bounds(nearest_seg) if nearest_seg is not None else (None, None)
        frame_to_segment_matches.append(
            {
                "frame_index": frame_idx,
                "frame_url": cue.frame_url,
                "frame_timestamp": cue.timestamp or format_timestamp_mmss(cue_sec),
                "frame_timestamp_seconds": cue_sec,
                "cooking_stage": cue.stage,
                "cooking_stage_code": cue.cooking_stage_code,
                "gesture_type": cue.gesture_type,
                "visibility": cue.visibility,
                "matched_segment_index": seg_idx,
                "matched_segment_text": get_segment_text(nearest_seg) if nearest_seg is not None else None,
                "segment_start_seconds": seg_start,
                "segment_end_seconds": seg_end,
                "timestamp_delta_seconds": delta_sec,
            }
        )

    # 2. Build segment-level synchronized events using actual timestamp proximity (never index fallback)
    aligned_pairs: list[dict[str, Any]] = []
    if segments:
        for idx, seg in enumerate(segments, start=1):
            seg_start, seg_end = get_segment_bounds(seg)
            seg_mid = get_segment_midpoint(seg)
            matched_cue, delta_sec = find_nearest_visual_cue_for_segment(
                seg_start,
                seg_end,
                cues,
                max_distance_seconds=max_alignment_gap_seconds,
            )
            cue_sec = get_cue_timestamp_seconds(matched_cue) if matched_cue else None
            # Preserve actual video frame timestamp when matched; otherwise preserve actual speech timestamp
            display_ts = (
                (matched_cue.timestamp or format_timestamp_mmss(cue_sec))
                if matched_cue is not None
                else format_timestamp_mmss(seg_start if seg_start is not None else seg_mid)
            )
            display_ts_sec = (
                cue_sec if (matched_cue is not None and cue_sec is not None) else (seg_start if seg_start is not None else seg_mid)
            )
            aligned_pairs.append(
                {
                    "index": idx,
                    "timestamp": display_ts,
                    "timestamp_seconds": display_ts_sec,
                    "frame_timestamp_seconds": cue_sec,
                    "segment_start_seconds": seg_start,
                    "segment_end_seconds": seg_end,
                    "timestamp_delta_seconds": delta_sec,
                    "spoken_instruction": seg.text,
                    "detected_action": (
                        matched_cue.observation
                        if matched_cue
                        else "No matching video frame visible at this spoken moment."
                    ),
                    "gesture_type": (
                        matched_cue.gesture_type
                        if matched_cue
                        else "uncertain_or_not_visible"
                    ),
                    "cooking_stage": matched_cue.stage if matched_cue else "Uncertain",
                    "cooking_stage_code": (
                        matched_cue.cooking_stage_code if matched_cue else "uncertain"
                    ),
                    "ai_interpretation": (
                        matched_cue.ai_interpretation
                        if matched_cue
                        else "Derived from spoken audio only without visual frame confirmation."
                    ),
                    "frame_url": matched_cue.frame_url if matched_cue else None,
                    "visibility": matched_cue.visibility if matched_cue else "not_visible",
                    "confidence": matched_cue.confidence if matched_cue else "medium",
                    "uncertainty_explanation": (
                        matched_cue.uncertainty_explanation
                        if matched_cue
                        else "Visual gesture could not be observed because no frame was sampled within the matching timestamp window."
                    ),
                }
            )
    elif cues:
        for idx, cue in enumerate(cues, start=1):
            cue_sec = get_cue_timestamp_seconds(cue)
            aligned_pairs.append(
                {
                    "index": idx,
                    "timestamp": cue.timestamp or format_timestamp_mmss(cue_sec),
                    "timestamp_seconds": cue_sec,
                    "frame_timestamp_seconds": cue_sec,
                    "segment_start_seconds": None,
                    "segment_end_seconds": None,
                    "timestamp_delta_seconds": None,
                    "spoken_instruction": None,
                    "detected_action": cue.observation,
                    "gesture_type": cue.gesture_type,
                    "cooking_stage": cue.stage,
                    "cooking_stage_code": cue.cooking_stage_code,
                    "ai_interpretation": cue.ai_interpretation,
                    "frame_url": cue.frame_url,
                    "visibility": cue.visibility,
                    "confidence": cue.confidence,
                    "uncertainty_explanation": cue.uncertainty_explanation
                    or "No spoken audio aligned with this visual frame.",
                }
            )

    return {
        "synchronized_events": aligned_pairs,
        "frame_to_segment_matches": frame_to_segment_matches,
    }


@tool
def identify_ingredients(transcript: str, visual_cues_json: str = "[]") -> dict[str, Any]:
    """
    Identify spoken and visually observed ingredients while never fabricating omitted quantities.
    """
    visual_cues = [VisualCueSchema.model_validate(c) for c in json.loads(visual_cues_json or "[]")]
    lowered = f"{transcript} {' '.join(c.observation for c in visual_cues)}".lower()

    culinary_map = [
        ("carrot", "Carrots", "both"),
        ("gajar", "Red Carrots (Gajar)", "both"),
        ("गाजर", "Red Carrots (Gajar)", "audio"),
        ("ghee", "Pure Ghee", "audio"),
        ("घी", "Pure Ghee", "audio"),
        ("तूप", "Sajuk Tup (Clarified Ghee)", "audio"),
        ("milk", "Full-Cream Milk", "audio"),
        ("दूध", "Full-Cream Milk", "audio"),
        ("sugar", "Sugar", "audio"),
        ("चीनी", "Sugar (Cheeni)", "audio"),
        ("साखर", "Sugar (Sakhar)", "audio"),
        ("jaggery", "Jaggery (Gul)", "audio"),
        ("गुळ", "Jaggery (Gul)", "audio"),
        ("cardamom", "Green Cardamom (Elaichi)", "audio"),
        ("elaichi", "Green Cardamom (Elaichi)", "audio"),
        ("इलायची", "Green Cardamom (Elaichi)", "audio"),
        ("वेलची", "Green Cardamom (Velchi)", "audio"),
        ("dry fruit", "Almonds, Cashews & Pistachios", "both"),
        ("बादाम", "Almonds & Pistachios", "both"),
        ("chana dal", "Split Chickpeas (Chana Dal)", "audio"),
        ("turmeric", "Turmeric (Haldi)", "audio"),
        ("cumin", "Cumin Seeds (Jeera)", "audio"),
        ("mustard", "Mustard Seeds (Rai)", "audio"),
        ("salt", "Salt", "audio"),
    ]

    extracted: list[dict[str, Any]] = []
    seen: set[str] = set()
    for keyword, name, source in culinary_map:
        if keyword in lowered and name not in seen:
            seen.add(name)
            qty, unit, status = _match_explicit_quantity(transcript, keyword)
            extracted.append(
                IngredientSchema(
                    name=name,
                    quantity=qty,
                    unit=unit,
                    preparation_note=None,
                    confidence="high" if qty else "medium",
                    source=source,  # type: ignore[arg-type]
                    status=status,  # type: ignore[arg-type]
                ).model_dump()
            )

    return {"ingredients": extracted}


@tool
def extract_cooking_steps(
    transcript: str,
    visual_cues_json: str = "[]",
    segments_json: str = "[]",
) -> dict[str, Any]:
    """
    Segment conversational cooking instructions into chronological steps linked to visual cues
    by actual timestamp proximity (never blind list-position pairing).
    """
    cues = [VisualCueSchema.model_validate(c) for c in json.loads(visual_cues_json or "[]")]
    segments = [TranscriptSegment.model_validate(s) for s in json.loads(segments_json or "[]")]

    steps = []
    if segments:
        for idx, seg in enumerate(segments[:12], start=1):
            seg_start, seg_end = get_segment_bounds(seg)
            matched_cue, _delta = find_nearest_visual_cue_for_segment(
                seg_start,
                seg_end,
                cues,
                max_distance_seconds=15.0,
            )
            cue_sec = get_cue_timestamp_seconds(matched_cue) if matched_cue else None
            ts_sec = cue_sec if cue_sec is not None else seg_start
            ts_lbl = (matched_cue.timestamp if matched_cue else None) or format_timestamp_mmss(ts_sec)
            steps.append(
                {
                    "step_number": idx,
                    "instruction": seg.text,
                    "spoken_instruction": seg.text,
                    "stage": matched_cue.stage if matched_cue else "Cooking Step",
                    "cooking_stage_code": matched_cue.cooking_stage_code if matched_cue else "uncertain",
                    "detected_action": matched_cue.observation if matched_cue else "Not visible",
                    "gesture_type": matched_cue.gesture_type if matched_cue else "uncertain_or_not_visible",
                    "ai_interpretation": matched_cue.ai_interpretation if matched_cue else None,
                    "visual_cue": matched_cue.observation if matched_cue else None,
                    "approximate_quantity": matched_cue.approximate_quantity_cue if matched_cue else None,
                    "timestamp": ts_lbl,
                    "timestamp_seconds": ts_sec,
                    "frame_url": matched_cue.frame_url if matched_cue else None,
                    "visibility": matched_cue.visibility if matched_cue else "not_visible",
                    "duration_note": None,
                    "duration_status": "not_specified",
                    "confidence": matched_cue.confidence if matched_cue else "medium",
                    "uncertainty_explanation": (
                        matched_cue.uncertainty_explanation
                        if matched_cue
                        else "Visual observation unavailable within this spoken timestamp window."
                    ),
                }
            )
        return {"steps": steps}

    clauses = [
        part.strip()
        for part in re.split(r"[.\n।]+", transcript or "")
        if len(part.strip()) > 6
    ]
    for idx, clause in enumerate(clauses[:12], start=1):
        steps.append(
            {
                "step_number": idx,
                "instruction": clause,
                "spoken_instruction": clause,
                "stage": "Cooking Step",
                "cooking_stage_code": "uncertain",
                "detected_action": "Not visible — transcript segment timestamps unavailable for frame matching.",
                "gesture_type": "uncertain_or_not_visible",
                "ai_interpretation": None,
                "visual_cue": None,
                "approximate_quantity": None,
                "timestamp": None,
                "timestamp_seconds": None,
                "frame_url": None,
                "visibility": "not_visible",
                "duration_note": None,
                "duration_status": "not_specified",
                "confidence": "medium",
                "uncertainty_explanation": "Segment timestamps were missing; frame pairing skipped to avoid incorrect alignment.",
            }
        )
    return {"steps": steps}


@tool
def identify_family_tips(transcript: str) -> dict[str, Any]:
    """
    Extract verbal family secrets, sensory cues, and traditional cautions from the transcript.
    """
    tips: list[str] = []
    for sentence in re.split(r"[.\n।]+", transcript or ""):
        s = sentence.strip()
        lowered = s.lower()
        if any(
            cue in lowered
            for cue in (
                "slow",
                "धीमी",
                "मंद",
                "color",
                "रंग",
                "soft",
                "नरम",
                "मऊ",
                "andaaz",
                "अंदाज़",
                "वरना",
                "tip",
                "always",
                "never",
                "मत डालना",
            )
        ):
            tips.append(s)
    return {"family_tips": tips[:6]}


@tool
def generate_structured_recipe(
    recipe_title: str,
    cook_name: str | None,
    language: str,
    cuisine: str | None,
    description: str | None,
    transcript: str,
    visual_cues_json: str = "[]",
    warnings_json: str = "[]",
    transcript_segments_json: str = "[]",
    synchronized_events_json: str = "[]",
) -> dict[str, Any]:
    """
    Synthesize a complete synchronized audio-visual recipe payload using the configured AI provider.
    """
    settings = get_settings()
    provider = get_ai_provider(settings)
    cues = [VisualCueSchema.model_validate(c) for c in json.loads(visual_cues_json or "[]")]
    warnings = json.loads(warnings_json or "[]")
    segments = [
        TranscriptSegment.model_validate(s)
        for s in json.loads(transcript_segments_json or "[]")
    ]
    sync_data = json.loads(synchronized_events_json or "{}")
    sync_events = sync_data.get("synchronized_events") if isinstance(sync_data, dict) else sync_data
    payload = provider.generate_structured_recipe(
        recipe_title=recipe_title,
        cook_name=cook_name,
        language=language,
        cuisine=cuisine,
        description=description,
        transcript=transcript,
        transcript_segments=segments,
        visual_cues=cues,
        warnings=warnings,
        synchronized_events=sync_events if isinstance(sync_events, list) else None,
    )
    return payload.model_dump()


@tool
def validate_recipe(recipe_json: str) -> dict[str, Any]:
    """
    Validate a generated recipe JSON against Andaaz Se anti-hallucination and gesture visibility rules.
    """
    raw = json.loads(recipe_json)
    payload = StructuredRecipePayload.model_validate(raw)

    uncertainties = list(payload.uncertainties)
    for ing in payload.ingredients:
        if ing.quantity is None and ing.status == "explicitly_mentioned":
            ing.status = "not_specified"
        if ing.status in {"not_specified", "needs_confirmation"}:
            note = f"Quantity for '{ing.name}' was not explicitly measured in the recording."
            if note not in uncertainties:
                uncertainties.append(note)

    # Keep every linked step locked to its actual visual cue timestamp
    cue_by_frame = {c.frame_url: c for c in payload.visual_cues if c.frame_url}
    for step in payload.steps:
        if step.frame_url and step.frame_url in cue_by_frame:
            linked_cue = cue_by_frame[step.frame_url]
            if linked_cue.timestamp_seconds is not None:
                step.timestamp_seconds = linked_cue.timestamp_seconds
                step.timestamp = linked_cue.timestamp or format_timestamp_mmss(linked_cue.timestamp_seconds)
        if step.visibility in {"uncertain", "not_visible"} and not step.uncertainty_explanation:
            step.uncertainty_explanation = (
                "Cooking gesture was unclear or outside visible frames; confirm directly."
            )
        if step.visibility in {"uncertain", "not_visible"} and step.confidence == "high":
            # Never claim high visual confidence when visibility is uncertain/invisible
            step.confidence = "medium"

    if not payload.transcript.strip() and not any("transcript" in w.lower() for w in payload.warnings):
        payload.warnings.append(
            "No spoken transcript was available; verify ingredients and steps manually."
        )

    payload.uncertainties = uncertainties
    return payload.model_dump()


def _segment_midpoint(seg: TranscriptSegment) -> float | None:
    return get_segment_midpoint(seg)


def _seconds_to_mmss(seconds: float | None) -> str | None:
    return format_timestamp_mmss(seconds)


def _find_nearest_cue(
    target_sec: float | None,
    cues: list[VisualCueSchema],
    max_distance_seconds: float = 15.0,
) -> VisualCueSchema | None:
    cue, _delta = find_nearest_visual_cue(target_sec, cues, max_distance_seconds=max_distance_seconds)
    return cue


def _match_explicit_quantity(transcript: str, keyword: str) -> tuple[str | None, str | None, str]:
    """Look for clear explicit measurements near an ingredient keyword without inventing numbers."""
    lowered = transcript.lower()
    if keyword in {"milk", "दूध"} and ("half a litre" in lowered or "आधा लीटर" in lowered or "अर्धा लिटर" in lowered):
        return "1/2", "litre", "explicitly_mentioned"
    if keyword in {"ghee", "घी"} and ("two to three" in lowered or "दो-तीन चम्मच" in lowered):
        return "2-3", "spoonfuls (approximate)", "ai_estimated"
    return None, None, "not_specified"


ALL_RECIPE_AGENT_TOOLS = [
    extract_transcript,
    analyze_cooking_frames,
    synchronize_speech_and_actions,
    identify_ingredients,
    extract_cooking_steps,
    identify_family_tips,
    generate_structured_recipe,
    validate_recipe,
]
