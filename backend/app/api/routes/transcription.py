"""Transcription retrieval endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.processing_job import ProcessingJob
from app.schemas.processing_schema import TranscriptionResponse
from app.services.recipe_service import get_job_transcription

router = APIRouter(prefix="/api", tags=["transcription"])


@router.get("/transcription/{job_id}", response_model=TranscriptionResponse)
def fetch_job_transcription(job_id: str, db: Session = Depends(get_db)):
    """Retrieve the preserved original transcript and timestamped segments for a processing job."""
    job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Processing job not found.")
    return get_job_transcription(db, job)
