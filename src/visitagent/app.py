"""VisitAgent desktop entry point."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget

from visitagent.storage import LocalStore


def data_directory() -> Path:
    """Prefer the agreed D-drive data folder; fall back to the user profile."""
    preferred = Path("D:/VisitAgent/Data")
    fallback = Path.home() / "AppData" / "Local" / "VisitAgent" / "Data"
    for candidate in (preferred, fallback):
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            probe = candidate / ".write_test"
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            return candidate
        except OSError:
            continue
    raise OSError("VisitAgent cannot find a writable local data directory.")


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("VisitAgent | عامل ثبت بازدید و بازرسی")
        self.resize(1100, 720)
        self.store = LocalStore(data_directory() / "visitagent.sqlite3")

        title = QLabel("عامل ثبت برنامه‌های بازدید و بازرسی")
        title.setObjectName("appTitle")
        subtitle = QLabel(
            "نسخه اولیه زیرساخت — هنوز به سامانه اداره متصل نشده است."
        )
        subtitle.setWordWrap(True)
        layout = QVBoxLayout()
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addStretch(1)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)
        self.setStyleSheet(
            "QMainWindow { background: #f5f7fb; }"
            "QLabel { color: #172033; font-size: 15px; padding: 8px; }"
            "QLabel#appTitle { font-size: 24px; font-weight: 700; }"
        )


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
