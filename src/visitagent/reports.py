"""Searchable program reports and Excel export."""

from __future__ import annotations

from html import escape
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
import re

from PySide6.QtCore import QCalendar, QDate, QLocale, QRectF, Qt
from PySide6.QtGui import QAction, QColor, QFont, QPageLayout, QPainter, QTextCharFormat, QTextDocument
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from visitagent.theme import decorate_window

from PySide6.QtWidgets import (
    QCalendarWidget, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QMessageBox, QPushButton, QStyle, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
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


def build_report_html(rows: Iterable[object]) -> str:
    """Create an RTL HTML table for PDF export and printing."""
    headers = "".join(f"<th>{escape(title)}</th>" for _, title in REPORT_COLUMNS)
    body_rows = []
    for record in rows:
        cells = "".join(
            f"<td>{escape(str(record[key] or ''))}</td>"
            for key, _ in REPORT_COLUMNS
        )
        body_rows.append(f"<tr>{cells}</tr>")
    body = "".join(body_rows) or (
        f'<tr><td colspan="{len(REPORT_COLUMNS)}">موردی برای نمایش وجود ندارد</td></tr>'
    )
    return (
        "<html><head><meta charset='utf-8'><style>"
        "body{direction:rtl;font-family:Tahoma,sans-serif;font-size:9pt;}"
        "h2{text-align:center;}table{width:100%;border-collapse:collapse;}"
        "th,td{border:1px solid #777;padding:5px;text-align:right;vertical-align:top;}"
        "th{background:#dce6f1;font-weight:bold;}tr{page-break-inside:avoid;}"
        "</style></head><body><h2>گزارش برنامه‌های بازدید و بازرسی</h2>"
        f"<table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table>"
        "</body></html>"
    )


def create_report_document(rows: Iterable[object]) -> QTextDocument:
    document = QTextDocument()
    document.setDefaultFont(QFont("Tahoma", 8))
    document.setHtml(build_report_html(rows))
    return document


def render_report_to_printer(document: QTextDocument, printer: QPrinter) -> None:
    """Render a paginated QTextDocument without the removed QTextDocument.print API."""
    page_rect = printer.pageRect(QPrinter.Unit.Point)
    document.setPageSize(page_rect.size())
    painter = QPainter()
    if not painter.begin(printer):
        raise RuntimeError("امکان شروع فرایند چاپ یا ساخت PDF وجود ندارد.")
    try:
        page_count = max(1, document.pageCount())
        for page_index in range(page_count):
            painter.save()
            painter.translate(page_rect.left(), page_rect.top() - page_index * page_rect.height())
            document.drawContents(
                painter,
                QRectF(0, page_index * page_rect.height(), page_rect.width(), page_rect.height()),
            )
            painter.restore()
            if page_index + 1 < page_count and not printer.newPage():
                raise RuntimeError("ایجاد صفحه بعدی در فایل خروجی ناموفق بود.")
    finally:
        painter.end()


class JalaliReportDateEdit(QLineEdit):
    """Read-only Jalali date field with the same calendar popup as program registration."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("برای انتخاب تاریخ کلیک کنید")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        action = QAction(
            self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView),
            "بازکردن تقویم شمسی",
            self,
        )
        action.triggered.connect(self.open_calendar)
        self.addAction(action, QLineEdit.ActionPosition.TrailingPosition)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_calendar()
        super().mousePressEvent(event)

    def text(self) -> str:
        return super().text().translate(
            str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        )

    def open_calendar(self) -> None:
        dialog = QDialog(self)
        dialog.setObjectName("jalaliCalendarDialog")
        dialog.setWindowTitle("انتخاب تاریخ شمسی")
        dialog.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        dialog.setFixedSize(340, 365)
        layout = QVBoxLayout(dialog)
        title = QLabel("تاریخ موردنظر را انتخاب کنید")
        title.setObjectName("calendarTitle")
        calendar = QCalendarWidget()
        jalali = QCalendar(QCalendar.System.Jalali)
        calendar.setCalendar(jalali)
        calendar.setLocale(QLocale(QLocale.Language.Persian, QLocale.Country.Iran))
        calendar.setFirstDayOfWeek(Qt.DayOfWeek.Saturday)
        calendar.setGridVisible(True)
        calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        calendar.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        calendar.setDateEditEnabled(False)
        current = QDate.currentDate()
        match = re.fullmatch(r"(\d{4})/(\d{1,2})/(\d{1,2})", self.text())
        if match:
            parsed = jalali.dateFromParts(
                int(match.group(1)), int(match.group(2)), int(match.group(3))
            )
            if parsed.isValid():
                current = parsed
        calendar.setSelectedDate(current)
        parts = jalali.partsFromDate(current)
        calendar.setCurrentPage(parts.year, parts.month)
        friday_format = QTextCharFormat()
        friday_format.setForeground(QColor("#DC3545"))
        calendar.setWeekdayTextFormat(Qt.DayOfWeek.Friday, friday_format)
        buttons = QHBoxLayout()
        today_button = QPushButton("امروز")
        today_button.setObjectName("calendarTodayButton")
        confirm_button = QPushButton("تأیید تاریخ")
        confirm_button.setObjectName("calendarConfirmButton")
        cancel_button = QPushButton("انصراف")
        cancel_button.setObjectName("calendarCancelButton")
        today_button.clicked.connect(lambda: calendar.setSelectedDate(QDate.currentDate()))

        def accept_selected_date(selected_date: QDate | None = None) -> None:
            chosen = selected_date or calendar.selectedDate()
            date_parts = jalali.partsFromDate(chosen)
            if date_parts.isValid():
                value = f"{date_parts.year:04d}/{date_parts.month:02d}/{date_parts.day:02d}"
                self.setText(value.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")))
                dialog.accept()

        calendar.activated.connect(accept_selected_date)
        confirm_button.clicked.connect(lambda: accept_selected_date())
        cancel_button.clicked.connect(dialog.reject)
        buttons.addWidget(today_button)
        buttons.addStretch(1)
        buttons.addWidget(cancel_button)
        buttons.addWidget(confirm_button)
        layout.addWidget(title)
        layout.addWidget(calendar)
        layout.addLayout(buttons)
        dialog.exec()


class ReportDialog(QWidget):
    """Combined filters and export for locally stored program records."""

    def __init__(self, store, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.rows = []
        self.fields: dict[str, QLineEdit] = {}
        filter_grid = QGridLayout()
        filter_grid.setContentsMargins(0, 0, 0, 0)
        filter_grid.setHorizontalSpacing(14)
        filter_grid.setVerticalSpacing(12)

        filter_items: list[tuple[str, str, QWidget]] = []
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
            field = (
                JalaliReportDateEdit()
                if key in {"date_from", "date_to"}
                else QLineEdit()
            )
            if key not in {"date_from", "date_to"}:
                field.setPlaceholderText("بدون محدودیت")
            field.setMinimumWidth(90)
            self.fields[key] = field
            filter_items.append((label, key, field))

        self.program_type = QComboBox()
        self.program_type.addItem("همه", "")
        self.program_type.addItem("بازدید", "بازدید")
        self.program_type.addItem("بازرسی", "بازرسی")
        filter_items.append(("نوع برنامه", "program_type", self.program_type))

        self.status_filter = QComboBox()
        self.status_filter.addItem("همه وضعیت‌ها", "")
        self.status_filter.addItems(["تکمیل‌شده", "ناقص", "خطادار"])
        filter_items.append(("وضعیت پرونده", "completion_status", self.status_filter))

        # Each row contains three compact label+input pairs, in the original
        # filter order. This keeps the form readable without a long vertical list.
        for item_index, (label_text, _key, field_widget) in enumerate(filter_items):
            row_index, column_index = divmod(item_index, 3)
            cell = QWidget()
            cell.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
            cell_layout = QHBoxLayout(cell)
            cell_layout.setContentsMargins(0, 0, 0, 0)
            cell_layout.setSpacing(6)
            label = QLabel(label_text + ":")
            label.setMinimumWidth(92)
            label.setAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            cell_layout.addWidget(label)
            cell_layout.addWidget(field_widget, 1)
            filter_grid.addWidget(cell, row_index, column_index)

        for column_index in range(3):
            filter_grid.setColumnStretch(column_index, 1)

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
        export_pdf = QPushButton("خروجی PDF")
        export_pdf.clicked.connect(self.export_pdf)
        print_button = QPushButton("چاپ گزارش")
        print_button.clicked.connect(self.print_report)
        actions = QHBoxLayout()
        actions.addWidget(search)
        actions.addWidget(clear)
        actions.addWidget(export)
        actions.addWidget(export_pdf)
        actions.addWidget(print_button)
        actions.addStretch(1)
        self.count_label = QLabel("برای نمایش گزارش، فیلترها را اعمال کنید.")
        layout = QVBoxLayout()
        layout.addLayout(filter_grid)
        layout.addLayout(actions)
        layout.addWidget(self.count_label)
        layout.addWidget(self.table)
        self.setLayout(layout)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.search()
        decorate_window(self)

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


    def export_pdf(self) -> None:
        if not self.rows:
            QMessageBox.information(self, "گزارش خالی", "برای خروجی گرفتن، ابتدا باید نتیجه‌ای وجود داشته باشد.")
            return
        destination, _ = QFileDialog.getSaveFileName(
            self, "ذخیره گزارش PDF", "گزارش برنامه‌ها.pdf", "PDF (*.pdf)"
        )
        if not destination:
            return
        if not destination.lower().endswith(".pdf"):
            destination += ".pdf"
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        printer.setOutputFileName(destination)
        document = create_report_document(self.rows)
        try:
            render_report_to_printer(document, printer)
        except Exception as exc:
            QMessageBox.critical(self, "ساخت PDF ناموفق", str(exc))
            return
        QMessageBox.information(self, "گزارش آماده شد", f"گزارش PDF ذخیره شد:\\n{destination}")

    def print_report(self) -> None:
        if not self.rows:
            QMessageBox.information(self, "گزارش خالی", "گزارشی برای چاپ وجود ندارد.")
            return
        printer = QPrinter(QPrinter.PrinterMode.HighResolution)
        printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        dialog = QPrintDialog(printer, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            render_report_to_printer(create_report_document(self.rows), printer)
        except Exception as exc:
            QMessageBox.critical(self, "چاپ ناموفق", str(exc))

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
