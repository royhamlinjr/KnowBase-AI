import uuid
from pathlib import Path

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings


class StorageNotConfiguredError(RuntimeError):
    """Raised when the configured storage backend is missing required settings."""


class StorageError(RuntimeError):
    """Raised when a storage operation fails."""


def _s3_settings() -> tuple[str | None, str | None, str | None, str | None, str]:
    return (
        settings.s3_endpoint_url or settings.r2_endpoint_url,
        settings.s3_bucket_name or settings.r2_bucket_name,
        settings.s3_access_key_id or settings.r2_access_key_id,
        settings.s3_secret_access_key or settings.r2_secret_access_key,
        settings.s3_region if settings.s3_endpoint_url else settings.r2_region,
    )


def is_r2_configured() -> bool:
    """Return True when all required S3-compatible storage settings are present."""
    endpoint, bucket, key_id, secret, _ = _s3_settings()
    return all([endpoint, bucket, key_id, secret])


def _use_local_storage() -> bool:
    return settings.storage_backend.lower() == "local"


def _local_path(object_key: str) -> Path:
    base = Path(settings.local_storage_dir).resolve()
    target = (base / object_key).resolve()
    if base not in target.parents:
        raise ValueError("Invalid object key path.")
    return target


def _get_r2_client():
    endpoint, bucket, key_id, secret, region = _s3_settings()
    if not all([endpoint, bucket, key_id, secret]):
        raise StorageNotConfiguredError(
            "S3-compatible storage is not configured. Set S3_ENDPOINT_URL, "
            "S3_BUCKET_NAME, S3_ACCESS_KEY_ID, and S3_SECRET_ACCESS_KEY, "
            "or set STORAGE_BACKEND=local for local development."
        )

    return boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=key_id,
        aws_secret_access_key=secret,
        region_name=region,
        config=Config(signature_version="s3v4"),
    )


def build_object_key(user_id: uuid.UUID | str, document_id: uuid.UUID | str) -> str:
    """Generate a server-controlled private object key, never trusting user-supplied paths."""
    return f"users/{user_id}/{document_id}/original"


def upload_private_object(
    object_key: str,
    data: bytes,
    content_type: str,
) -> None:
    """Upload bytes to private storage (local dev folder or Cloudflare R2)."""
    if _use_local_storage():
        path = _local_path(object_key)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return

    client = _get_r2_client()
    try:
        client.put_object(
            Bucket=settings.r2_bucket_name,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )
    except (BotoCoreError, ClientError) as exc:
        raise StorageError("Failed to upload object to private storage.") from exc


def download_private_object(object_key: str) -> bytes:
    """Download bytes from private storage."""
    if _use_local_storage():
        path = _local_path(object_key)
        if not path.is_file():
            raise StorageError("Object not found in local private storage.")
        return path.read_bytes()

    client = _get_r2_client()
    try:
        response = client.get_object(Bucket=settings.r2_bucket_name, Key=object_key)
        return response["Body"].read()
    except (BotoCoreError, ClientError) as exc:
        raise StorageError("Failed to download object from private storage.") from exc


def delete_private_object(object_key: str) -> None:
    """Delete an object from private storage."""
    if _use_local_storage():
        path = _local_path(object_key)
        if path.is_file():
            path.unlink()
        return

    client = _get_r2_client()
    try:
        client.delete_object(
            Bucket=settings.r2_bucket_name,
            Key=object_key,
        )
    except (BotoCoreError, ClientError) as exc:
        raise StorageError("Failed to delete object from private storage.") from exc


def generate_presigned_download_url(
    object_key: str,
    expires_in_seconds: int = 300,
) -> str:
    """Generate a short-lived signed download URL for R2 (not used in local mode)."""
    if expires_in_seconds <= 0 or expires_in_seconds > 3600:
        raise ValueError("expires_in_seconds must be between 1 and 3600.")

    if _use_local_storage():
        raise StorageNotConfiguredError(
            "Presigned URLs require STORAGE_BACKEND=r2."
        )

    client = _get_r2_client()
    try:
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.r2_bucket_name, "Key": object_key},
            ExpiresIn=expires_in_seconds,
        )
    except (BotoCoreError, ClientError) as exc:
        raise StorageError("Failed to generate presigned download URL.") from exc
