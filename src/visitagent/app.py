"""VisitAgent desktop entry point."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget

from visitagent.storage import LocalStore


def data_directory() -> Path:
    """Return a writable per-user data directory, not the install directory."""
    base = Path.home() / "AppData" / "Local" / "VisitAgent" / "Data"
    base.mkdir(parents=True, exist_ok=True)
    return base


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
