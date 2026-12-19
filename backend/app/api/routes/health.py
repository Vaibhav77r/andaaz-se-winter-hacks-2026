"""Health and system status endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.services.video_service import resolve_ffmpeg_executable
from app.utils.language_utils import list_supported_languages

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
def health_check(settings: Settings = Depends(get_settings)):
    """Report API health, execution mode (demo/live), and runtime capabilities without leaking secrets."""
    from app.agents.local_media import weights_ready

    ffmpeg_path = resolve_ffmpeg_executable()
    return {
        "status": "healthy",
        "ec2_hosted": settings.ec2_hosted,
        "local_models": weights_ready(),
        "bedrock_vision": settings.use_bedrock_vision,
        "app_name": settings.app_name,
        "mode": settings.app_mode,
        "aws_credentials_configured": settings.has_aws_credentials(),
        "aws_region": settings.aws_region,
        "ai_provider": settings.ai_provider,
        "bedrock_model_id": settings.bedrock_model_id
        if settings.is_live_mode
        else "demo-mock-provider",
        "ffmpeg_available": ffmpeg_path is not None,
        "max_upload_size_mb": settings.max_upload_size_mb,
        "allowed_extensions": sorted(settings.allowed_extension_set),
        "supported_languages": list_supported_languages(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
