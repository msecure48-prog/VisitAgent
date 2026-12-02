"""Integrity-preserving local storage for original report attachments.

This module treats attachments as opaque bytes: it does not inspect, parse,
preview, OCR-process, or modify their contents.
"""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 digest of a file without interpreting its contents."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_report_file(
    source: str | Path,
    destination: str | Path,
    *,
    expected_sha256: str | None = None,
) -> str:
    """Copy an opaque report file and verify that the stored bytes match the source."""
    source_path = Path(source)
    destination_path = Path(destination)
    expected = expected_sha256 or sha256_file(source_path)
    destination_path.parent.mkdir(parents=True, exist_ok=True)

    if destination_path.exists():
        actual = sha256_file(destination_path)
        if actual != expected:
            raise ValueError(
                "A file already exists at the report storage path but its content hash differs."
            )
        return expected

    try:
        shutil.copy2(source_path, destination_path)
    except OSError:
        destination_path.unlink(missing_ok=True)
        raise
    actual = sha256_file(destination_path)
    if actual != expected:
        try:
            destination_path.unlink(missing_ok=True)
        finally:
            raise OSError("Report file integrity check failed after copying.")
    return expected
