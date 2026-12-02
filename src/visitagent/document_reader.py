"""DOCX readers for VisitAgent source documents."""

from __future__ import annotations

from pathlib import Path

from docx import Document


def _normalize_header(value: str) -> str:
    return "".join(
        character for character in value.replace("\u200c", " ").strip()
        if not character.isspace()
    ).replace("ي", "ی").replace("ك", "ک")


def extract_agreement_descriptions(path: str | Path) -> list[str]:
    """Read only the agreement-description column from a DOCX table.

    The header must explicitly contain «شرح توافق». Other columns, including
    executing unit and deadline, are deliberately ignored.
    """
    source = Path(path)
    if source.suffix.lower() != ".docx":
        raise ValueError("Only .docx files are supported for agreement extraction.")
    if not source.is_file():
        raise FileNotFoundError(source)

    document = Document(source)
    descriptions: list[str] = []
    for table in document.tables:
        if not table.rows:
            continue
        header_cells = table.rows[0].cells
        column_index = next(
            (
                index for index, cell in enumerate(header_cells)
                if "شرحتوافق" in _normalize_header(cell.text)
            ),
            None,
        )
        if column_index is None:
            continue
        for row in table.rows[1:]:
            if column_index >= len(row.cells):
                continue
            description = " ".join(row.cells[column_index].text.split()).strip()
            if description:
                descriptions.append(description)
    if not descriptions:
        raise ValueError(
            "No non-empty «شرح توافق» column was found in the DOCX tables."
        )
    return descriptions


def extract_review_document_text(path: str | Path) -> str:
    """Extract raw paragraphs and table cells from a review DOCX without guessing field mappings.

    This is a safe preview stage only. It does not interpret scores, descriptions,
    or checklist columns and does not register anything in the local database.
    """
    source = Path(path)
    if source.suffix.lower() != ".docx":
        raise ValueError("Only .docx files are supported for review-document preview.")
    if not source.is_file():
        raise FileNotFoundError(source)

    document = Document(source)
    parts: list[str] = []
    for block in document.iter_inner_content():
        if hasattr(block, "rows"):
            for row in block.rows:
                cells = [" ".join(cell.text.split()) for cell in row.cells]
                if any(cells):
                    parts.append(" | ".join(cells))
        else:
            paragraph = " ".join(block.text.split())
            if paragraph:
                parts.append(paragraph)
    if not parts:
        raise ValueError("No readable text or table content was found in the review DOCX.")
    return "\n".join(parts)
