"""Pytest fixtures creating isolated SQLite DB and storage directories per test session."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


@pytest.fixture()
def isolated_app_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Provide an isolated database, storage, and temp directory for each test."""
    db_file = tmp_path / "test_andaaz.db"
    storage_dir = tmp_path / "storage"
    temp_dir = tmp_path / "tmp"
    storage_dir.mkdir(parents=True, exist_ok=True)
    temp_dir.mkdir(parents=True, exist_ok=True)

    monkeypatch.setenv("APP_MODE", "demo")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("LOCAL_STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("TEMP_PROCESSING_DIR", str(temp_dir))
    monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "1000")

    from app.config import get_settings

    get_settings.cache_clear()
    settings = get_settings()

    # Rebind SQLAlchemy engine and SessionLocal for the isolated test database
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    import app.database.connection as db_conn
    import app.services.recipe_service as recipe_svc
    import app.main as main_mod

    test_engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
        pool_pre_ping=True,
    )
    TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    monkeypatch.setattr(db_conn, "engine", test_engine)
    monkeypatch.setattr(db_conn, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(recipe_svc, "SessionLocal", TestSessionLocal)
    monkeypatch.setattr(main_mod, "engine", test_engine)
    monkeypatch.setattr(main_mod, "SessionLocal", TestSessionLocal)

    app = main_mod.create_app()
    with TestClient(app) as client:
        yield client, settings, tmp_path

    test_engine.dispose()
    get_settings.cache_clear()
