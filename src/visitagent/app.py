"""VisitAgent desktop entry point."""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QDialog,
    QDoubleSpinBox,
    QGroupBox,
    QInputDialog,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from visitagent.storage import LocalStore, WORKFLOW_STEPS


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
    """First usable local version: create and review program records."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("VisitAgent | عامل ثبت بازدید و بازرسی")
        self.resize(1120, 760)
        self.store = LocalStore(data_directory() / "visitagent.sqlite3")

        heading = QLabel("عامل ثبت برنامه‌های بازدید و بازرسی")
        heading.setObjectName("appTitle")
        self.connection_note = QLabel(
            "حالت محلی — هنوز به سامانه اداره متصل نشده است. اطلاعات فعلاً فقط روی همین رایانه ذخیره می‌شود."
        )
        self.connection_note.setWordWrap(True)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_entry_tab(), "ثبت برنامه")
        self.tabs.addTab(self._build_list_tab(), "برنامه‌های ذخیره‌شده")

        root = QVBoxLayout()
        root.addWidget(heading)
        root.addWidget(self.connection_note)
        root.addWidget(self.tabs)
        central = QWidget()
        central.setLayout(root)
        self.setCentralWidget(central)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.setStyleSheet(
            "QMainWindow, QWidget { background: #f5f7fb; color: #172033; }"
            "QLabel { font-size: 14px; padding: 5px; }"
            "QLabel#appTitle { font-size: 24px; font-weight: 700; padding: 10px 5px; }"
            "QLineEdit, QComboBox, QTableWidget { background: white; border: 1px solid #cbd5e1;"
            " border-radius: 6px; padding: 7px; font-size: 14px; }"
            "QPushButton { background: #1769aa; color: white; border: 0; border-radius: 6px;"
            " padding: 9px 18px; font-weight: 600; }"
            "QPushButton:hover { background: #12558b; }"
            "QTabBar::tab { padding: 10px 22px; }"
        )
        self.refresh_programs()

    def _build_entry_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)

        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("کد برنامه را وارد کنید")
        self.visitor_input = QLineEdit()
        self.visitor_input.setPlaceholderText("نام یگان بازدیدکننده")
        self.visited_input = QLineEdit()
        self.visited_input.setPlaceholderText("نام یگان بازدیدشونده")
        self.start_date_input = QLineEdit()
        self.start_date_input.setPlaceholderText("مثال: 1405/09/12")
        self.end_date_input = QLineEdit()
        self.end_date_input.setPlaceholderText("مثال: 1405/09/13")

        self.program_type_input = QComboBox()
        self.program_type_input.addItems(["بازدید", "بازرسی"])
        self.inspection_type_input = QComboBox()
        self.inspection_type_input.setEditable(True)
        self.inspection_type_input.addItem("")
        self.inspection_type_input.setCurrentText("")
        self.inspection_type_input.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)

        form.addRow("کد برنامه:", self.code_input)
        form.addRow("یگان بازدیدکننده:", self.visitor_input)
        form.addRow("یگان بازدیدشونده:", self.visited_input)
        form.addRow("تاریخ شروع شمسی:", self.start_date_input)
        form.addRow("تاریخ پایان شمسی:", self.end_date_input)
        form.addRow("نوع برنامه:", self.program_type_input)
        form.addRow("نوع بازدید / بازرسی:", self.inspection_type_input)

        hint = QLabel(
            "تاریخ‌ها را به شکل سال/ماه/روز وارد کنید. فهرست گزینه‌های رسمی سامانه در مرحله اتصال "
            "به سامانه تکمیل می‌شود؛ فعلاً نوع بازدید/بازرسی را می‌توانید دستی بنویسید."
        )
        hint.setWordWrap(True)
        save_button = QPushButton("ذخیره برنامه")
        save_button.clicked.connect(self.save_program)

        layout = QVBoxLayout()
        layout.addLayout(form)
        layout.addWidget(hint)
        layout.addWidget(save_button, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        page.setLayout(layout)
        return page

    def _build_list_tab(self) -> QWidget:
        page = QWidget()
        self.program_table = QTableWidget(0, 7)
        self.program_table.setHorizontalHeaderLabels(
            ["کد برنامه", "یگان بازدیدکننده", "یگان بازدیدشونده", "تاریخ شروع",
             "تاریخ پایان", "نوع برنامه", "وضعیت"]
        )
        self.program_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.program_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.program_table.setAlternatingRowColors(True)
        self.program_table.horizontalHeader().setStretchLastSection(True)
        refresh_button = QPushButton("بروزرسانی فهرست")
        refresh_button.clicked.connect(self.refresh_programs)
        open_button = QPushButton("بازکردن پرونده و ادامه مراحل")
        open_button.clicked.connect(self.open_selected_program)
        self.program_table.cellDoubleClicked.connect(lambda _row, _column: self.open_selected_program())
        actions = QHBoxLayout()
        actions.addWidget(open_button)
        actions.addWidget(refresh_button)
        actions.addStretch(1)
        layout = QVBoxLayout()
        layout.addWidget(self.program_table)
        layout.addLayout(actions)
        page.setLayout(layout)
        return page

    def save_program(self) -> None:
        code = self.code_input.text().strip()
        visitor = self.visitor_input.text().strip()
        visited = self.visited_input.text().strip()
        start_date = self.start_date_input.text().strip()
        end_date = self.end_date_input.text().strip()
        program_type = self.program_type_input.currentText().strip()
        inspection_type = self.inspection_type_input.currentText().strip()

        required = {
            "کد برنامه": code,
            "یگان بازدیدکننده": visitor,
            "یگان بازدیدشونده": visited,
            "تاریخ شروع": start_date,
            "تاریخ پایان": end_date,
            "نوع بازدید / بازرسی": inspection_type,
        }
        missing = [label for label, value in required.items() if not value]
        if missing:
            QMessageBox.warning(self, "اطلاعات ناقص", "این موارد را تکمیل کنید:\n" + "\n".join(missing))
            return

        date_pattern = re.compile(r"^\d{4}/\d{2}/\d{2}$")
        if not date_pattern.fullmatch(start_date) or not date_pattern.fullmatch(end_date):
            QMessageBox.warning(
                self, "قالب تاریخ نامعتبر",
                "تاریخ‌ها باید به شکل سال/ماه/روز باشند؛ مانند 1405/09/12."
            )
            return
        if end_date < start_date:
            QMessageBox.warning(self, "بازه تاریخ نامعتبر", "تاریخ پایان نمی‌تواند قبل از تاریخ شروع باشد.")
            return

        try:
            self.store.create_program(
                code,
                visitor_unit=visitor,
                visited_unit=visited,
                start_date=start_date,
                end_date=end_date,
                program_type=program_type,
                inspection_type=inspection_type,
            )
        except Exception as exc:
            QMessageBox.critical(self, "خطا در ذخیره", f"ذخیره برنامه انجام نشد.\n{exc}")
            return

        self.refresh_programs()
        self.tabs.setCurrentIndex(1)
        QMessageBox.information(self, "ذخیره شد", "برنامه در پایگاه داده محلی ذخیره شد.")
        for field in (
            self.code_input, self.visitor_input, self.visited_input,
            self.start_date_input, self.end_date_input,
        ):
            field.clear()
        self.inspection_type_input.setCurrentText("")

    def open_selected_program(self) -> None:
        row = self.program_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب برنامه", "ابتدا یک برنامه را از فهرست انتخاب کنید.")
            return
        code_item = self.program_table.item(row, 0)
        if code_item is None:
            return
        code = code_item.text()
        program = next((p for p in self.store.list_programs() if p["program_code"] == code), None)
        if program is None:
            QMessageBox.warning(self, "پرونده پیدا نشد", "اطلاعات برنامه در پایگاه داده موجود نیست.")
            return
        ProgramWorkflowDialog(self.store, program["id"], self).exec()
        self.refresh_programs()

    def refresh_programs(self) -> None:
        rows = self.store.list_programs()
        self.program_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            values = (
                row["program_code"], row["visitor_unit"], row["visited_unit"],
                row["start_date"], row["end_date"], row["program_type"], row["status"],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value or ""))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.program_table.setItem(row_index, column, item)



class ProgramWorkflowDialog(QDialog):
    """Local program file with resumable step status and group personnel."""

    STATUS_LABELS = {
        "pending": "در انتظار", "in_progress": "در حال انجام",
        "completed": "تکمیل‌شده", "failed": "خطادار", "skipped": "نیاز نیست",
    }

    def __init__(self, store: LocalStore, program_id: int, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.program_id = program_id
        self.setWindowTitle("پرونده برنامه و مراحل اجرا")
        self.resize(820, 620)
        self.step_table = QTableWidget(0, 3)
        self.step_table.setHorizontalHeaderLabels(["مرحله", "وضعیت", "شرح / نتیجه"])
        self.step_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.step_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.step_table.horizontalHeader().setStretchLastSection(True)
        self.status_input = QComboBox()
        for label, value in [
            ("در انتظار", "pending"), ("در حال انجام", "in_progress"),
            ("تکمیل‌شده", "completed"), ("خطادار", "failed"), ("نیاز نیست", "skipped"),
        ]:
            self.status_input.addItem(label, value)
        self.detail_input = QLineEdit()
        self.detail_input.setPlaceholderText("یادداشت یا نتیجه این مرحله")
        save_step = QPushButton("ذخیره وضعیت مرحله انتخاب‌شده")
        save_step.clicked.connect(self.save_step)
        organization_box = QGroupBox("۱. سازماندهی")
        organization_form = QFormLayout()
        self.travel_mode_input = QComboBox()
        self.travel_mode_input.addItems(["زمینی", "هوایی"])
        self.supervision_days_input = QDoubleSpinBox()
        self.supervision_days_input.setRange(0.5, 365)
        self.supervision_days_input.setDecimals(1)
        self.supervision_days_input.setSingleStep(0.5)
        self.supervision_days_input.setValue(1)
        self.distance_input = QDoubleSpinBox()
        self.distance_input.setRange(0, 1000000)
        self.distance_input.setDecimals(1)
        self.distance_input.setSpecialValueText("ثبت نشده")
        self.distance_input.setValue(0)
        organization_form.addRow("نحوه سفر:", self.travel_mode_input)
        organization_form.addRow("مدت نظارت (روز):", self.supervision_days_input)
        organization_form.addRow("مسافت (کیلومتر، اختیاری):", self.distance_input)
        organization_box.setLayout(organization_form)
        save_organization = QPushButton("ذخیره اطلاعات سازماندهی")
        save_organization.clicked.connect(self.save_organization)

        self.personnel_table = QTableWidget(0, 1)
        self.personnel_table.setHorizontalHeaderLabels(["شماره پرسنلی اعضای گروه"])
        self.personnel_table.horizontalHeader().setStretchLastSection(True)
        add_person = QPushButton("افزودن عضو گروه")
        add_person.clicked.connect(self.add_group_member)
        edit_person = QPushButton("ویرایش شماره انتخاب‌شده")
        edit_person.clicked.connect(self.edit_group_member)
        delete_person = QPushButton("حذف عضو انتخاب‌شده")
        delete_person.clicked.connect(self.delete_group_member)
        personnel_actions = QHBoxLayout()
        personnel_actions.addWidget(add_person)
        personnel_actions.addWidget(edit_person)
        personnel_actions.addWidget(delete_person)
        personnel_actions.addStretch(1)
        layout = QVBoxLayout()
        layout.addWidget(QLabel("هفت مرحله پرونده — وضعیت‌ها به‌صورت محلی ذخیره می‌شوند."))
        layout.addWidget(self.step_table)
        layout.addWidget(organization_box)
        layout.addWidget(save_organization, alignment=Qt.AlignmentFlag.AlignLeft)
        form = QFormLayout()
        form.addRow("وضعیت جدید:", self.status_input)
        form.addRow("شرح / نتیجه:", self.detail_input)
        layout.addLayout(form)
        layout.addWidget(save_step, alignment=Qt.AlignmentFlag.AlignLeft)
        layout.addWidget(QLabel("اعضای گروه"))
        layout.addWidget(self.personnel_table)
        layout.addLayout(personnel_actions)
        self.setLayout(layout)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        saved_organization = self.store.get_organization(self.program_id)
        if saved_organization is not None:
            self.travel_mode_input.setCurrentText(saved_organization["travel_mode"])
            self.supervision_days_input.setValue(saved_organization["supervision_days"])
            self.distance_input.setValue(saved_organization["distance_km"] or 0)
        self.refresh()

    def save_organization(self) -> None:
        distance = self.distance_input.value()
        try:
            self.store.save_organization(
                self.program_id,
                self.travel_mode_input.currentText(),
                self.supervision_days_input.value(),
                distance if distance > 0 else None,
            )
            self.store.update_step(
                self.program_id, "organization", "completed",
                "سازماندهی ذخیره شد؛ سفر: "
                + self.travel_mode_input.currentText()
                + "؛ مدت نظارت: "
                + str(self.supervision_days_input.value())
                + " روز",
            )
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "ذخیره ناموفق", str(exc))
            return
        QMessageBox.information(self, "ذخیره شد", "اطلاعات سازماندهی در پرونده محلی ذخیره شد.")
        self.refresh()

    def refresh(self) -> None:
        names = dict(WORKFLOW_STEPS)
        steps = self.store.list_steps(self.program_id)
        self.step_table.setRowCount(len(steps))
        for index, step in enumerate(steps):
            values = (
                names.get(step["step_key"], step["step_key"]),
                self.STATUS_LABELS.get(step["status"], step["status"]),
                step["details"],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value or ""))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, step["step_key"])
                self.step_table.setItem(index, column, item)
        people = self.store.list_personnel(self.program_id, "group")
        self.personnel_table.setRowCount(len(people))
        for index, code in enumerate(people):
            self.personnel_table.setItem(index, 0, QTableWidgetItem(code))

    def save_step(self) -> None:
        row = self.step_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب مرحله", "ابتدا یک مرحله را انتخاب کنید.")
            return
        key_item = self.step_table.item(row, 0)
        if key_item is None:
            return
        try:
            self.store.update_step(
                self.program_id, key_item.data(Qt.ItemDataRole.UserRole),
                self.status_input.currentData(), self.detail_input.text().strip(),
            )
        except (ValueError, OSError) as exc:
            QMessageBox.critical(self, "ذخیره ناموفق", str(exc))
            return
        self.detail_input.clear()
        self.refresh()

    def selected_group_code(self) -> str | None:
        row = self.personnel_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب عضو", "ابتدا یک عضو گروه را انتخاب کنید.")
            return None
        item = self.personnel_table.item(row, 0)
        return item.text() if item is not None else None

    def edit_group_member(self) -> None:
        old_code = self.selected_group_code()
        if old_code is None:
            return
        new_code, accepted = QInputDialog.getText(
            self, "ویرایش عضو گروه", "شماره پرسنلی جدید:", text=old_code
        )
        if not accepted:
            return
        try:
            self.store.update_personnel(self.program_id, old_code, new_code, "group")
        except ValueError as exc:
            QMessageBox.warning(self, "ویرایش ناموفق", str(exc))
            return
        self.refresh()

    def delete_group_member(self) -> None:
        code = self.selected_group_code()
        if code is None:
            return
        answer = QMessageBox.question(
            self, "تأیید حذف",
            f"عضو با شماره پرسنلی {code} از این پرونده حذف شود؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self.store.delete_personnel(self.program_id, code, "group")
        self.refresh()

    def add_group_member(self) -> None:
        code, accepted = QInputDialog.getText(self, "عضو گروه", "شماره پرسنلی:")
        if not accepted:
            return
        try:
            added = self.store.add_personnel(self.program_id, code, "group")
        except ValueError as exc:
            QMessageBox.warning(self, "شماره نامعتبر", str(exc))
            return
        if not added:
            QMessageBox.information(self, "عضو تکراری", "این شماره قبلاً در اعضای گروه ثبت شده است.")
        self.refresh()


def main() -> int:
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
