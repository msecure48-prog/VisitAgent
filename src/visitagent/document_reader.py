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
                if "شرح توافق" in _normalize_header(cell.text)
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
