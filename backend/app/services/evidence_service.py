"""Database-backed service for CookingEvents, Family Recipe Memory, Frames, Transcript, and Verification."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import asc
from sqlalchemy.orm import Session

from app.config import Settings
from app.models.cooking_event import CookingEvent
from app.models.family_memory import FamilyMemory
from app.models.processing_job import ProcessingJob
from app.models.recipe import Recipe
from app.schemas.recipe_schema import (
    CookingEventResponse,
    CookingEventUpdateRequest,
    FamilyMemoryResponse,
    FamilyMemoryUpdateRequest,
    FrameMetadataItem,
    RecipeTranscriptResponse,
    RecipeVerifyRequest,
    TimelineResponse,
)
from app.services.video_service import assess_frame_quality
from app.utils.language_utils import extract_cultural_expressions
from app.utils.sync_utils import (
    format_timestamp_mmss,
    get_segment_bounds,
    get_segment_text,
    match_timestamp_to_nearest_segment,
    parse_timestamp_seconds,
)


def _infer_primary_ingredient(text: str) -> str | None:
    lowered = (text or "").lower()
    mapping = [
        (("carrot", "gajar", "गाजर"), "Carrots (Gajar)"),
        (("ghee", "घी", "तूप"), "Ghee"),
        (("milk", "doodh", "दूध"), "Milk"),
        (("sugar", "cheeni", "साखर"), "Sugar"),
        (("jaggery", "gul", "गूळ"), "Jaggery (Gul)"),
        (("cardamom", "elaichi", "वेलची", "इलायची"), "Green Cardamom (Elaichi)"),
        (("pistachio", "almond", "dry fruit", "बादाम", "पिस्ता"), "Dry Fruits"),
        (("chana dal", "हरभरा डाळ"), "Chana Dal"),
        (("toor dal", "dal"), "Toor Dal"),
        (("salt", "namak"), "Salt"),
        (("hing", "asafoetida"), "Hing (Asafoetida)"),
        (("cumin", "jeera"), "Cumin Seeds (Jeera)"),
    ]
    for keywords, label in mapping:
        if any(k in lowered for k in keywords):
            return label
    return None


def _derive_verification_status(step: dict[str, Any]) -> str:
    vis = step.get("visibility") or "uncertain"
    dur_status = step.get("duration_status") or "not_specified"
    if dur_status == "explicitly_mentioned":
        return "explicit"
    if vis == "clearly_visible":
        return "visually_observed"
    return "needs_confirmation"


def _derive_source(step: dict[str, Any]) -> str:
    has_speech = bool((step.get("spoken_instruction") or "").strip())
    has_visual = bool(step.get("frame_url")) and (step.get("visibility") in {"clearly_visible", "partially_visible"})
    if has_speech and has_visual:
        return "both"
    if has_visual:
        return "visual"
    return "audio"


def sync_cooking_events_from_recipe(db: Session, recipe: Recipe, replace: bool = False) -> list[CookingEvent]:
    """Synchronize persisted CookingEvent rows from recipe.instructions_json."""
    existing = (
        db.query(CookingEvent)
        .filter(CookingEvent.recipe_id == recipe.id)
        .order_by(asc(CookingEvent.event_index))
        .all()
    )
    if existing and not replace:
        return existing

    if replace and existing:
        for ev in existing:
            db.delete(ev)
        db.flush()

    steps = json.loads(recipe.instructions_json or "[]")
    created: list[CookingEvent] = []
    for idx, step in enumerate(steps, start=1):
        combined_text = f"{step.get('instruction') or ''} {step.get('spoken_instruction') or ''}"
        event = CookingEvent(
            id=f"{recipe.id[:8]}-ev-{idx}-{uuid.uuid4().hex[:6]}",
            recipe_id=recipe.id,
            event_index=idx,
            timestamp=step.get("timestamp"),
            timestamp_seconds=step.get("timestamp_seconds"),
            transcript=step.get("spoken_instruction") or step.get("instruction"),
            translated_transcript=step.get("instruction") if recipe.language.lower() != "english" else step.get("spoken_instruction"),
            detected_action=step.get("detected_action") or step.get("stage") or "Cooking action",
            gesture_type=step.get("gesture_type"),
            ingredient=_infer_primary_ingredient(combined_text),
            quantity_description=step.get("approximate_quantity"),
            visual_evidence=step.get("detected_action") or step.get("visual_cue"),
            frame_url=step.get("frame_url"),
            cooking_stage=step.get("stage"),
            visual_cue=step.get("visual_cue"),
            ai_interpretation=step.get("ai_interpretation") or step.get("instruction"),
            confidence=step.get("confidence") or "medium",
            source=_derive_source(step),
            verification_status=_derive_verification_status(step),
            visibility=step.get("visibility") or "uncertain",
            uncertainty=step.get("uncertainty_explanation"),
            user_edited=False,
        )
        db.add(event)
        created.append(event)

    db.commit()
    for ev in created:
        db.refresh(ev)
    return created


def event_to_response(event: CookingEvent) -> CookingEventResponse:
    return CookingEventResponse(
        id=event.id,
        recipe_id=event.recipe_id,
        event_index=event.event_index,
        timestamp=event.timestamp,
        timestamp_seconds=event.timestamp_seconds,
        transcript=event.transcript,
        translated_transcript=event.translated_transcript,
        detected_action=event.detected_action,
        gesture_type=event.gesture_type,
        ingredient=event.ingredient,
        quantity_description=event.quantity_description,
        visual_evidence=event.visual_evidence,
        frame_url=event.frame_url,
        cooking_stage=event.cooking_stage,
        visual_cue=event.visual_cue,
        ai_interpretation=event.ai_interpretation,
        confidence=event.confidence if event.confidence in {"high", "medium", "low"} else "medium",  # type: ignore[arg-type]
        source=event.source if event.source in {"audio", "visual", "both", "user"} else "both",  # type: ignore[arg-type]
        verification_status=(
            event.verification_status
            if event.verification_status in {"explicit", "visually_observed", "needs_confirmation"}
            else "needs_confirmation"
        ),  # type: ignore[arg-type]
        visibility=(
            event.visibility
            if event.visibility in {"clearly_visible", "partially_visible", "uncertain", "not_visible"}
            else "uncertain"
        ),  # type: ignore[arg-type]
        uncertainty=event.uncertainty,
        user_edited=event.user_edited,
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def list_cooking_events(db: Session, recipe: Recipe) -> list[CookingEventResponse]:
    events = sync_cooking_events_from_recipe(db, recipe, replace=False)
    return [event_to_response(ev) for ev in events]


def update_cooking_event_record(
    db: Session,
    recipe: Recipe,
    event_id: str,
    payload: CookingEventUpdateRequest,
) -> CookingEventResponse | None:
    """Update a specific CookingEvent in DB and mirror edited fields back to recipe.instructions_json."""
    sync_cooking_events_from_recipe(db, recipe, replace=False)
    event = (
        db.query(CookingEvent)
        .filter(CookingEvent.id == event_id, CookingEvent.recipe_id == recipe.id)
        .first()
    )
    if not event:
        return None

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(event, field, value)

    event.user_edited = True
    event.source = "user"
    if "verification_status" not in updates:
        event.verification_status = "explicit"
    event.updated_at = datetime.now(timezone.utc)
    db.add(event)

    # Mirror corrections into recipe.instructions_json so Review, PDF, and Details stay unified
    steps = json.loads(recipe.instructions_json or "[]")
    target_idx = event.event_index - 1
    if 0 <= target_idx < len(steps):
        step = steps[target_idx]
        if event.transcript is not None:
            step["spoken_instruction"] = event.transcript
        if event.ai_interpretation is not None:
            step["ai_interpretation"] = event.ai_interpretation
            if payload.ai_interpretation is not None:
                step["instruction"] = event.ai_interpretation
        if event.detected_action is not None:
            step["detected_action"] = event.detected_action
        if event.gesture_type is not None:
            step["gesture_type"] = event.gesture_type
        if event.quantity_description is not None:
            step["approximate_quantity"] = event.quantity_description
        if event.cooking_stage is not None:
            step["stage"] = event.cooking_stage
        if event.visual_cue is not None:
            step["visual_cue"] = event.visual_cue
        if event.confidence is not None:
            step["confidence"] = event.confidence
        if event.visibility is not None:
            step["visibility"] = event.visibility
        if event.uncertainty is not None:
            step["uncertainty_explanation"] = event.uncertainty
        recipe.instructions_json = json.dumps(steps, ensure_ascii=False)
        recipe.updated_at = datetime.now(timezone.utc)
        db.add(recipe)

    db.commit()
    db.refresh(event)
    return event_to_response(event)


def ensure_family_memory(db: Session, recipe: Recipe) -> FamilyMemory:
    """Ensure a DB-backed FamilyMemory row exists for a recipe using recorded facts only."""
    memory = db.query(FamilyMemory).filter(FamilyMemory.recipe_id == recipe.id).first()
    if memory:
        return memory

    tips = json.loads(recipe.family_tips_json or "[]")
    steps = json.loads(recipe.instructions_json or "[]")

    video_moments = [
        {
            "timestamp": s.get("timestamp"),
            "timestamp_seconds": s.get("timestamp_seconds"),
            "label": s.get("stage") or f"Step {s.get('step_number')}",
            "frame_url": s.get("frame_url"),
        }
        for s in steps
        if s.get("frame_url")
    ][:4]

    audio_snippets = [
        {
            "timestamp": s.get("timestamp"),
            "quote": s.get("spoken_instruction"),
        }
        for s in steps
        if s.get("spoken_instruction")
    ][:3]

    if recipe.id == "demo-gajar-ka-halwa":
        story_title = "Grandmother's Special Touch"
        story = (
            "She always waits until the hand-grated red winter carrots release their natural aroma "
            "and deepen in color before pouring in full-cream milk—never rushing on high flame."
        )
        techniques = [
            "Hand-grating winter red carrots instead of blending keeps heirloom texture.",
            "Adding sugar strictly after milk reduction prevents carrots from hardening.",
        ]
        secrets = ["Freshly crushed green cardamom pods added at the very end"]
        tradition = "North Indian winter celebration sweet prepared slowly in a heavy brass kadhai."
    elif recipe.id == "demo-puran-poli":
        story_title = "Aaji's Upright-Spoon Consistency Test"
        story = (
            "Passed down across Maharashtrian festive kitchens: rather than counting minutes, Aaji "
            "knows the puran filling is ready the moment a wooden spoon stands upright without leaning."
        )
        techniques = ["Finger-mash softness check on boiled chana dal before straining."]
        secrets = ["Freshly grated nutmeg paired with cardamom in warm jaggery puran"]
        tradition = "Maharashtrian festive flatbread (Gudi Padwa / Holi tradition)."
    else:
        story_title = f"{recipe.cook_name or 'Family Kitchen'}'s Special Touch"
        story = recipe.description or "Preserve personal kitchen stories, occasions, and memories behind this recipe."
        techniques = tips[:2]
        secrets = []
        tradition = recipe.cuisine or "Family Home Kitchen"

    memory = FamilyMemory(
        id=str(uuid.uuid4()),
        recipe_id=recipe.id,
        cook_name=recipe.cook_name,
        story_title=story_title,
        family_story=story,
        regional_tradition=tradition,
        special_techniques_json=json.dumps(techniques, ensure_ascii=False),
        secret_ingredients_json=json.dumps(secrets, ensure_ascii=False),
        personal_tips_json=json.dumps(tips, ensure_ascii=False),
        audio_snippets_json=json.dumps(audio_snippets, ensure_ascii=False),
        video_moments_json=json.dumps(video_moments, ensure_ascii=False),
    )
    db.add(memory)
    db.commit()
    db.refresh(memory)
    return memory


def memory_to_response(memory: FamilyMemory) -> FamilyMemoryResponse:
    return FamilyMemoryResponse(
        recipe_id=memory.recipe_id,
        cook_name=memory.cook_name,
        story_title=memory.story_title,
        family_story=memory.family_story,
        regional_tradition=memory.regional_tradition,
        special_techniques=json.loads(memory.special_techniques_json or "[]"),
        secret_ingredients=json.loads(memory.secret_ingredients_json or "[]"),
        personal_tips=json.loads(memory.personal_tips_json or "[]"),
        audio_snippets=json.loads(memory.audio_snippets_json or "[]"),
        video_moments=json.loads(memory.video_moments_json or "[]"),
        updated_at=memory.updated_at,
    )


def update_family_memory_record(
    db: Session,
    recipe: Recipe,
    payload: FamilyMemoryUpdateRequest,
) -> FamilyMemoryResponse:
    memory = ensure_family_memory(db, recipe)
    data = payload.model_dump(exclude_unset=True)
    if "cook_name" in data:
        memory.cook_name = data["cook_name"]
        recipe.cook_name = data["cook_name"]
    if "story_title" in data:
        memory.story_title = data["story_title"]
    if "family_story" in data:
        memory.family_story = data["family_story"]
    if "regional_tradition" in data:
        memory.regional_tradition = data["regional_tradition"]
    if "special_techniques" in data and data["special_techniques"] is not None:
        memory.special_techniques_json = json.dumps(data["special_techniques"], ensure_ascii=False)
    if "secret_ingredients" in data and data["secret_ingredients"] is not None:
        memory.secret_ingredients_json = json.dumps(data["secret_ingredients"], ensure_ascii=False)
    if "personal_tips" in data and data["personal_tips"] is not None:
        memory.personal_tips_json = json.dumps(data["personal_tips"], ensure_ascii=False)
        recipe.family_tips_json = json.dumps(data["personal_tips"], ensure_ascii=False)
    if "audio_snippets" in data and data["audio_snippets"] is not None:
        memory.audio_snippets_json = json.dumps(data["audio_snippets"], ensure_ascii=False)
    if "video_moments" in data and data["video_moments"] is not None:
        memory.video_moments_json = json.dumps(data["video_moments"], ensure_ascii=False)

    memory.updated_at = datetime.now(timezone.utc)
    recipe.updated_at = datetime.now(timezone.utc)
    db.add(memory)
    db.add(recipe)
    db.commit()
    db.refresh(memory)
    return memory_to_response(memory)


def list_recipe_frames_metadata(
    db: Session,
    recipe: Recipe,
    settings: Settings,
) -> list[FrameMetadataItem]:
    """
    List extracted video frames (with OpenCV quality scores) matched to their
    nearest transcript segment using each frame's actual timestamp.

    Never falls back to list-position matching between frames and cooking events.
    """
    events = sync_cooking_events_from_recipe(db, recipe, replace=False)
    job = db.query(ProcessingJob).filter(ProcessingJob.recipe_id == recipe.id).first()
    transcript_segments: list[dict[str, Any]] = (
        json.loads(job.transcript_segments_json or "[]") if job else []
    )
    visual_cues: list[dict[str, Any]] = json.loads(recipe.visual_cues_json or "[]")
    frames_dir = settings.storage_path / "frames" / recipe.id
    manifest_map: dict[str, dict[str, Any]] = {}
    manifest_path = frames_dir / "frames_manifest.json"
    if manifest_path.exists():
        try:
            manifest_raw = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(manifest_raw, list):
                for entry in manifest_raw:
                    if isinstance(entry, dict) and entry.get("frame_name"):
                        manifest_map[str(entry["frame_name"])] = entry
        except Exception:
            manifest_map = {}

    results: list[FrameMetadataItem] = []

    if frames_dir.exists():
        for file_path in sorted(frames_dir.iterdir()):
            if file_path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
                continue
            bright, sharp, _low_l, _blur, q_warn = assess_frame_quality(file_path)
            manifest_item = manifest_map.get(file_path.name)
            matched_cue = next(
                (
                    c
                    for c in visual_cues
                    if c.get("frame_url") and Path(str(c["frame_url"])).name == file_path.name
                ),
                None,
            )
            matched_ev = next(
                (
                    e
                    for e in events
                    if e.frame_url and Path(e.frame_url).name == file_path.name
                ),
                None,
            )

            actual_ts_sec: float | None = None
            if manifest_item is not None and manifest_item.get("timestamp_seconds") is not None:
                actual_ts_sec = parse_timestamp_seconds(manifest_item.get("timestamp_seconds"))
            elif matched_cue is not None:
                actual_ts_sec = parse_timestamp_seconds(
                    matched_cue.get("timestamp_seconds")
                    if matched_cue.get("timestamp_seconds") is not None
                    else matched_cue.get("timestamp")
                )
            elif matched_ev is not None:
                actual_ts_sec = (
                    matched_ev.timestamp_seconds
                    if matched_ev.timestamp_seconds is not None
                    else parse_timestamp_seconds(matched_ev.timestamp)
                )

            actual_ts_label = (
                (manifest_item.get("timestamp_label") if manifest_item else None)
                or format_timestamp_mmss(actual_ts_sec)
                or (matched_cue.get("timestamp") if matched_cue else None)
                or (matched_ev.timestamp if matched_ev else None)
            )

            seg_idx, matched_seg, delta_sec = match_timestamp_to_nearest_segment(
                actual_ts_sec,
                transcript_segments,
            )
            seg_start, seg_end = get_segment_bounds(matched_seg) if matched_seg else (None, None)
            seg_text = get_segment_text(matched_seg) if matched_seg else None

            if matched_seg is None and matched_ev is not None and actual_ts_sec is not None:
                seg_text = matched_ev.transcript
                seg_start = matched_ev.timestamp_seconds
                seg_end = matched_ev.timestamp_seconds
                delta_sec = (
                    round(abs(actual_ts_sec - matched_ev.timestamp_seconds), 2)
                    if matched_ev.timestamp_seconds is not None
                    else None
                )

            results.append(
                FrameMetadataItem(
                    frame_name=file_path.name,
                    frame_url=f"/api/recipes/{recipe.id}/frames/{file_path.name}",
                    timestamp=actual_ts_label,
                    timestamp_seconds=actual_ts_sec,
                    cooking_stage=(
                        (matched_cue.get("stage") if matched_cue else None)
                        or (matched_ev.cooking_stage if matched_ev else None)
                    ),
                    gesture_type=(
                        (matched_cue.get("gesture_type") if matched_cue else None)
                        or (matched_ev.gesture_type if matched_ev else None)
                    ),
                    brightness_score=bright,
                    blur_score=sharp,
                    quality_warning=q_warn,
                    matched_segment_index=seg_idx,
                    matched_segment_text=seg_text,
                    matched_segment_start_seconds=seg_start,
                    matched_segment_end_seconds=seg_end,
                    timestamp_delta_seconds=delta_sec,
                )
            )
        if results:
            results.sort(
                key=lambda item: (
                    item.timestamp_seconds is None,
                    item.timestamp_seconds if item.timestamp_seconds is not None else 0.0,
                    item.frame_name,
                )
            )
            return results

    # Fallback for seeded demo recipes using public editorial frames
    seen_urls: set[str] = set()
    for ev in events:
        if not ev.frame_url or ev.frame_url in seen_urls:
            continue
        seen_urls.add(ev.frame_url)
        frame_name = Path(ev.frame_url).name
        seg_idx, matched_seg, delta_sec = match_timestamp_to_nearest_segment(
            ev.timestamp_seconds,
            transcript_segments,
        )
        seg_start, seg_end = get_segment_bounds(matched_seg) if matched_seg else (None, None)
        results.append(
            FrameMetadataItem(
                frame_name=frame_name,
                frame_url=ev.frame_url,
                timestamp=ev.timestamp,
                timestamp_seconds=ev.timestamp_seconds,
                cooking_stage=ev.cooking_stage,
                gesture_type=ev.gesture_type,
                brightness_score=None,
                blur_score=None,
                quality_warning=None,
                matched_segment_index=seg_idx,
                matched_segment_text=get_segment_text(matched_seg) if matched_seg else ev.transcript,
                matched_segment_start_seconds=seg_start if matched_seg else ev.timestamp_seconds,
                matched_segment_end_seconds=seg_end if matched_seg else ev.timestamp_seconds,
                timestamp_delta_seconds=delta_sec if matched_seg else 0.0,
            )
        )
    return results


def get_recipe_transcript_payload(db: Session, recipe: Recipe) -> RecipeTranscriptResponse:
    """Return preserved original transcript, translation, timestamped segments, and cultural expressions."""
    job = db.query(ProcessingJob).filter(ProcessingJob.recipe_id == recipe.id).first()
    segments = json.loads(job.transcript_segments_json or "[]") if job else []
    warnings = json.loads(recipe.warnings_json or "[]")
    if not (recipe.transcript or "").strip():
        warnings = [*warnings, "No spoken transcript was available for this recipe."]

    return RecipeTranscriptResponse(
        recipe_id=recipe.id,
        language=recipe.language,
        transcript=recipe.transcript or "",
        translation=recipe.translation,
        segments=segments,
        cultural_expressions=extract_cultural_expressions(recipe.transcript or ""),
        warnings=warnings,
    )


def get_recipe_timeline_payload(
    db: Session,
    recipe: Recipe,
    settings: Settings,
    hide_media: bool = False,
) -> TimelineResponse:
    """Return complete synchronized Audio + Visual timeline backed by CookingEvent DB records."""
    events = list_cooking_events(db, recipe)
    frames = list_recipe_frames_metadata(db, recipe, settings)
    warnings = json.loads(recipe.warnings_json or "[]")
    return TimelineResponse(
        recipe_id=recipe.id,
        title=recipe.title,
        language=recipe.language,
        source_mode="live" if recipe.source_mode == "live" else "demo",
        media_url=None if hide_media else recipe.media_url,
        transcript=recipe.transcript or "",
        translation=recipe.translation,
        cooking_events=events,
        frames=frames,
        warnings=warnings,
    )


def verify_recipe_record(
    db: Session,
    recipe: Recipe,
    payload: RecipeVerifyRequest,
) -> dict[str, Any]:
    """Verify/approve a recipe and optionally promote CookingEvents to verified explicit status."""
    recipe.is_approved = payload.approved
    recipe.updated_at = datetime.now(timezone.utc)
    db.add(recipe)

    events = sync_cooking_events_from_recipe(db, recipe, replace=False)
    verified_events = 0
    if payload.mark_all_events_verified:
        for ev in events:
            ev.verification_status = "explicit"
            ev.user_edited = True
            ev.updated_at = datetime.now(timezone.utc)
            db.add(ev)
            verified_events += 1
    else:
        verified_events = sum(1 for ev in events if ev.verification_status != "needs_confirmation")

    db.commit()
    db.refresh(recipe)
    return {
        "recipe_id": recipe.id,
        "is_approved": recipe.is_approved,
        "total_events": len(events),
        "verified_events": verified_events,
        "verification_note": payload.verification_note,
    }
