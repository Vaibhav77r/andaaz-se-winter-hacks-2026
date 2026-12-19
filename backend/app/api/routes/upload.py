"""Media upload endpoints with strict validation and private storage."""

from __future__ import annotations

import json
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.connection import get_db
from app.models.processing_job import ProcessingJob
from app.schemas.upload_schema import SupportedFormatsInfo, UploadResponse
from app.services.recipe_service import build_initial_stage_details
from app.services.s3_service import StorageService, StorageServiceError
from app.utils.file_validation import (
    FileValidationError,
    build_storage_key,
    validate_upload_file,
)
from app.utils.language_utils import (
    UnsupportedLanguageError,
    list_supported_languages,
    normalize_language,
)

router = APIRouter(prefix="/api", tags=["upload"])


@router.get("/upload/formats", response_model=SupportedFormatsInfo)
def get_supported_upload_formats(settings: Settings = Depends(get_settings)):
    """Return allowed upload extensions, max size limit, and supported languages."""
    return SupportedFormatsInfo(
        allowed_extensions=sorted(settings.allowed_extension_set),
        max_upload_size_mb=settings.max_upload_size_mb,
        supported_languages=list_supported_languages(),
    )


@router.get("/demo/sample-audio")
def download_demo_sample_audio(settings: Settings = Depends(get_settings)):
    """Serve the local demonstration WAV audio fixture for testing the upload workflow."""
    fixture_wav = Path(settings.demo_fixtures_dir) / "sample_cooking_story.wav"
    if not fixture_wav.exists():
        raise HTTPException(
            status_code=404, detail="Sample demonstration audio fixture not found."
        )
    return FileResponse(
        path=str(fixture_wav),
        media_type="audio/wav",
        filename="grandmas_gajar_halwa_demo.wav",
    )


@router.get("/demo/sample-video")
def download_demo_sample_video(settings: Settings = Depends(get_settings)):
    """Serve the local demonstration multi-stage MP4 cooking video fixture."""
    fixture_mp4 = Path(settings.demo_fixtures_dir) / "sample_cooking_story.mp4"
    if not fixture_mp4.exists():
        raise HTTPException(
            status_code=404, detail="Sample demonstration video fixture not found."
        )
    return FileResponse(
        path=str(fixture_mp4),
        media_type="video/mp4",
        filename="grandmas_gajar_halwa_video_demo.mp4",
    )


@router.post(
    "/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED
)
async def upload_cooking_media(
    file: UploadFile = File(...),
    recipe_name: str = Form(..., min_length=1, max_length=200),
    language: str = Form(...),
    cook_name: str | None = Form(default=None, max_length=120),
    cuisine: str | None = Form(default=None, max_length=100),
    description: str | None = Form(default=None, max_length=1500),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Validate and privately store uploaded video, audio, or image media, returning a ProcessingJob."""
    try:
        canonical_language = normalize_language(language)
    except UnsupportedLanguageError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc

    if settings.is_live_mode and not settings.s3_bucket_name.strip():
        raise HTTPException(
            status_code=503,
            detail="Set S3_BUCKET_NAME to your own private bucket and restart.",
        )
    job_id = str(uuid.uuid4())
    temp_dir = settings.temp_path / f"upload_{job_id}"
    temp_dir.mkdir(parents=True, exist_ok=True)
    temp_file = temp_dir / "raw_upload"

    total_bytes = 0
    chunk_size = 1024 * 1024  # 1 MB streaming chunks
    max_bytes = settings.max_upload_size_bytes

    try:
        with temp_file.open("wb") as out_handle:
            while True:
                chunk = await file.read(chunk_size)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise FileValidationError(
                        f"File exceeds the maximum allowed upload size of {settings.max_upload_size_mb} MB."
                    )
                out_handle.write(chunk)

        safe_name, ext, media_kind = validate_upload_file(
            filename=file.filename,
            file_size=total_bytes,
            content_type=file.content_type,
            allowed_extensions=settings.allowed_extension_set,
            max_size_bytes=max_bytes,
        )

        # Rename temp file with sanitized extension before storage upload
        staged_file = temp_dir / safe_name
        temp_file.rename(staged_file)

        if not recipe_name.strip():
            raise FileValidationError("Enter a recipe name.")
        if media_kind == "video":
            from app.services.video_service import (
                normalize_recording,
                probe_media_duration,
                resolve_ffmpeg_executable,
            )

            ffmpeg = resolve_ffmpeg_executable()
            if not ffmpeg:
                raise FileValidationError("Install imageio-ffmpeg to read the video.")
            if ext in {"webm", "mov"}:
                normalized = temp_dir / "recording-normalized.mp4"
                if not normalize_recording(ffmpeg, staged_file, normalized):
                    raise FileValidationError(
                        "Could not convert the recording. Try a shorter MP4."
                    )
                staged_file = normalized
                safe_name = normalized.name
                total_bytes = normalized.stat().st_size
            duration = probe_media_duration(ffmpeg, staged_file)
            if not duration or duration > 600 or total_bytes > max_bytes:
                raise FileValidationError(
                    "Use a readable video up to 10 minutes and within the upload size limit."
                )
        storage_key = build_storage_key(
            job_id=job_id, filename=safe_name, subfolder="uploads"
        )
        storage = StorageService(settings)
        storage.upload_file(
            staged_file,
            storage_key,
            content_type="video/mp4" if media_kind == "video" else file.content_type,
        )

        job = ProcessingJob(
            id=job_id,
            filename=safe_name,
            original_filename=file.filename or safe_name,
            media_kind=media_kind,
            file_size_bytes=total_bytes,
            media_key=storage_key,
            recipe_title=recipe_name.strip(),
            cook_name=cook_name.strip() if cook_name and cook_name.strip() else None,
            language=canonical_language,
            cuisine=cuisine.strip() if cuisine and cuisine.strip() else None,
            description=description.strip()
            if description and description.strip()
            else None,
            mode=settings.app_mode,
            status="uploaded",
            current_stage="uploading_media",
            stage_details_json=json.dumps(build_initial_stage_details()),
        )
        db.add(job)
        db.commit()
        db.refresh(job)

        return UploadResponse(
            job_id=job.id,
            filename=job.filename,
            original_filename=job.original_filename,
            media_kind=job.media_kind,  # type: ignore[arg-type]
            file_size_bytes=job.file_size_bytes,
            recipe_title=job.recipe_title,
            cook_name=job.cook_name,
            language=job.language,
            cuisine=job.cuisine,
            description=job.description,
            mode="live" if job.mode == "live" else "demo",
            status=job.status,
            current_stage=job.current_stage,
            created_at=job.created_at,
        )
    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)
        ) from exc
    except StorageServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc
    finally:
        await file.close()
        if temp_dir.exists():
            import shutil

            shutil.rmtree(temp_dir, ignore_errors=True)
