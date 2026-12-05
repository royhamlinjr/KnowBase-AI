import uuid
from dataclasses import dataclass

from app.services.extractor import ExtractionResult

# Character-based defaults (~4 English characters ≈ 1 token):
# 1800 chars ≈ ~450 tokens; 300 chars ≈ ~75 tokens overlap.
# Well below gemini-embedding-001's 2,048-token input limit.
DEFAULT_CHUNK_SIZE_CHARS = 1800
DEFAULT_CHUNK_OVERLAP_CHARS = 300


@dataclass(frozen=True)
class TextChunk:
    """A single retrievable chunk with preserved document and source metadata."""

    document_id: uuid.UUID
    chunk_index: int
    content: str
    page_number: int | None
    section_title: str | None
    location_label: str


def _find_split_end(text: str, start: int, max_end: int) -> int:
    """Find a clean boundary <= max_end without splitting mid-word when possible."""
    if max_end >= len(text):
        return len(text)

    window = text[start:max_end]
    min_acceptable = max(1, len(window) // 2)

    for sep in ("\n\n", "\n", ". ", "? ", "! ", " "):
        pos = window.rfind(sep)
        if pos >= min_acceptable:
            return start + pos + len(sep)

    return max_end


def _split_text(text: str, chunk_size: int, chunk_overlap: int) -> list[str]:
    """Split a single segment's text into overlapping, non-empty chunks."""
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    length = len(cleaned)

    while start < length:
        max_end = min(start + chunk_size, length)
        end = _find_split_end(cleaned, start, max_end)
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= length:
            break

        next_start = max(0, end - chunk_overlap)
        # Snap next_start forward to a word boundary if it lands mid-word
        if next_start > 0 and next_start < end and not cleaned[next_start - 1].isspace():
            space_pos = cleaned.find(" ", next_start, end)
            if space_pos != -1:
                next_start = space_pos + 1

        # Guarantee forward progress
        if next_start <= start:
            next_start = end

        start = next_start

    return chunks


def chunk_extraction_result(
    document_id: uuid.UUID,
    extraction: ExtractionResult,
    chunk_size: int = DEFAULT_CHUNK_SIZE_CHARS,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP_CHARS,
) -> list[TextChunk]:
    """
    Split extracted document segments into overlapping chunks.

    Chunks are created per-segment so PDF page boundaries and DOCX section
    metadata are never blurred across chunks.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be >= 0 and less than chunk_size.")

    result: list[TextChunk] = []
    chunk_index = 0

    for segment in extraction.segments:
        pieces = _split_text(segment.text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for piece in pieces:
            result.append(
                TextChunk(
                    document_id=document_id,
                    chunk_index=chunk_index,
                    content=piece,
                    page_number=segment.page_number,
                    section_title=segment.section_title,
                    location_label=segment.location_label,
                )
            )
            chunk_index += 1

    return result
