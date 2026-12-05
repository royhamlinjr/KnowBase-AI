import uuid

import pytest

from app.services.chunker import chunk_extraction_result
from app.services.extractor import ExtractedSegment, ExtractionResult


def test_short_document_produces_single_chunk() -> None:
    doc_id = uuid.uuid4()
    extraction = ExtractionResult(
        file_type="txt",
        page_count=None,
        segments=[
            ExtractedSegment(
                text="Short document text.",
                page_number=None,
                section_title=None,
                location_label="Text Document",
            )
        ],
    )

    chunks = chunk_extraction_result(doc_id, extraction, chunk_size=500, chunk_overlap=100)
    assert len(chunks) == 1
    assert chunks[0].document_id == doc_id
    assert chunks[0].chunk_index == 0
    assert chunks[0].content == "Short document text."
    assert chunks[0].location_label == "Text Document"


def test_long_text_splits_with_overlap_and_word_boundaries() -> None:
    doc_id = uuid.uuid4()
    words = [f"word{i:03d}" for i in range(60)]
    long_text = " ".join(words)
    extraction = ExtractionResult(
        file_type="txt",
        page_count=None,
        segments=[
            ExtractedSegment(
                text=long_text,
                page_number=None,
                section_title=None,
                location_label="Text Document",
            )
        ],
    )

    chunks = chunk_extraction_result(doc_id, extraction, chunk_size=120, chunk_overlap=30)
    assert len(chunks) > 2
    assert all(chunk.content for chunk in chunks)
    assert all(len(chunk.content) <= 120 for chunk in chunks)
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))

    # Verify no mid-word split (each word starts with 'word' and is 7 chars)
    for chunk in chunks:
        for token in chunk.content.split():
            assert token.startswith("word") and len(token) == 7

    # Verify overlap: last word of chunk[0] appears in chunk[1]
    last_word_first = chunks[0].content.split()[-1]
    assert last_word_first in chunks[1].content.split()


def test_page_boundaries_and_metadata_preserved() -> None:
    doc_id = uuid.uuid4()
    extraction = ExtractionResult(
        file_type="pdf",
        page_count=2,
        segments=[
            ExtractedSegment(
                text="Alpha beta gamma delta. " * 10,
                page_number=1,
                section_title=None,
                location_label="Page 1",
            ),
            ExtractedSegment(
                text="Epsilon zeta eta theta.",
                page_number=2,
                section_title=None,
                location_label="Page 2",
            ),
        ],
    )

    chunks = chunk_extraction_result(doc_id, extraction, chunk_size=100, chunk_overlap=20)
    page_1_chunks = [c for c in chunks if c.page_number == 1]
    page_2_chunks = [c for c in chunks if c.page_number == 2]

    assert len(page_1_chunks) >= 2
    assert len(page_2_chunks) == 1
    assert all(c.location_label == "Page 1" for c in page_1_chunks)
    assert page_2_chunks[0].location_label == "Page 2"
    assert "Alpha" not in page_2_chunks[0].content
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_docx_section_metadata_preserved() -> None:
    doc_id = uuid.uuid4()
    extraction = ExtractionResult(
        file_type="docx",
        page_count=None,
        segments=[
            ExtractedSegment(
                text="Policy details for remote work.",
                page_number=None,
                section_title="Remote Work",
                location_label="Section: Remote Work (Paragraph 2)",
            )
        ],
    )

    chunks = chunk_extraction_result(doc_id, extraction)
    assert len(chunks) == 1
    assert chunks[0].page_number is None
    assert chunks[0].section_title == "Remote Work"
    assert chunks[0].location_label == "Section: Remote Work (Paragraph 2)"


def test_invalid_chunk_config_raises() -> None:
    doc_id = uuid.uuid4()
    extraction = ExtractionResult(file_type="txt", page_count=None, segments=[])

    with pytest.raises(ValueError):
        chunk_extraction_result(doc_id, extraction, chunk_size=0, chunk_overlap=0)

    with pytest.raises(ValueError):
        chunk_extraction_result(doc_id, extraction, chunk_size=100, chunk_overlap=100)
