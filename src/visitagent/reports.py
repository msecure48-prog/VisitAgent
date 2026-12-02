"""Searchable program reports and Excel export."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout,
)


REPORT_COLUMNS = [
    ("program_code", "کد برنامه"),
    ("visitor_unit", "یگان بازدیدکننده"),
    ("visited_unit", "یگان بازدیدشونده"),
    ("start_date", "تاریخ شروع"),
    ("end_date", "تاریخ پایان"),
    ("program_type", "نوع برنامه"),
    ("inspection_type", "نوع بازدید/بازرسی"),
    ("completion_status", "وضعیت نهایی"),
    ("group_personnel", "اعضای گروه"),
    ("commendation_personnel", "تشویق‌شدگان"),
    ("discipline_personnel", "تنبیه‌شدگان"),
]


def export_reports_to_excel(rows: Iterable[object], destination: str | Path) -> Path:
    """Write filtered program rows to a formatted, right-to-left XLSX workbook."""
    output = Path(destination)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "گزارش برنامه‌ها"
    sheet.sheet_view.rightToLeft = True
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(REPORT_COLUMNS))}1"
    for column, (_, title) in enumerate(REPORT_COLUMNS, start=1):
        cell = sheet.cell(row=1, column=column, value=title)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1F4E78")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row_index, record in enumerate(rows, start=2):
        for column, (key, _) in enumerate(REPORT_COLUMNS, start=1):
            value = record[key] if key in record.keys() else ""
            cell = sheet.cell(row=row_index, column=column, value=value or "")
            cell.alignment = Alignment(horizontal="right", vertical="top", wrap_text=True)
    for index, (_, title) in enumerate(REPORT_COLUMNS, start=1):
        values = [len(title)]
        values.extend(
            len(str(sheet.cell(row=row, column=index).value or ""))
            for row in range(2, sheet.max_row + 1)
        )
        sheet.column_dimensions[get_column_letter(index)].width = min(max(values) + 2, 42)
    sheet.auto_filter.ref = f"A1:{get_column_letter(len(REPORT_COLUMNS))}{sheet.max_row}"
    sheet.row_dimensions[1].height = 28
    output.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output)
    return output


class ReportDialog(QDialog):
    """Combined filters and export for locally stored program records."""

    def __init__(self, store, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.rows = []
        self.setWindowTitle("گزارش‌گیری پیشرفته")
        self.resize(1120, 700)
        self.fields: dict[str, QLineEdit] = {}
        form = QFormLayout()
        definitions = [
            ("program_code", "کد برنامه"),
            ("visitor_unit", "یگان بازدیدکننده"),
            ("visited_unit", "یگان بازدیدشونده"),
            ("date_from", "از تاریخ (شمسی)"),
            ("date_to", "تا تاریخ (شمسی)"),
            ("inspection_type", "نوع بازدید / بازرسی"),
            ("group_personnel", "شماره پرسنلی عضو گروه"),
            ("commendation_personnel", "شماره پرسنلی تشویق‌شده"),
            ("discipline_personnel", "شماره پرسنلی تنبیه‌شده"),
        ]
        for key, label in definitions:
            field = QLineEdit()
            field.setPlaceholderText("بدون محدودیت" if key not in {"date_from", "date_to"} else "مثال: 1405/09/01")
            self.fields[key] = field
            form.addRow(label + ":", field)
        self.program_type = QComboBox()
        self.program_type.addItem("همه", "")
        self.program_type.addItem("بازدید", "بازدید")
        self.program_type.addItem("بازرسی", "بازرسی")
        form.addRow("نوع برنامه:", self.program_type)
        self.status_filter = QComboBox()
        self.status_filter.addItem("همه وضعیت‌ها", "")
        self.status_filter.addItems(["تکمیل‌شده", "ناقص", "خطادار"])
        form.addRow("وضعیت پرونده:", self.status_filter)
        self.table = QTableWidget(0, len(REPORT_COLUMNS))
        self.table.setHorizontalHeaderLabels([title for _, title in REPORT_COLUMNS])
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setStretchLastSection(True)
        search = QPushButton("اعمال فیلترها")
        search.clicked.connect(self.search)
        clear = QPushButton("پاک‌کردن فیلترها")
        clear.clicked.connect(self.clear_filters)
        export = QPushButton("خروجی Excel")
        export.clicked.connect(self.export_excel)
        actions = QHBoxLayout()
        actions.addWidget(search)
        actions.addWidget(clear)
        actions.addWidget(export)
        actions.addStretch(1)
        self.count_label = QLabel("برای نمایش گزارش، فیلترها را اعمال کنید.")
        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addLayout(actions)
        layout.addWidget(self.count_label)
        layout.addWidget(self.table)
        self.setLayout(layout)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.search()

    def current_filters(self) -> dict[str, str]:
        result = {key: field.text().strip() for key, field in self.fields.items()}
        result["program_type"] = self.program_type.currentData()
        result["completion_status"] = self.status_filter.currentText()
        if result["completion_status"] == "همه وضعیت‌ها":
            result["completion_status"] = ""
        return result

    def search(self) -> None:
        try:
            self.rows = self.store.search_program_reports(self.current_filters())
        except ValueError as exc:
            QMessageBox.warning(self, "فیلتر نامعتبر", str(exc))
            return
        self.table.setRowCount(len(self.rows))
        for row_index, record in enumerate(self.rows):
            for column, (key, _) in enumerate(REPORT_COLUMNS):
                item = QTableWidgetItem(str(record[key] or ""))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row_index, column, item)
        self.count_label.setText(f"تعداد پرونده‌های منطبق: {len(self.rows)}")

    def clear_filters(self) -> None:
        for field in self.fields.values():
            field.clear()
        self.program_type.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)
        self.search()

    def export_excel(self) -> None:
        if not self.rows:
            QMessageBox.information(self, "گزارش خالی", "برای خروجی گرفتن، ابتدا باید نتیجه‌ای وجود داشته باشد.")
            return
        destination, _ = QFileDialog.getSaveFileName(
            self, "ذخیره گزارش Excel", "گزارش برنامه‌ها.xlsx", "Excel (*.xlsx)"
        )
        if not destination:
            return
        if not destination.lower().endswith(".xlsx"):
            destination += ".xlsx"
        try:
            export_reports_to_excel(self.rows, destination)
        except OSError as exc:
            QMessageBox.critical(self, "ذخیره ناموفق", str(exc))
            return
        QMessageBox.information(self, "گزارش آماده شد", f"گزارش Excel ذخیره شد:\n{destination}")
