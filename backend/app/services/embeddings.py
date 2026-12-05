import logging
import time

from google import genai
from google.genai import errors as genai_errors
from google.genai import types

from app.core.config import settings

logger = logging.getLogger(__name__)

DEFAULT_BATCH_SIZE = 50
MAX_RETRIES = 3
BASE_BACKOFF_SECONDS = 1.0


class EmbeddingNotConfiguredError(RuntimeError):
    """Raised when GEMINI_API_KEY is not configured."""


class EmbeddingRateLimitError(RuntimeError):
    """Raised when Gemini API rate limits persist after retries."""


class EmbeddingServiceError(RuntimeError):
    """Raised when Gemini embedding generation fails."""


def is_gemini_configured() -> bool:
    """Return True when GEMINI_API_KEY is set."""
    return bool(settings.gemini_api_key)


def _get_client() -> genai.Client:
    if not settings.gemini_api_key:
        raise EmbeddingNotConfiguredError(
            "GEMINI_API_KEY is not configured in backend environment settings."
        )
    return genai.Client(api_key=settings.gemini_api_key)


def _is_rate_limit_error(exc: Exception) -> bool:
    code = getattr(exc, "code", None)
    if code == 429:
        return True
    msg = str(exc).upper()
    return "429" in msg or "RESOURCE_EXHAUSTED" in msg or "RATE" in msg


def _embed_with_retry(
    client: genai.Client,
    contents: list[str] | str,
    task_type: str,
) -> list[list[float]]:
    config = types.EmbedContentConfig(
        task_type=task_type,
        output_dimensionality=settings.embedding_dimensions,
    )

    last_exc: Exception | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = client.models.embed_content(
                model=settings.embedding_model,
                contents=contents,
                config=config,
            )
            vectors = [list(emb.values) for emb in (response.embeddings or [])]
            expected_count = 1 if isinstance(contents, str) else len(contents)
            if len(vectors) != expected_count:
                raise EmbeddingServiceError(
                    f"Expected {expected_count} embeddings, received {len(vectors)}."
                )
            for vec in vectors:
                if len(vec) != settings.embedding_dimensions:
                    raise EmbeddingServiceError(
                        f"Expected {settings.embedding_dimensions} dimensions, got {len(vec)}."
                    )
            return vectors
        except genai_errors.APIError as exc:
            last_exc = exc
            if _is_rate_limit_error(exc) and attempt < MAX_RETRIES:
                delay = BASE_BACKOFF_SECONDS * (2**attempt)
                logger.warning("Gemini embedding rate-limited; retrying in %.1fs", delay)
                time.sleep(delay)
                continue
            if _is_rate_limit_error(exc):
                raise EmbeddingRateLimitError(
                    "Gemini embedding rate limit exceeded after retries."
                ) from exc
            raise EmbeddingServiceError("Gemini embedding API request failed.") from exc
        except EmbeddingServiceError:
            raise
        except Exception as exc:
            raise EmbeddingServiceError("Unexpected error during embedding generation.") from exc

    raise EmbeddingRateLimitError("Gemini embedding rate limit exceeded.") from last_exc


def embed_document_chunks(
    texts: list[str],
    batch_size: int = DEFAULT_BATCH_SIZE,
) -> list[list[float]]:
    """Embed document chunks in batches using RETRIEVAL_DOCUMENT task type."""
    if not texts:
        return []
    if batch_size <= 0:
        raise ValueError("batch_size must be positive.")

    client = _get_client()
    all_vectors: list[list[float]] = []

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        all_vectors.extend(
            _embed_with_retry(client, batch, task_type="RETRIEVAL_DOCUMENT")
        )

    return all_vectors


def embed_query(text: str) -> list[float]:
    """Embed a user search query using RETRIEVAL_QUERY task type."""
    cleaned = text.strip()
    if not cleaned:
        raise ValueError("Query text cannot be empty.")

    client = _get_client()
    vectors = _embed_with_retry(client, cleaned, task_type="RETRIEVAL_QUERY")
    return vectors[0]
