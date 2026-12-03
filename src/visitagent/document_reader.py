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


def _normalize_review_number(value: str) -> float:
    translated = value.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    translated = translated.replace("٫", ".").replace(",", "").strip()
    try:
        return float(translated)
    except ValueError as exc:
        raise ValueError(f"Invalid numeric value in review DOCX: {value!r}") from exc


def extract_review_items(path: str | Path) -> list[dict[str, object]]:
    """Extract checklist rows using the explicit headers in the review template.

    Expected columns are «شرح بند»، «نمره»، «کیفیت»، «خود رده»،
    «رده مافوق» and «شرح اقدامات». The «ردیف» column is ignored.
    """
    source = Path(path)
    if source.suffix.lower() != ".docx":
        raise ValueError("Only .docx files are supported for review extraction.")
    if not source.is_file():
        raise FileNotFoundError(source)

    document = Document(source)
    aliases = {
        "item_text": ("شرح بند",),
        "score": ("نمره",),
        "execution_quality": ("کیفیت",),
        "own_rank": ("خودرده", "ردهخودی"),
        "superior_rank": ("ردهمافوق",),
        "notes": ("شرحاقدامات", "اقدامات"),
    }
    for table in document.tables:
        if not table.rows:
            continue
        headers = [_normalize_header(cell.text) for cell in table.rows[0].cells]
        indexes: dict[str, int] = {}
        for field, names in aliases.items():
            index = next(
                (i for i, header in enumerate(headers)
                 if any(_normalize_header(name) in header for name in names)),
                None,
            )
            if index is not None:
                indexes[field] = index
        if len(indexes) != len(aliases):
            continue

        extracted: list[dict[str, object]] = []
        for row_number, row in enumerate(table.rows[1:], start=1):
            cells = row.cells
            def cell(field: str) -> str:
                index = indexes[field]
                return " ".join(cells[index].text.split()).strip() if index < len(cells) else ""

            item_text = cell("item_text")
            if not item_text:
                continue
            score_text = cell("score")
            quality_text = cell("execution_quality")
            if not score_text or not quality_text:
                raise ValueError(f"Review row {row_number} has a missing score or quality.")
            score = _normalize_review_number(score_text)
            quality = _normalize_review_number(quality_text)
            if not 0 <= score <= 100:
                raise ValueError(f"Review row {row_number}: score must be between 0 and 100.")
            if not 0 <= quality <= 4:
                raise ValueError(f"Review row {row_number}: quality must be between 0 and 4.")
            extracted.append({
                "item_text": item_text,
                "score": score,
                "execution_quality": quality,
                "own_rank": cell("own_rank"),
                "superior_rank": cell("superior_rank"),
                "notes": cell("notes"),
            })
        if extracted:
            return extracted
    raise ValueError(
        "The review DOCX does not contain a table with all required headers: "
        "شرح بند، نمره، کیفیت، خود رده، رده مافوق، شرح اقدامات."
    )
