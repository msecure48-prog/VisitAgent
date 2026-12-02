"""Offline text extraction for common office documents.

The extractor is deliberately read-only: it never submits extracted data to a portal.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from visitagent.ocr import OCRError, recognize_image


@dataclass(slots=True)
class ExtractedSection:
    """One ordered part of a source document (page, sheet, slide, or document)."""

    kind: str
    title: str
    text: str
    tables: list[list[list[str]]] = field(default_factory=list)


@dataclass(slots=True)
class ExtractionResult:
    """Normalized extraction output suitable for a user confirmation screen."""

    source_path: str
    file_type: str
    text: str
    sections: list[ExtractedSection]
    warnings: list[str] = field(default_factory=list)
    needs_ocr: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_path": self.source_path,
            "file_type": self.file_type,
            "text": self.text,
            "sections": [
                {
                    "kind": item.kind,
                    "title": item.title,
                    "text": item.text,
                    "tables": item.tables,
                }
                for item in self.sections
            ],
            "warnings": list(self.warnings),
            "needs_ocr": self.needs_ocr,
        }


def _clean(value: object) -> str:
    return " ".join(str(value or "").replace("\x00", "").split()).strip()


def _table_text(rows: list[list[str]]) -> str:
    return "\n".join(" | ".join(cell for cell in row) for row in rows if any(row))


def _docx(path: Path) -> list[ExtractedSection]:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    document = Document(path)
    blocks: list[str] = []
    tables: list[list[list[str]]] = []
    for item in document.iter_inner_content():
        if isinstance(item, Paragraph):
            value = _clean(item.text)
            if value:
                blocks.append(value)
        elif isinstance(item, Table):
            rows = [[_clean(cell.text) for cell in row.cells] for row in item.rows]
            tables.append(rows)
            value = _table_text(rows)
            if value:
                blocks.append(value)
    return [ExtractedSection("document", path.name, "\n".join(blocks), tables)]


def _xlsx(path: Path) -> list[ExtractedSection]:
    from openpyxl import load_workbook

    workbook = load_workbook(path, read_only=True, data_only=True)
    sections: list[ExtractedSection] = []
    try:
        for sheet in workbook.worksheets:
            rows = [
                [_clean(value) for value in row]
                for row in sheet.iter_rows(values_only=True)
            ]
            rows = [row for row in rows if any(row)]
            sections.append(
                ExtractedSection("sheet", sheet.title, _table_text(rows), [rows] if rows else [])
            )
    finally:
        workbook.close()
    return sections


def _pptx(path: Path) -> list[ExtractedSection]:
    from pptx import Presentation

    presentation = Presentation(path)
    sections: list[ExtractedSection] = []
    for number, slide in enumerate(presentation.slides, start=1):
        paragraphs: list[str] = []
        tables: list[list[list[str]]] = []
        for shape in slide.shapes:
            if getattr(shape, "has_text_frame", False):
                value = _clean(shape.text)
                if value:
                    paragraphs.append(value)
            if getattr(shape, "has_table", False):
                rows = [
                    [_clean(cell.text) for cell in row.cells]
                    for row in shape.table.rows
                ]
                tables.append(rows)
                value = _table_text(rows)
                if value:
                    paragraphs.append(value)
        sections.append(
            ExtractedSection("slide", f"اسلاید {number}", "\n".join(paragraphs), tables)
        )
    return sections


def _pdf(path: Path, run_ocr: bool = True) -> tuple[list[ExtractedSection], bool]:
    import pymupdf as fitz

    document = fitz.open(path)
    sections: list[ExtractedSection] = []
    needs_ocr = False
    try:
        for number, page in enumerate(document, start=1):
            value = page.get_text("text").strip()
            page_needs_ocr = not bool(value)
            if page_needs_ocr and run_ocr:
                try:
                    pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                    import tempfile
                    with tempfile.TemporaryDirectory(prefix="visitagent_ocr_") as folder:
                        image_path = Path(folder) / f"page_{number}.png"
                        pixmap.save(image_path)
                        value = recognize_image(image_path)
                    page_needs_ocr = not bool(value)
                except OCRError:
                    pass
            needs_ocr = needs_ocr or page_needs_ocr
            sections.append(ExtractedSection("page", f"صفحه {number}", value))
    finally:
        document.close()
    return sections, needs_ocr


def extract_document(path: str | Path, *, run_ocr: bool = True) -> ExtractionResult:
    """Extract text and tables from DOCX, XLSX, PPTX, and PDF without network access."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(source)

    extension = source.suffix.lower()
    warnings: list[str] = []
    needs_ocr = False
    if extension == ".docx":
        sections = _docx(source)
        file_type = "Word"
    elif extension == ".xlsx":
        sections = _xlsx(source)
        file_type = "Excel"
    elif extension == ".pptx":
        sections = _pptx(source)
        file_type = "PowerPoint"
    elif extension == ".pdf":
        sections, needs_ocr = _pdf(source, run_ocr=run_ocr)
        file_type = "PDF"
        if needs_ocr:
            warnings.append("برخی صفحات اسکن‌شده‌اند و OCR برای آن‌ها انجام نشد؛ موتور یا مدل فارسی در دسترس نیست.")
    elif extension in {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp"}:
        file_type = "Image"
        needs_ocr = True
        image_text = ""
        if run_ocr:
            try:
                image_text = recognize_image(source)
                needs_ocr = not bool(image_text)
            except OCRError as exc:
                warnings.append(str(exc))
        sections = [ExtractedSection("image", source.name, image_text)]
        if needs_ocr and not warnings:
            warnings.append("متن تصویر با OCR استخراج نشد یا موتور OCR در دسترس نیست.")
    else:
        raise ValueError(
            "فرمت پشتیبانی نمی‌شود. فرمت‌های فعلی: DOCX، XLSX، PPTX، PDF و تصاویر رایج."
        )

    text = "\n\n".join(
        f"{section.title}\n{section.text}".strip()
        for section in sections
        if section.text.strip()
    )
    if not text and not needs_ocr:
        warnings.append("متن قابل استخراجی در این فایل پیدا نشد.")
    return ExtractionResult(
        source_path=str(source.resolve()),
        file_type=file_type,
        text=text,
        sections=sections,
        warnings=warnings,
        needs_ocr=needs_ocr,
    )
