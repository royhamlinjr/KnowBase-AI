import io
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass

import pymupdf

try:
    import docx as _python_docx
except ImportError:
    _python_docx = None


class DocumentExtractionError(ValueError):
    """Base error raised when document text extraction fails."""


class EmptyDocumentError(DocumentExtractionError):
    """Raised when a document contains no extractable text."""


class UnsupportedScannedDocumentError(DocumentExtractionError):
    """Raised when a PDF appears to be scanned or image-only with no selectable text."""


@dataclass(frozen=True)
class ExtractedSegment:
    """A unit of extracted text with reliable source location metadata."""

    text: str
    page_number: int | None
    section_title: str | None
    location_label: str


@dataclass(frozen=True)
class ExtractionResult:
    """Structured extraction output for a document."""

    file_type: str
    page_count: int | None
    segments: list[ExtractedSegment]


def _extract_pdf(data: bytes) -> ExtractionResult:
    try:
        pdf = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:
        raise DocumentExtractionError("Malformed or unreadable PDF file.") from exc

    try:
        page_count = len(pdf)
        if page_count == 0:
            raise EmptyDocumentError("PDF has no pages.")

        segments: list[ExtractedSegment] = []
        for idx, page in enumerate(pdf, start=1):
            text = (page.get_text("text") or "").strip()
            if text:
                segments.append(
                    ExtractedSegment(
                        text=text,
                        page_number=idx,
                        section_title=None,
                        location_label=f"Page {idx}",
                    )
                )

        if not segments:
            raise UnsupportedScannedDocumentError(
                "This PDF contains no extractable text (it appears to be scanned "
                "or image-only), which is not supported in this version."
            )

        return ExtractionResult(
            file_type="pdf",
            page_count=page_count,
            segments=segments,
        )
    finally:
        pdf.close()


def _extract_docx_with_python_docx(data: bytes) -> ExtractionResult:
    assert _python_docx is not None
    try:
        document = _python_docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise DocumentExtractionError("Malformed or unreadable DOCX file.") from exc

    segments: list[ExtractedSegment] = []
    current_section: str | None = None

    for idx, para in enumerate(document.paragraphs, start=1):
        text = para.text.strip()
        if not text:
            continue

        style_name = para.style.name if para.style else ""
        if style_name.startswith("Heading"):
            current_section = text

        location = (
            f"Section: {current_section} (Paragraph {idx})"
            if current_section
            else f"Paragraph {idx}"
        )
        segments.append(
            ExtractedSegment(
                text=text,
                page_number=None,
                section_title=current_section,
                location_label=location,
            )
        )

    for t_idx, table in enumerate(document.tables, start=1):
        rows_text: list[str] = []
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                rows_text.append(" | ".join(cells))
        if rows_text:
            segments.append(
                ExtractedSegment(
                    text="\n".join(rows_text),
                    page_number=None,
                    section_title=current_section,
                    location_label=f"Table {t_idx}",
                )
            )

    if not segments:
        raise EmptyDocumentError("DOCX document contains no extractable text.")

    return ExtractionResult(
        file_type="docx",
        page_count=None,
        segments=segments,
    )


def _extract_docx_xml_fallback(data: bytes) -> ExtractionResult:
    """Pure-Python OOXML fallback when lxml/python-docx native DLLs are unavailable."""
    w_ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            if "word/document.xml" not in zf.namelist():
                raise DocumentExtractionError("Malformed DOCX: missing word/document.xml.")
            xml_bytes = zf.read("word/document.xml")
        root = ET.fromstring(xml_bytes)
    except DocumentExtractionError:
        raise
    except Exception as exc:
        raise DocumentExtractionError("Malformed or unreadable DOCX file.") from exc

    body = root.find(f"{w_ns}body")
    if body is None:
        raise EmptyDocumentError("DOCX document contains no body.")

    segments: list[ExtractedSegment] = []
    current_section: str | None = None
    para_idx = 0
    table_idx = 0

    for child in body:
        if child.tag == f"{w_ns}p":
            para_idx += 1
            text = "".join(t.text or "" for t in child.iter(f"{w_ns}t")).strip()
            if not text:
                continue

            p_style = child.find(f"{w_ns}pPr/{w_ns}pStyle")
            style_val = p_style.attrib.get(f"{w_ns}val", "") if p_style is not None else ""
            if style_val.startswith("Heading"):
                current_section = text

            location = (
                f"Section: {current_section} (Paragraph {para_idx})"
                if current_section
                else f"Paragraph {para_idx}"
            )
            segments.append(
                ExtractedSegment(
                    text=text,
                    page_number=None,
                    section_title=current_section,
                    location_label=location,
                )
            )
        elif child.tag == f"{w_ns}tbl":
            table_idx += 1
            rows_text: list[str] = []
            for row in child.findall(f"{w_ns}tr"):
                cells = [
                    "".join(t.text or "" for t in cell.iter(f"{w_ns}t")).strip()
                    for cell in row.findall(f"{w_ns}tc")
                ]
                non_empty = [c for c in cells if c]
                if non_empty:
                    rows_text.append(" | ".join(non_empty))
            if rows_text:
                segments.append(
                    ExtractedSegment(
                        text="\n".join(rows_text),
                        page_number=None,
                        section_title=current_section,
                        location_label=f"Table {table_idx}",
                    )
                )

    if not segments:
        raise EmptyDocumentError("DOCX document contains no extractable text.")

    return ExtractionResult(
        file_type="docx",
        page_count=None,
        segments=segments,
    )


def _extract_docx(data: bytes) -> ExtractionResult:
    if _python_docx is not None:
        return _extract_docx_with_python_docx(data)
    return _extract_docx_xml_fallback(data)


def _extract_txt(data: bytes) -> ExtractionResult:
    if not data:
        raise EmptyDocumentError("TXT file is empty.")

    try:
        text = data.decode("utf-8-sig").strip()
    except UnicodeDecodeError as exc:
        raise DocumentExtractionError("TXT file is not valid UTF-8 text.") from exc

    if not text:
        raise EmptyDocumentError("TXT file contains only whitespace.")

    return ExtractionResult(
        file_type="txt",
        page_count=None,
        segments=[
            ExtractedSegment(
                text=text,
                page_number=None,
                section_title=None,
                location_label="Text Document",
            )
        ],
    )


def extract_document_text(data: bytes, file_type: str) -> ExtractionResult:
    """Extract text and source metadata from PDF, DOCX, or TXT bytes."""
    if not data:
        raise EmptyDocumentError("Document file is empty.")

    normalized = file_type.lower().lstrip(".")
    if normalized == "pdf":
        return _extract_pdf(data)
    if normalized == "docx":
        return _extract_docx(data)
    if normalized == "txt":
        return _extract_txt(data)

    raise DocumentExtractionError(f"Unsupported file type: {file_type}")
