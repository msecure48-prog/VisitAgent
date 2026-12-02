from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches
import fitz

from visitagent.document_reader import extract_agreement_descriptions
from visitagent.document_extractor import extract_document
from visitagent.ocr import OCRError, recognize_image


def test_docx_general_extraction_reads_paragraphs_and_tables(tmp_path):
    path = tmp_path / "source.docx"
    doc = Document()
    doc.add_paragraph("عنوان برنامه")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "کد"
    table.cell(0, 1).text = "123"
    table.cell(1, 0).text = "یگان"
    table.cell(1, 1).text = "یگان الف"
    doc.save(path)
    result = extract_document(path)
    assert result.file_type == "Word"
    assert "عنوان برنامه" in result.text
    assert "یگان الف" in result.text
    assert result.sections[0].tables


def test_xlsx_extraction_keeps_sheet_names_and_values(tmp_path):
    path = tmp_path / "source.xlsx"
    book = Workbook()
    sheet = book.active
    sheet.title = "برنامه‌ها"
    sheet.append(["کد", "شرح"])
    sheet.append(["101", "بازدید"])
    book.save(path)
    result = extract_document(path)
    assert result.file_type == "Excel"
    assert result.sections[0].title == "برنامه‌ها"
    assert "101 | بازدید" in result.text


def test_pptx_extraction_reads_slide_text_and_tables(tmp_path):
    path = tmp_path / "source.pptx"
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1))
    shape.text = "گزارش بازدید"
    presentation.save(path)
    result = extract_document(path)
    assert result.file_type == "PowerPoint"
    assert "گزارش بازدید" in result.text
    assert result.sections[0].kind == "slide"


def test_pdf_extraction_marks_scanned_pages_for_ocr(tmp_path):
    path = tmp_path / "source.pdf"
    pdf = fitz.open()
    pdf.new_page()
    pdf.save(path)
    pdf.close()
    result = extract_document(path)
    assert result.file_type == "PDF"
    assert result.needs_ocr is True
    assert result.warnings


def test_image_is_flagged_for_ocr_not_silently_ignored(tmp_path):
    from PIL import Image
    path = tmp_path / "scan.png"
    Image.new("RGB", (20, 20), "white").save(path)
    result = extract_document(path)
    assert result.needs_ocr is True
    assert result.file_type == "Image"


def test_unsupported_legacy_formats_are_rejected(tmp_path):
    path = tmp_path / "old.xls"
    path.write_text("legacy", encoding="utf-8")
    try:
        extract_document(path)
    except ValueError as exc:
        assert "پشتیبانی نمی‌شود" in str(exc)
    else:
        raise AssertionError("Unsupported legacy formats must fail explicitly.")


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



def test_ocr_reports_missing_local_engine(tmp_path, monkeypatch):
    from visitagent import ocr
    image_path = tmp_path / "scan.png"
    image_path.write_bytes(b"image")
    monkeypatch.setattr(ocr, "find_tesseract", lambda: None)
    try:
        recognize_image(image_path)
    except OCRError as exc:
        assert "Tesseract" in str(exc)
    else:
        raise AssertionError("OCR must fail clearly when the offline engine is absent.")


def test_ocr_requires_persian_language_data(tmp_path, monkeypatch):
    from visitagent import ocr
    image_path = tmp_path / "scan.png"
    image_path.write_bytes(b"image")
    executable = tmp_path / "tesseract.exe"
    executable.write_bytes(b"stub")
    monkeypatch.setattr(ocr, "find_tesseract", lambda: executable)
    monkeypatch.setattr(ocr, "find_tessdata", lambda _exe: None)
    try:
        recognize_image(image_path)
    except OCRError as exc:
        assert "fas.traineddata" in str(exc)
    else:
        raise AssertionError("OCR must require the Persian traineddata file.")
