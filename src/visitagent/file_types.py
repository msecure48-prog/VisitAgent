"""Supported report attachment types.

These files are copied unchanged into the local program folder. Their contents
are never parsed, OCR-processed, previewed, or modified by VisitAgent.
"""

REPORT_FILE_EXTENSIONS = frozenset({
    ".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp", ".gif",
    ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".pdf", ".txt",
    ".csv", ".rtf", ".odt", ".ods", ".odp",
})
