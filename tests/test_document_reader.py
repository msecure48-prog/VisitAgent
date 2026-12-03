from docx import Document

from visitagent.document_reader import extract_agreement_descriptions


def test_docx_reader_extracts_only_agreement_description_column(tmp_path):
    path = tmp_path / "agreements.docx"
    document = Document()
    table = document.add_table(rows=1, cols=3)
    table.rows[0].cells[0].text = "ردیف"
    table.rows[0].cells[1].text = "شرح توافق"
    table.rows[0].cells[2].text = "یگان اجراکننده / مهلت اجرا"
    row = table.add_row().cells
    row[0].text = "1"
    row[1].text = "تکمیل و ارسال گزارش"
    row[2].text = "یگان الف - 1405/10/01"
    document.save(path)
    assert extract_agreement_descriptions(path) == ["تکمیل و ارسال گزارش"]


def test_docx_reader_rejects_missing_description_column(tmp_path):
    path = tmp_path / "wrong.docx"
    document = Document()
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "یگان اجراکننده"
    table.rows[0].cells[1].text = "مهلت اجرا"
    document.save(path)
    try:
        extract_agreement_descriptions(path)
    except ValueError as exc:
        assert "شرح توافق" in str(exc)
    else:
        raise AssertionError("A DOCX without the agreement description column must fail.")


def test_docx_reader_rejects_non_docx_files(tmp_path):
    path = tmp_path / "agreements.doc"
    path.write_text("not a docx", encoding="utf-8")
    try:
        extract_agreement_descriptions(path)
    except ValueError as exc:
        assert ".docx" in str(exc)
    else:
        raise AssertionError("Legacy .doc files must not be treated as DOCX.")


def test_review_docx_preview_reads_paragraphs_and_tables_without_mapping(tmp_path):
    from visitagent.document_reader import extract_review_document_text

    path = tmp_path / "review.docx"
    document = Document()
    document.add_paragraph("گزارش بازبینه")
    table = document.add_table(rows=1, cols=3)
    table.rows[0].cells[0].text = "شرح بند"
    table.rows[0].cells[1].text = "نمره"
    table.rows[0].cells[2].text = "توضیحات"
    row = table.add_row().cells
    row[0].text = "رعایت دستورالعمل"
    row[1].text = "90"
    row[2].text = "مورد تأیید"
    document.save(path)

    result = extract_review_document_text(path)
    assert "گزارش بازبینه" in result
    assert "شرح بند | نمره | توضیحات" in result
    assert "رعایت دستورالعمل | 90 | مورد تأیید" in result


def test_review_docx_preview_rejects_non_docx(tmp_path):
    from visitagent.document_reader import extract_review_document_text

    path = tmp_path / "review.pdf"
    path.write_text("not a Word file", encoding="utf-8")
    try:
        extract_review_document_text(path)
    except ValueError as exc:
        assert ".docx" in str(exc)
    else:
        raise AssertionError("Review preview must accept only DOCX files.")


def test_extract_review_items_maps_template_columns_and_persian_numbers(tmp_path):
    from visitagent.document_reader import extract_review_items

    path = tmp_path / "review-template.docx"
    document = Document()
    table = document.add_table(rows=1, cols=7)
    headers = ["ردیف", "شرح بند", "نمره", "کیفیت", "خود رده", "رده مافوق", "شرح اقدامات"]
    for cell, value in zip(table.rows[0].cells, headers):
        cell.text = value
    row = table.add_row().cells
    values = ["۱", "بررسی وضعیت عوامل دربان و قرقاول درب جبهه مهران", "۹۵", "۳٫۸", "۵", "۰", "شرح اقدامات انجام شده مهران"]
    for cell, value in zip(row, values):
        cell.text = value
    document.save(path)

    result = extract_review_items(path)
    assert result == [{
        "item_text": values[1],
        "score": 95.0,
        "execution_quality": 3.8,
        "own_rank": "۵",
        "superior_rank": "۰",
        "notes": values[6],
    }]


def test_extract_review_items_rejects_missing_template_columns(tmp_path):
    from visitagent.document_reader import extract_review_items

    path = tmp_path / "incomplete-review.docx"
    document = Document()
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "شرح بند"
    table.rows[0].cells[1].text = "نمره"
    document.save(path)
    try:
        extract_review_items(path)
    except ValueError as exc:
        assert "شرح بند" in str(exc)
    else:
        raise AssertionError("An incomplete review template must fail.")
