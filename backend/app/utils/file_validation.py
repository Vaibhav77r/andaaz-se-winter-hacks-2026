"""File validation, media classification, and secure filename helpers."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Literal

MediaKind = Literal["video", "audio", "image"]

VIDEO_EXTENSIONS = {"mp4", "mov", "webm"}
AUDIO_EXTENSIONS = {"mp3", "wav", "m4a"}
IMAGE_EXTENSIONS = {"jpg", "jpeg", "png"}

EXTENSION_MIME_PREFIXES: dict[str, tuple[str, ...]] = {
    "webm": ("video/", "application/octet-stream"),
    "mp4": ("video/", "application/octet-stream"),
    "mov": ("video/", "application/octet-stream"),
    "mp3": ("audio/", "application/octet-stream"),
    "wav": ("audio/", "audio/x-wav", "application/octet-stream"),
    "m4a": ("audio/", "video/mp4", "application/octet-stream"),
    "jpg": ("image/jpeg", "image/jpg", "application/octet-stream"),
    "jpeg": ("image/jpeg", "image/jpg", "application/octet-stream"),
    "png": ("image/png", "application/octet-stream"),
}


class FileValidationError(ValueError):
    """Raised when uploaded file metadata or content fails validation."""


def sanitize_filename(filename: str) -> str:
    """Return a safe single-segment filename without traversal characters."""
    base_name = Path(filename or "upload").name
    stem = Path(base_name).stem
    suffix = Path(base_name).suffix.lower()

    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "recipe_media"
    safe_stem = safe_stem[:64]
    safe_suffix = re.sub(r"[^a-z0-9.]", "", suffix)
    return f"{safe_stem}{safe_suffix}"


def build_storage_key(job_id: str, filename: str, subfolder: str = "uploads") -> str:
    """Generate a private, collision-free storage object key."""
    safe_name = sanitize_filename(filename)
    unique_prefix = uuid.uuid4().hex[:10]
    return f"{subfolder}/{job_id}/{unique_prefix}_{safe_name}"


def classify_media_kind(extension: str) -> MediaKind:
    """Classify an extension as video, audio, or image."""
    ext = extension.lower().lstrip(".")
    if ext in VIDEO_EXTENSIONS:
        return "video"
    if ext in AUDIO_EXTENSIONS:
        return "audio"
    if ext in IMAGE_EXTENSIONS:
        return "image"
    raise FileValidationError(f"Unsupported file extension '.{ext}'.")


def validate_upload_file(
    filename: str | None,
    file_size: int,
    content_type: str | None,
    allowed_extensions: set[str],
    max_size_bytes: int,
) -> tuple[str, str, MediaKind]:
    """
    Validate uploaded filename, extension, size, and MIME compatibility.

    Returns (sanitized_filename, extension, media_kind).
    """
    if not filename or not filename.strip():
        raise FileValidationError("A filename is required for upload.")

    safe_name = sanitize_filename(filename)
    ext = Path(safe_name).suffix.lower().lstrip(".")
    if not ext or ext not in allowed_extensions:
        supported = ", ".join(sorted(e.upper() for e in allowed_extensions))
        raise FileValidationError(
            f"Unsupported file format '.{ext or 'unknown'}'. Supported formats: {supported}."
        )

    if file_size <= 0:
        raise FileValidationError("Uploaded file is empty.")

    if file_size > max_size_bytes:
        max_mb = max_size_bytes // (1024 * 1024)
        raise FileValidationError(
            f"File exceeds the maximum allowed upload size of {max_mb} MB."
        )

    if content_type:
        normalized_mime = content_type.split(";")[0].strip().lower()
        allowed_prefixes = EXTENSION_MIME_PREFIXES.get(ext, ())
        if normalized_mime and allowed_prefixes and not any(
            normalized_mime.startswith(prefix) for prefix in allowed_prefixes
        ):
            raise FileValidationError(
                f"Content type '{normalized_mime}' does not match '.{ext}' file format."
            )

    media_kind = classify_media_kind(ext)
    return safe_name, ext, media_kind
