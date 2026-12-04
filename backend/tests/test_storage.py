import uuid
from unittest.mock import MagicMock

import pytest

from app.core.config import settings
from app.services import storage


def test_build_object_key() -> None:
    user_id = uuid.UUID("11111111-1111-1111-1111-111111111111")
    doc_id = uuid.UUID("22222222-2222-2222-2222-222222222222")
    key = storage.build_object_key(user_id, doc_id)
    assert key == "users/11111111-1111-1111-1111-111111111111/22222222-2222-2222-2222-222222222222/original"


def test_storage_raises_when_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "r2_endpoint_url", None)
    monkeypatch.setattr(settings, "r2_bucket_name", None)
    monkeypatch.setattr(settings, "r2_access_key_id", None)
    monkeypatch.setattr(settings, "r2_secret_access_key", None)

    assert storage.is_r2_configured() is False
    with pytest.raises(storage.StorageNotConfiguredError):
        storage.upload_private_object("users/u/d/original", b"hello", "text/plain")


def test_upload_delete_and_presign(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "r2_endpoint_url", "https://example.r2.cloudflarestorage.com")
    monkeypatch.setattr(settings, "r2_bucket_name", "knowbase-private-docs")
    monkeypatch.setattr(settings, "r2_access_key_id", "test-key")
    monkeypatch.setattr(settings, "r2_secret_access_key", "test-secret")

    mock_client = MagicMock()
    mock_client.generate_presigned_url.return_value = "https://signed.example.com/object"
    monkeypatch.setattr(storage.boto3, "client", MagicMock(return_value=mock_client))

    key = "users/u1/d1/original"
    storage.upload_private_object(key, b"pdf-bytes", "application/pdf")
    mock_client.put_object.assert_called_once_with(
        Bucket="knowbase-private-docs",
        Key=key,
        Body=b"pdf-bytes",
        ContentType="application/pdf",
    )

    url = storage.generate_presigned_download_url(key, expires_in_seconds=120)
    assert url == "https://signed.example.com/object"
    mock_client.generate_presigned_url.assert_called_once_with(
        "get_object",
        Params={"Bucket": "knowbase-private-docs", "Key": key},
        ExpiresIn=120,
    )

    storage.delete_private_object(key)
    mock_client.delete_object.assert_called_once_with(
        Bucket="knowbase-private-docs",
        Key=key,
    )
