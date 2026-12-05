from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from google.genai import errors as genai_errors

from app.core.config import settings
from app.services import embeddings


def _fake_response(count: int, dims: int = 768):
    return SimpleNamespace(
        embeddings=[SimpleNamespace(values=[0.1] * dims) for _ in range(count)]
    )


def test_embeddings_raises_when_unconfigured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", None)
    assert embeddings.is_gemini_configured() is False

    with pytest.raises(embeddings.EmbeddingNotConfiguredError):
        embeddings.embed_query("What is KnowBase AI?")


def test_embed_document_chunks_batches_with_retrieval_document(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "test-gemini-key")
    monkeypatch.setattr(settings, "embedding_model", "gemini-embedding-001")
    monkeypatch.setattr(settings, "embedding_dimensions", 768)

    mock_client = MagicMock()
    mock_client.models.embed_content.side_effect = [
        _fake_response(2, 768),
        _fake_response(1, 768),
    ]
    monkeypatch.setattr(embeddings.genai, "Client", MagicMock(return_value=mock_client))

    vectors = embeddings.embed_document_chunks(["c1", "c2", "c3"], batch_size=2)
    assert len(vectors) == 3
    assert all(len(v) == 768 for v in vectors)
    assert mock_client.models.embed_content.call_count == 2

    first_call = mock_client.models.embed_content.call_args_list[0]
    assert first_call.kwargs["model"] == "gemini-embedding-001"
    assert first_call.kwargs["contents"] == ["c1", "c2"]
    assert first_call.kwargs["config"].task_type == "RETRIEVAL_DOCUMENT"
    assert first_call.kwargs["config"].output_dimensionality == 768


def test_embed_query_uses_retrieval_query(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "test-gemini-key")
    monkeypatch.setattr(settings, "embedding_model", "gemini-embedding-001")
    monkeypatch.setattr(settings, "embedding_dimensions", 768)

    mock_client = MagicMock()
    mock_client.models.embed_content.return_value = _fake_response(1, 768)
    monkeypatch.setattr(embeddings.genai, "Client", MagicMock(return_value=mock_client))

    vec = embeddings.embed_query("How does KnowBase AI work?")
    assert len(vec) == 768

    call_kwargs = mock_client.models.embed_content.call_args.kwargs
    assert call_kwargs["config"].task_type == "RETRIEVAL_QUERY"
    assert call_kwargs["config"].output_dimensionality == 768


def test_embed_rate_limit_retries_and_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "gemini_api_key", "test-gemini-key")
    monkeypatch.setattr(embeddings.time, "sleep", lambda _: None)

    rate_err = genai_errors.APIError(429, {"error": {"message": "RESOURCE_EXHAUSTED"}}, None)
    mock_client = MagicMock()
    mock_client.models.embed_content.side_effect = rate_err
    monkeypatch.setattr(embeddings.genai, "Client", MagicMock(return_value=mock_client))

    with pytest.raises(embeddings.EmbeddingRateLimitError):
        embeddings.embed_query("rate limited query")

    assert mock_client.models.embed_content.call_count == embeddings.MAX_RETRIES + 1
