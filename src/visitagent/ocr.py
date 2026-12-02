"""Offline Persian OCR adapter using a locally bundled Tesseract runtime."""
from __future__ import annotations
import os
import shutil
import subprocess
import sys
from pathlib import Path

class OCRError(RuntimeError):
    """Raised when the offline OCR engine or Persian language model is unavailable."""

def _runtime_roots() -> list[Path]:
    roots = []
    if getattr(sys, "frozen", False):
        roots.extend([Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)), Path(sys.executable).resolve().parent])
    roots.append(Path(__file__).resolve().parents[2])
    return roots

def find_tesseract() -> Path | None:
    for root in _runtime_roots():
        for relative in (Path("resources/ocr/tesseract/tesseract.exe"), Path("resources/ocr/tesseract.exe"), Path("tesseract/tesseract.exe")):
            candidate = root / relative
            if candidate.is_file():
                return candidate
    located = shutil.which("tesseract")
    return Path(located) if located else None

def find_tessdata(executable: Path) -> Path | None:
    candidates = []
    for root in _runtime_roots():
        candidates.extend([root / "resources/ocr/tessdata", root / "tessdata", root / "tesseract/tessdata"])
    candidates.extend([executable.parent / "tessdata", executable.parent.parent / "tessdata"])
    configured = os.environ.get("TESSDATA_PREFIX")
    if configured:
        candidates.insert(0, Path(configured))
    return next((p for p in candidates if (p / "fas.traineddata").is_file()), None)

def ocr_is_available() -> bool:
    exe = find_tesseract()
    return bool(exe and find_tessdata(exe))

def recognize_image(image_path: str | Path, language: str = "fas") -> str:
    source = Path(image_path)
    if not source.is_file():
        raise FileNotFoundError(source)
    executable = find_tesseract()
    if executable is None:
        raise OCRError("موتور OCR آفلاین پیدا نشد. نسخه قابل‌حمل Tesseract باید کنار برنامه قرار گیرد.")
    tessdata = find_tessdata(executable)
    if tessdata is None:
        raise OCRError("داده زبانی فارسی (fas.traineddata) نصب یا همراه برنامه بسته‌بندی نشده است.")
    command = [str(executable), str(source), "stdout", "--tessdata-dir", str(tessdata), "-l", language, "--psm", "6"]
    try:
        completed = subprocess.run(command, check=False, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired as exc:
        raise OCRError("زمان پردازش OCR به پایان رسید؛ تصویر را کوچک‌تر کنید.") from exc
    if completed.returncode != 0:
        details = (completed.stderr or completed.stdout).strip()
        raise OCRError(f"اجرای OCR ناموفق بود: {details[:500]}")
    return completed.stdout.strip()
