import io
import zipfile

import pymupdf
import pytest

from app.services.extractor import (
    DocumentExtractionError,
    EmptyDocumentError,
    UnsupportedScannedDocumentError,
    extract_document_text,
)


def _make_pdf(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def _make_docx(include_content: bool = True) -> bytes:
    if include_content:
        body_xml = """
        <w:p>
          <w:pPr><w:pStyle w:val="Heading1"/></w:pPr>
          <w:r><w:t>Introduction</w:t></w:r>
        </w:p>
        <w:p>
          <w:r><w:t>KnowBase AI extracts DOCX paragraphs cleanly.</w:t></w:r>
        </w:p>
        <w:tbl>
          <w:tr>
            <w:tc><w:p><w:r><w:t>Key</w:t></w:r></w:p></w:tc>
            <w:tc><w:p><w:r><w:t>Value</w:t></w:r></w:p></w:tc>
          </w:tr>
          <w:tr>
            <w:tc><w:p><w:r><w:t>Engine</w:t></w:r></w:p></w:tc>
            <w:tc><w:p><w:r><w:t>FastAPI</w:t></w:r></w:p></w:tc>
          </w:tr>
        </w:tbl>
        """
    else:
        body_xml = ""

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{body_xml}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("word/document.xml", document_xml)
    return buf.getvalue()


def test_extract_pdf_preserves_exact_page_numbers() -> None:
    pdf_bytes = _make_pdf(["Page one text.", "", "Page three text."])
    result = extract_document_text(pdf_bytes, "pdf")

    assert result.file_type == "pdf"
    assert result.page_count == 3
    assert len(result.segments) == 2
    assert result.segments[0].page_number == 1
    assert result.segments[0].location_label == "Page 1"
    assert "Page one text." in result.segments[0].text
    assert result.segments[1].page_number == 3
    assert result.segments[1].location_label == "Page 3"


def test_extract_scanned_or_blank_pdf_raises_unsupported() -> None:
    blank_pdf = _make_pdf(["", ""])
    with pytest.raises(UnsupportedScannedDocumentError):
        extract_document_text(blank_pdf, "pdf")


def test_extract_docx_paragraphs_and_tables_without_fake_pages() -> None:
    docx_bytes = _make_docx(include_content=True)
    result = extract_document_text(docx_bytes, "docx")

    assert result.file_type == "docx"
    assert result.page_count is None
    assert all(seg.page_number is None for seg in result.segments)
    assert any(seg.section_title == "Introduction" for seg in result.segments)
    assert any(
        seg.location_label.startswith("Table ") and "Engine | FastAPI" in seg.text
        for seg in result.segments
    )


def test_extract_txt_success() -> None:
    result = extract_document_text(b"\xef\xbb\xbfHello KnowBase!", "txt")
    assert result.file_type == "txt"
    assert result.page_count is None
    assert len(result.segments) == 1
    assert result.segments[0].text == "Hello KnowBase!"
    assert result.segments[0].page_number is None
    assert result.segments[0].location_label == "Text Document"


def test_extract_empty_and_malformed_files() -> None:
    with pytest.raises(EmptyDocumentError):
        extract_document_text(b"", "txt")

    with pytest.raises(EmptyDocumentError):
        extract_document_text(b"   \n\t ", "txt")

    with pytest.raises(EmptyDocumentError):
        extract_document_text(_make_docx(include_content=False), "docx")

    with pytest.raises(DocumentExtractionError):
        extract_document_text(b"not-a-pdf", "pdf")

    with pytest.raises(DocumentExtractionError):
        extract_document_text(b"not-a-docx", "docx")

    with pytest.raises(DocumentExtractionError):
        extract_document_text(b"\xff\xfe\x00\x01", "txt")
