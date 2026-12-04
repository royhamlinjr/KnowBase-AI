import uuid

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import settings


class StorageNotConfiguredError(RuntimeError):
    """Raised when Cloudflare R2 credentials or bucket settings are missing."""


class StorageError(RuntimeError):
    """Raised when an R2 storage operation fails."""


def is_r2_configured() -> bool:
    """Return True when all required Cloudflare R2 settings are present."""
    return all(
        [
            settings.r2_endpoint_url,
            settings.r2_bucket_name,
            settings.r2_access_key_id,
            settings.r2_secret_access_key,
        ]
    )


def _get_r2_client():
    if not is_r2_configured():
        raise StorageNotConfiguredError(
            "Cloudflare R2 storage is not configured. Set R2_ENDPOINT_URL, "
            "R2_BUCKET_NAME, R2_ACCESS_KEY_ID, and R2_SECRET_ACCESS_KEY."
        )

    return boto3.client(
        "s3",
        endpoint_url=settings.r2_endpoint_url,
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key,
        region_name=settings.r2_region,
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
    """Upload bytes to the private R2 bucket."""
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


def delete_private_object(object_key: str) -> None:
    """Delete an object from the private R2 bucket."""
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
    """Generate a short-lived signed download URL (default 5 minutes)."""
    if expires_in_seconds <= 0 or expires_in_seconds > 3600:
        raise ValueError("expires_in_seconds must be between 1 and 3600.")

    client = _get_r2_client()
    try:
        return client.generate_presigned_url(
            "get_object",
            Params={"Bucket": settings.r2_bucket_name, "Key": object_key},
            ExpiresIn=expires_in_seconds,
        )
    except (BotoCoreError, ClientError) as exc:
        raise StorageError("Failed to generate presigned download URL.") from exc
