"""Recipe book CRUD, translation, PDF export, sharing, and dashboard analytics routes."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.connection import get_db
from app.models.processing_job import ProcessingJob
from app.schemas.recipe_schema import (
    CookingEventResponse,
    CookingEventUpdateRequest,
    FamilyMemoryResponse,
    FamilyMemoryUpdateRequest,
    FrameMetadataItem,
    RecipeResponse,
    RecipeTranscriptResponse,
    RecipeUpdateRequest,
    RecipeVerifyRequest,
    ShareRecipeResponse,
    TimelineResponse,
    TranslateRecipeRequest,
)
from app.services.ai_provider import AIProviderError
from app.services.evidence_service import (
    ensure_family_memory,
    get_recipe_timeline_payload,
    get_recipe_transcript_payload,
    list_cooking_events,
    list_recipe_frames_metadata,
    memory_to_response,
    update_cooking_event_record,
    update_family_memory_record,
    verify_recipe_record,
)
from app.services.pdf_service import generate_recipe_pdf
from app.services.recipe_service import (
    delete_recipe_record,
    ensure_share_token,
    get_dashboard_stats,
    get_recipe_by_id,
    get_recipe_by_share_token,
    list_recipes,
    recipe_to_response,
    translate_recipe_record,
    update_recipe_record,
)
from app.services.s3_service import StorageService

router = APIRouter(prefix="/api", tags=["recipes"])


@router.get("/dashboard/stats")
def dashboard_stats(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Return recipe counts, breakdowns, and recent activity for the dashboard."""
    return get_dashboard_stats(db, settings)


@router.get("/recipes", response_model=list[RecipeResponse])
def search_recipes(
    q: str | None = Query(default=None, max_length=120),
    language: str | None = Query(default=None, max_length=50),
    cuisine: str | None = Query(default=None, max_length=80),
    category: str | None = Query(default=None, max_length=80),
    only_user_saved: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    """List saved and clearly labeled demo recipes with search and filters."""
    return list_recipes(
        db,
        q=q,
        language=language,
        cuisine=cuisine,
        category=category,
        only_user_saved=only_user_saved,
    )


@router.get("/recipes/shared/{share_token}", response_model=RecipeResponse)
def get_shared_recipe(share_token: str, db: Session = Depends(get_db)):
    """Retrieve a recipe using its generated secure share token (never exposing raw private recordings)."""
    recipe = get_recipe_by_share_token(db, share_token)
    if not recipe:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared recipe link is invalid or no longer available.",
        )
    resp = recipe_to_response(recipe)
    resp.media_url = None
    return resp


@router.get("/recipes/{recipe_id}", response_model=RecipeResponse)
def get_recipe(recipe_id: str, db: Session = Depends(get_db)):
    """Fetch a single recipe by ID."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return recipe_to_response(recipe)


@router.get("/recipes/{recipe_id}/thumbnail")
def get_recipe_thumbnail(
    recipe_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Serve only the generated JPEG thumbnail (never exposing raw private recordings)."""
    job = db.query(ProcessingJob).filter(ProcessingJob.recipe_id == recipe_id).first()
    if not job or not job.thumbnail_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thumbnail not found.")
    storage = StorageService(settings)
    thumb_path = storage.get_local_path(job.thumbnail_key)
    if not thumb_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Thumbnail file unavailable.")
    return FileResponse(path=str(thumb_path), media_type="image/jpeg")


@router.get("/recipes/{recipe_id}/frames/{frame_name}")
def get_recipe_sampled_frame(
    recipe_id: str,
    frame_name: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Serve a safely extracted JPEG video frame linked to a recipe's audio-visual timeline."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+\.(?:jpg|jpeg|png)", frame_name):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid frame filename.")
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    storage = StorageService(settings)
    frame_path = storage.get_local_path(f"frames/{recipe_id}/{frame_name}")
    if not frame_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sampled frame not found.")
    media_type = "image/png" if frame_name.lower().endswith(".png") else "image/jpeg"
    return FileResponse(path=str(frame_path), media_type=media_type)


@router.get("/recipes/{recipe_id}/media")
def stream_recipe_media(
    recipe_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Stream the recipe's associated video or audio for timeline moment playback (not exposed on public share tokens)."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe or not recipe.media_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe media not found.")
    storage = StorageService(settings)
    local_media = storage.get_local_path(recipe.media_key)
    if not local_media.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Media file unavailable.")
    ext = local_media.suffix.lower().lstrip(".")
    mime_map = {
        "webm": "video/webm",
        "mp4": "video/mp4",
        "mov": "video/quicktime",
        "mp3": "audio/mpeg",
        "wav": "audio/wav",
        "m4a": "audio/mp4",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "png": "image/png",
    }
    return FileResponse(path=str(local_media), media_type=mime_map.get(ext, "application/octet-stream"))


@router.put("/recipes/{recipe_id}", response_model=RecipeResponse)
def update_recipe(
    recipe_id: str,
    payload: RecipeUpdateRequest,
    db: Session = Depends(get_db),
):
    """Edit ingredients, steps, family tips, transcript, or approval status for a recipe."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return update_recipe_record(db, recipe, payload)


@router.delete("/recipes/{recipe_id}", status_code=status.HTTP_200_OK)
def delete_recipe(
    recipe_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Delete a saved recipe and clean up associated private media artifacts."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    delete_recipe_record(db, recipe, settings)
    return {"deleted": True, "recipe_id": recipe_id}


@router.post("/recipes/{recipe_id}/generate-pdf")
def export_recipe_pdf(recipe_id: str, db: Session = Depends(get_db)):
    """Generate and stream a downloadable PDF cookbook page for a recipe."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    recipe_data = recipe_to_response(recipe)
    pdf_bytes = generate_recipe_pdf(recipe_data)
    safe_slug = re.sub(r"[^A-Za-z0-9_-]+", "_", recipe.title).strip("_") or "andaaz_se_recipe"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_slug}.pdf"'},
    )


