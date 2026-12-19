"""FastAPI entry point for Andaaz Se backend."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import health, processing, recipes, transcription, upload
from app.config import get_settings
from app.database.base import Base
from app.database.connection import SessionLocal, engine
from app.models import cooking_event, family_memory, processing_job, recipe, user  # noqa: F401
from app.services.recipe_service import seed_demo_data
from app.utils.rate_limiter import RateLimitMiddleware

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("andaaz_se")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database tables, storage directories, and clearly labeled demonstration data."""
    settings = get_settings()
    settings.storage_path.mkdir(parents=True, exist_ok=True)
    settings.temp_path.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        seed_demo_data(db, settings)
    finally:
        db.close()

    logger.info("Andaaz Se API started in %s mode", settings.app_mode.upper())
    yield


def create_app() -> FastAPI:
    """Create and configure FastAPI application."""
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="AI-Powered Traditional Recipe Preservation Platform",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    application.add_middleware(
        RateLimitMiddleware,
        max_requests_per_minute=settings.rate_limit_requests_per_minute,
    )

    if settings.ec2_hosted:
        from starlette.middleware.trustedhost import TrustedHostMiddleware
        from starlette.responses import JSONResponse

        application.add_middleware(
            TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"]
        )

        @application.middleware("http")
        async def only_local_browser(request, call_next):
            origin = request.headers.get("origin")
            if (
                origin and origin not in settings.cors_origin_list
            ) or request.headers.get("sec-fetch-site") == "cross-site":
                return JSONResponse(
                    {"detail": "Use the private SSH tunnel."}, status_code=403
                )
            return await call_next(request)

    application.include_router(health.router)
    application.include_router(upload.router)
    application.include_router(processing.router)
    application.include_router(transcription.router)
    application.include_router(recipes.router)

    # A production Vite build and the API share one loopback origin in the ZIP launcher.
    from pathlib import Path
    from fastapi.responses import FileResponse
    from fastapi import HTTPException

    dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if (dist / "index.html").is_file():

        @application.get("/{route:path}", include_in_schema=False)
        def frontend(route: str):
            if route.startswith("api/"):
                raise HTTPException(404)
            target = (dist / route).resolve()
            if dist in target.parents and target.is_file():
                return FileResponse(target)
            return FileResponse(dist / "index.html")

    return application


app = create_app()
