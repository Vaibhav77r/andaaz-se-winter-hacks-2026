"""Storage service abstracting private Amazon S3 (live mode) and local private storage (demo mode)."""

from __future__ import annotations

import logging
import shutil
from pathlib import Path

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from app.config import Settings

logger = logging.getLogger(__name__)


class StorageServiceError(RuntimeError):
    """Raised when storage upload, retrieval, or deletion fails."""


class StorageService:
    """Handles private media and processing artifact persistence."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._s3_client = None

    @property
    def s3_client(self):
        if self._s3_client is None:
            boto_cfg = BotoConfig(
                connect_timeout=15,
                read_timeout=60,
                retries={"max_attempts": 2, "mode": "standard"},
            )
            self._s3_client = boto3.client("s3", region_name=self.settings.aws_region, config=boto_cfg)
        return self._s3_client

    def save_local_file(self, source_path: Path, key: str) -> Path:
        """Persist a file safely inside the local private storage directory."""
        dest = (self.settings.storage_path / key).resolve()
        storage_root = self.settings.storage_path.resolve()
        if storage_root not in dest.parents and dest != storage_root:
            raise StorageServiceError("Invalid storage key path.")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if source_path.resolve() != dest:
            shutil.copy2(source_path, dest)
        return dest

    def get_local_path(self, key: str) -> Path:
        """Resolve a key within local private storage safely."""
        target = (self.settings.storage_path / key).resolve()
        storage_root = self.settings.storage_path.resolve()
        if storage_root not in target.parents:
            raise StorageServiceError("Invalid storage key path.")
        return target

    def save_bytes_local(self, data: bytes, key: str) -> Path:
        """Write raw bytes safely to local private storage."""
        dest = self.get_local_path(key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return dest

    def upload_file(self, local_path: Path, key: str, content_type: str | None = None) -> str:
        """
        Upload media or artifact to private S3 in live mode, or local private storage in demo mode.

        Returns the storage object key.
        """
        # Always keep a local working copy during processing or demo execution.
        self.save_local_file(local_path, key)

        if not self.settings.is_live_mode:
            return key

        extra_args: dict[str, str] = {"ServerSideEncryption": "AES256"}
        if content_type:
            extra_args["ContentType"] = content_type

        try:
            self.s3_client.upload_file(
                Filename=str(local_path),
                Bucket=self.settings.s3_bucket_name,
                Key=key,
                ExtraArgs=extra_args,
            )
            logger.info("Uploaded private media object to S3 key=%s", key)
            return key
        except (BotoCoreError, ClientError) as exc:
            raise StorageServiceError(f"Failed to upload object to Amazon S3: {exc}") from exc

    def generate_presigned_download_url(self, key: str) -> str | None:
        """Generate a short-lived presigned S3 URL in live mode for authorized private viewing."""
        if not self.settings.is_live_mode:
            return None
        try:
            return self.s3_client.generate_presigned_url(
                "get_object",
                Params={"Bucket": self.settings.s3_bucket_name, "Key": key},
                ExpiresIn=self.settings.s3_presigned_url_expiry_seconds,
            )
        except (BotoCoreError, ClientError) as exc:
            raise StorageServiceError(f"Failed to generate presigned S3 URL: {exc}") from exc

    def delete_object(self, key: str | None) -> None:
        """Remove an object from local storage and S3 (if live mode)."""
        if not key:
            return
        try:
            local_path = self.get_local_path(key)
            if local_path.exists():
                local_path.unlink()
        except StorageServiceError:
            logger.warning("Skipped unsafe local key deletion")

        if self.settings.is_live_mode:
            try:
                self.s3_client.delete_object(Bucket=self.settings.s3_bucket_name, Key=key)
            except (BotoCoreError, ClientError) as exc:
                logger.warning("Failed deleting S3 object %s: %s", key, exc)
