from visitagent.file_types import REPORT_FILE_EXTENSIONS


def test_report_attachments_include_common_image_office_and_text_formats():
    expected = {
        ".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp", ".gif",
        ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".pdf", ".txt",
        ".csv", ".rtf", ".odt", ".ods", ".odp",
    }
    assert expected <= REPORT_FILE_EXTENSIONS


def test_report_attachment_extensions_are_normalized_lowercase():
    assert all(extension.startswith(".") for extension in REPORT_FILE_EXTENSIONS)
    assert all(extension == extension.lower() for extension in REPORT_FILE_EXTENSIONS)