@router.post("/recipes/{recipe_id}/translate", response_model=RecipeResponse)
def translate_recipe(
    recipe_id: str,
    payload: TranslateRecipeRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Translate the recipe's preserved transcript and culinary notes into the requested language."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    try:
        return translate_recipe_record(db, recipe, payload.target_language, settings)
    except AIProviderError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post("/recipes/{recipe_id}/share", response_model=ShareRecipeResponse)
def share_recipe(recipe_id: str, db: Session = Depends(get_db)):
    """Create or retrieve an unguessable share token for sharing a recipe safely."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    token = ensure_share_token(db, recipe)
    return ShareRecipeResponse(
        recipe_id=recipe.id,
        share_token=token,
        share_path=f"/share/{token}",
    )


@router.get("/recipes/{recipe_id}/timeline", response_model=TimelineResponse)
def get_recipe_timeline(
    recipe_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Return synchronized Audio + Visual timeline backed by persisted CookingEvent rows."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return get_recipe_timeline_payload(db, recipe, settings)


@router.get("/recipes/{recipe_id}/cooking-events", response_model=list[CookingEventResponse])
def get_recipe_cooking_events(recipe_id: str, db: Session = Depends(get_db)):
    """Return persisted CookingEvent records for a recipe."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return list_cooking_events(db, recipe)


@router.put("/recipes/{recipe_id}/cooking-events/{event_id}", response_model=CookingEventResponse)
def edit_recipe_cooking_event(
    recipe_id: str,
    event_id: str,
    payload: CookingEventUpdateRequest,
    db: Session = Depends(get_db),
):
    """Edit/correct an AI-generated CookingEvent observation and sync changes to recipe steps."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    updated = update_cooking_event_record(db, recipe, event_id, payload)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cooking event not found.")
    return updated


@router.get("/recipes/{recipe_id}/frames", response_model=list[FrameMetadataItem])
def get_recipe_frames_list(
    recipe_id: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """List extracted video frames with OpenCV lighting and sharpness metadata."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return list_recipe_frames_metadata(db, recipe, settings)


@router.get("/recipes/{recipe_id}/transcript", response_model=RecipeTranscriptResponse)
def get_recipe_transcript(recipe_id: str, db: Session = Depends(get_db)):
    """Return original transcript, English translation, timestamped segments, and cultural expressions."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return get_recipe_transcript_payload(db, recipe)


@router.post("/recipes/{recipe_id}/verify")
def verify_recipe(
    recipe_id: str,
    payload: RecipeVerifyRequest,
    db: Session = Depends(get_db),
):
    """Verify/approve a recipe and optionally mark CookingEvents confirmed."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return verify_recipe_record(db, recipe, payload)


@router.get("/recipes/{recipe_id}/family-memory", response_model=FamilyMemoryResponse)
def get_recipe_family_memory(recipe_id: str, db: Session = Depends(get_db)):
    """Retrieve DB-backed Family Recipe Memory story, techniques, and notes."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    memory = ensure_family_memory(db, recipe)
    return memory_to_response(memory)


@router.put("/recipes/{recipe_id}/family-memory", response_model=FamilyMemoryResponse)
def save_recipe_family_memory(
    recipe_id: str,
    payload: FamilyMemoryUpdateRequest,
    db: Session = Depends(get_db),
):
    """Update DB-backed Family Recipe Memory story, traditions, techniques, and tips."""
    recipe = get_recipe_by_id(db, recipe_id)
    if not recipe:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recipe not found.")
    return update_family_memory_record(db, recipe, payload)
