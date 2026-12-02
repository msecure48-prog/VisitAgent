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
