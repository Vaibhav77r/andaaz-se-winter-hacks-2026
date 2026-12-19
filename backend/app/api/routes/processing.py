"""Asynchronous processing trigger and real-time job status endpoints."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database.connection import get_db
from app.models.processing_job import ProcessingJob
from app.schemas.processing_schema import ProcessStartResponse, ProcessingStatusResponse
from app.services.recipe_service import (
    build_initial_stage_details,
    execute_processing_job,
    job_to_status_response,
)

router = APIRouter(prefix="/api", tags=["processing"])


@router.post(
    "/process/{job_id}",
    response_model=ProcessStartResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_processing_job(
    job_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    """Queue asynchronous AI recipe preservation processing for an uploaded job."""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Processing job not found."
        )

    if job.mode != settings.app_mode:
        raise HTTPException(409, "Upload the recording again after switching modes.")
    if job.status == "processing":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This job is currently being processed.",
        )

    # Reset stage state cleanly for initial run or user retry
    job.mode = settings.app_mode
    job.status = "processing"
    job.current_stage = "uploading_media"
    job.error_message = None
    job.stage_details_json = json.dumps(build_initial_stage_details())
    job.updated_at = datetime.now(timezone.utc)
    db.add(job)
    db.commit()

    background_tasks.add_task(execute_processing_job, job.id, settings)

    return ProcessStartResponse(
        job_id=job.id,
        status=job.status,
        current_stage=job.current_stage,
        mode="live" if settings.is_live_mode else "demo",
        message=(
            "Asynchronous LIVE AWS processing started."
            if settings.is_live_mode
            else "Asynchronous DEMO processing started."
        ),
    )


@router.get("/process/{job_id}/status", response_model=ProcessingStatusResponse)
def get_processing_status(job_id: str, db: Session = Depends(get_db)):
    """Return real backend processing progress and stage details for a job."""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Processing job not found."
        )
    return job_to_status_response(job)
