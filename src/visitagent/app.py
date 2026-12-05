"""VisitAgent desktop entry point."""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path
from datetime import datetime

from PySide6.QtCore import QCalendar, QDate, QLocale, QRegularExpression, QTimer, Qt
from PySide6.QtGui import QAction, QTextCharFormat, QColor, QBrush, QPalette, QPainter, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QCheckBox,
    QCalendarWidget,
    QBoxLayout,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMenu,
    QScrollArea,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QGroupBox,
    QInputDialog,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSpinBox,
    QSizePolicy,
    QTabWidget,
    QTabBar,
    QStylePainter,
    QStyleOptionTab,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from visitagent.file_types import REPORT_FILE_EXTENSIONS
from visitagent.report_files import copy_report_file, sha256_file
from visitagent.storage import LocalStore, WORKFLOW_STEPS
from visitagent.document_reader import extract_agreement_descriptions, extract_review_items
from visitagent.reports import ReportDialog
from visitagent.theme import apply_application_theme, decorate_window
from visitagent.submission import run_submission


class RightAlignedGroupBox(QGroupBox):
    """Group box with a separately positioned, reliably right-aligned title label."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__("", parent)
        self.title_label = QLabel(title, self)
        self.title_label.setObjectName("rightAlignedGroupTitle")
        self.title_label.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.title_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.title_label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.title_label.setStyleSheet(
            "QLabel#rightAlignedGroupTitle {"
            "background:#FACC15; color:#713F12; border:0; border-radius:7px;"
            "padding:3px 11px; font-size:10.5pt; font-weight:750;"
            "}"
        )
        self.title_label.adjustSize()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.title_label.adjustSize()
        title_size = self.title_label.sizeHint()
        title_width = min(title_size.width(), max(80, self.width() - 30))
        title_height = title_size.height()
        self.title_label.setGeometry(
            max(15, self.width() - title_width - 15),
            0,
            title_width,
            title_height,
        )
        self.title_label.raise_()


class ReviewRowDelegate(QStyledItemDelegate):
    """Render disabled review rows with a guaranteed deep-red/white palette."""

    DISABLED_ROW_ROLE = int(Qt.ItemDataRole.UserRole) + 1
    DISABLED_BACKGROUND = QColor("#C00000")
    DISABLED_FOREGROUND = QColor("#FFFFFF")
    NORMAL_BACKGROUND = QColor("#FFFFFF")
    NORMAL_FOREGROUND = QColor("#26364F")

    def paint(self, painter, option, index) -> None:
        disabled = bool(index.data(self.DISABLED_ROW_ROLE))
        background = self.DISABLED_BACKGROUND if disabled else self.NORMAL_BACKGROUND
        foreground = self.DISABLED_FOREGROUND if disabled else self.NORMAL_FOREGROUND

        painter.save()
        painter.fillRect(option.rect, background)

        if index.column() == 0:
            # Keep Qt's native checkbox drawing, but give it the same explicit
            # row palette and remove selection/hover states that can hide it.
            checkbox_option = QStyleOptionViewItem(option)
            checkbox_option.backgroundBrush = QBrush(background)
            palette = checkbox_option.palette
            for role in (
                QPalette.ColorRole.Text,
                QPalette.ColorRole.WindowText,
                QPalette.ColorRole.ButtonText,
                QPalette.ColorRole.HighlightedText,
            ):
                palette.setColor(role, foreground)
            palette.setColor(QPalette.ColorRole.Base, background)
            palette.setColor(QPalette.ColorRole.Window, background)
            palette.setColor(QPalette.ColorRole.AlternateBase, background)
            palette.setColor(QPalette.ColorRole.Highlight, background)
            checkbox_option.palette = palette
            checkbox_option.state &= ~QStyle.StateFlag.State_Selected
            checkbox_option.state &= ~QStyle.StateFlag.State_MouseOver
            super().paint(painter, checkbox_option, index)
        else:
            # Draw text ourselves so the application-wide QSS cannot replace
            # the white foreground on a disabled row.
            painter.setFont(option.font)
            painter.setPen(foreground)
            alignment = index.data(Qt.ItemDataRole.TextAlignmentRole)
            if alignment is None:
                alignment = int(
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
                )
            text_rect = option.rect.adjusted(8, 2, -8, -2)
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag(alignment),
                str(index.data(Qt.ItemDataRole.DisplayRole) or ""),
            )

        painter.restore()


class RightAlignedItemDelegate(QStyledItemDelegate):
    """Enforce right alignment for summary-table detail cells during painting."""

    def initStyleOption(self, option: QStyleOptionViewItem, index) -> None:
        super().initStyleOption(option, index)
        option.displayAlignment = (
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignAbsolute
            | Qt.AlignmentFlag.AlignVCenter
        )
        option.direction = Qt.LayoutDirection.RightToLeft


class WorkflowTabBar(QTabBar):
    """Paint workflow-stage tabs in yellow without changing native tab geometry."""

    def paintEvent(self, event) -> None:
        # Let Qt lay out and paint every tab first. We then overlay only the
        # workflow tabs, so the built-in tab sizing and close-button widgets
        # remain intact.
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setFont(self.font())

        for index in range(self.count()):
            title = self.tabText(index).strip()
            if not title.startswith("مرحله"):
                continue

            rect = self.tabRect(index).adjusted(1, 1, -1, -1)
            if not rect.isValid():
                continue

            selected = index == self.currentIndex()
            background = QColor("#FACC15" if selected else "#FDE68A")
            border = QColor("#D97706" if selected else "#EAB308")

            painter.save()
            painter.setPen(border)
            painter.setBrush(background)
            painter.drawRoundedRect(rect, 9, 9)

            # Keep the text clear of the separate × button on workflow tabs.
            text_rect = rect.adjusted(9, 0, -9, 0)
            close_button = self.tabButton(index, QTabBar.ButtonPosition.RightSide)
            if close_button is not None and close_button.isVisible():
                close_rect = close_button.geometry()
                if close_rect.center().x() >= rect.center().x():
                    text_rect.setRight(min(text_rect.right(), close_rect.left() - 4))
                else:
                    text_rect.setLeft(max(text_rect.left(), close_rect.right() + 4))

            painter.setPen(QColor("#713F12"))
            painter.drawText(
                text_rect,
                Qt.AlignmentFlag.AlignCenter,
                title,
            )
            painter.restore()

        painter.end()


class JalaliDateEdit(QLineEdit):
    """Read-only date field with a compact native Jalali calendar popup."""

    def __init__(self, value: str = "", parent=None) -> None:
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText("برای انتخاب تاریخ کلیک کنید")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogContentsView)
        action = QAction(icon, "بازکردن تقویم شمسی", self)
        action.triggered.connect(self.open_calendar)
        self.addAction(action, QLineEdit.ActionPosition.TrailingPosition)
        if value:
            self.setText(value.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")))

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.open_calendar()
        super().mousePressEvent(event)

    def text(self) -> str:
        """Return ASCII digits for storage and validation, regardless of display language."""
        value = super().text().translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
        return value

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
        existing = self.text()
        match = re.fullmatch(r"(\d{4})/(\d{1,2})/(\d{1,2})", existing)
        if match:
            parsed = jalali.dateFromParts(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            if parsed.isValid():
                current = parsed
        calendar.setSelectedDate(current)
        page_parts = jalali.partsFromDate(current)
        calendar.setCurrentPage(page_parts.year, page_parts.month)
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
            chosen_date = selected_date or calendar.selectedDate()
            parts = jalali.partsFromDate(chosen_date)
            if parts.isValid():
                selected = f"{parts.year:04d}/{parts.month:02d}/{parts.day:02d}"
                persian_digits = selected.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
                self.setText(persian_digits)
                dialog.accept()

        # A double-click on any calendar day immediately writes the date and closes the popup.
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
        self.setWindowTitle("دستیار هوشمند بصیر")
        # Use one predictable application frame. The main window is fixed-size;
        # long pages scroll internally instead of stretching controls when resized.
        self.setWindowFlags(self.windowFlags() | Qt.WindowType.Window)
        self.store = LocalStore(data_directory() / "visitagent.sqlite3")

        heading = QLabel("دستیار هوشمند بصیر")
        heading.setObjectName("appTitle")
        # Preserve the title bar's original calculated height before adding metadata.
        heading_height = heading.sizeHint().height()
        heading.setText("")
        header_layout = QHBoxLayout(heading)
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(12)

        self.header_title_label = QLabel("دستیار هوشمند بصیر")
        self.header_time_label = QLabel()
        self.header_date_label = QLabel()
        self.header_weekday_label = QLabel()
        self.header_connection_dot = QLabel("●")
        self.header_connection_label = QLabel("اتصال سامانه: قطع")
        header_labels = (
            self.header_title_label,
            self.header_time_label,
            self.header_date_label,
            self.header_weekday_label,
            self.header_connection_label,
        )
        for label in header_labels:
            label.setStyleSheet(
                "color:#FFFFFF; background:transparent; padding:0px; font-weight:800;"
            )
            label.setAlignment(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignCenter)
        self.header_title_label.setStyleSheet(
            "color:#FFFFFF; background:transparent; padding:0px; font-size:15pt; font-weight:800;"
        )
        self.header_time_label.setStyleSheet(
            "color:#FFFFFF; background:transparent; padding:0px; font-size:10pt; font-weight:800;"
        )
        self.header_date_label.setStyleSheet(
            "color:#FFFFFF; background:transparent; padding:0px; font-size:10pt; font-weight:800;"
        )
        self.header_weekday_label.setStyleSheet(
            "color:#FFFFFF; background:transparent; padding:0px; font-size:10pt; font-weight:800;"
        )
        self.header_connection_label.setStyleSheet(
            "color:#FFFFFF; background:transparent; padding:0px; font-size:9pt; font-weight:800;"
        )
        self.header_connection_dot.setStyleSheet(
            "color:#DC2626; background:transparent; padding:0px; font-size:14pt; font-weight:900;"
        )
        self.header_connection_dot.setFixedWidth(18)

        header_layout.addWidget(self.header_title_label)
        header_layout.addStretch(1)
        header_layout.addWidget(self.header_time_label)
        header_layout.addWidget(self.header_date_label)
        header_layout.addWidget(self.header_weekday_label)
        header_layout.addWidget(self.header_connection_label)
        header_layout.addWidget(self.header_connection_dot)
        if heading_height > 0:
            heading.setFixedHeight(heading_height)

        self.intranet_connection_verified = False
        self._refresh_header_clock()
        self.clock_timer = QTimer(self)
        self.clock_timer.setInterval(1000)
        self.clock_timer.timeout.connect(self._refresh_header_clock)
        self.clock_timer.start()

        self.intranet_monitor_timer = QTimer(self)
        self.intranet_monitor_timer.setInterval(5000)
        self.intranet_monitor_timer.timeout.connect(self._check_intranet_connection)
        self.intranet_monitor_timer.start()

        self.tabs = QTabWidget()
        self.tabs.setTabBar(WorkflowTabBar())
        self.tabs.setTabsClosable(True)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        self.entry_page = self._build_entry_tab()
        self.tabs.addTab(self.entry_page, "ثبت برنامه")
        self.saved_programs_page = self._build_list_tab()
        self.reports_page = self._build_reports_tab()
        self.tabs.addTab(self.saved_programs_page, "برنامه‌های ذخیره‌شده")
        self.tabs.addTab(self.reports_page, "گزارش‌گیری")
        # These three navigation tabs are permanent and must not show a close control.
        for fixed_page in (self.entry_page, self.saved_programs_page, self.reports_page):
            fixed_index = self.tabs.indexOf(fixed_page)
            if fixed_index >= 0:
                self.tabs.tabBar().setTabButton(
                    fixed_index, self.tabs.tabBar().ButtonPosition.RightSide, None
                )

        root = QVBoxLayout()
        root.setContentsMargins(16, 14, 16, 16)
        root.setSpacing(10)
        root.addWidget(heading)
        root.addWidget(self.tabs)
        central = QWidget()
        central.setLayout(root)
        # The scroll area's LTR direction places its vertical scrollbar on the
        # right. Explicitly keep the actual application surface RTL so child
        # widgets inherit the original Persian layout direction.
        central.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        scroll_area = QScrollArea()
        self.main_scroll_area = scroll_area
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll_area.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        central.setMinimumSize(0, 0)
        scroll_area.setWidget(central)
        self.setCentralWidget(scroll_area)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        self.refresh_action = QAction("بروزرسانی صفحه", self)
        self.refresh_action.setShortcut(Qt.Key.Key_F5)
        self.refresh_action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
        self.refresh_action.triggered.connect(self.refresh_current_view)
        self.addAction(self.refresh_action)

        screen = self.screen()
        if screen is not None:
            available = screen.availableGeometry()
            # Keep the same visual proportions across displays while leaving
            # enough room for the Windows taskbar and window frame.
            target_width = min(1180, max(640, available.width() - 40))
            target_height = min(800, max(480, available.height() - 48))
            self.setFixedSize(target_width, target_height)
            self.move(available.center() - self.rect().center())
        else:
            self.setFixedSize(1120, 760)
        self.refresh_programs()


    def refresh_current_view(self) -> None:
        """Refresh the visible page when the user presses F5."""
        current = self.tabs.currentWidget()
        if current is getattr(self, "workflow_page", None):
            current.refresh()
            self.refresh_programs()
            return
        if current is getattr(self, "saved_programs_page", None):
            self.refresh_programs()
            return
        if current is getattr(self, "reports_page", None):
            self.report_panel.search()
            return
        self.refresh_programs()

    def _build_reports_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        description = QLabel(
            "فیلتر پرونده‌ها و مشاهده نتایج؛ امکان تهیه خروجی Excel، PDF و چاپ."
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        page.setLayout(layout)
        self.report_panel = ReportDialog(self.store)
        self.report_panel.setParent(page)
        self.report_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self.report_panel.setMinimumHeight(520)
        layout.addWidget(self.report_panel, 1)
        self.report_panel.show()
        return page

    def _build_entry_tab(self) -> QWidget:
        page = QWidget()
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)

        self.code_input = QLineEdit()
        self.code_input.setPlaceholderText("کد برنامه را وارد کنید")
        self.code_input.setValidator(
            QRegularExpressionValidator(QRegularExpression(r"[0-9۰-۹٠-٩]*"), self.code_input)
        )
        self.code_input.setText("000")
        self.visitor_input = QLineEdit()
        self.visitor_input.setPlaceholderText("نام یگان بازدیدکننده")
        self.visited_input = QLineEdit()
        self.visited_input.setPlaceholderText("نام یگان بازدیدشونده")
        self.start_date_input = JalaliDateEdit()
        
        self.end_date_input = JalaliDateEdit()
        

        self.program_type_input = QComboBox()
        self.program_type_input.addItems([
            "استانی", "بازرسی ستاد", "تعالی معنوی و بصیرتی", "شهرستانی",
            "مرکز آموزش", "مرزبانی", "مرکز عملیات", "هنگ", "یگان ویژه",
            "پایگاه", "پلیس تخصصی",
        ])
        self.inspection_type_input = QComboBox()
        self.inspection_type_input.addItems([
            "بازدید", "بازرسی (بدون بازبینه)", "بازرسی (دارای بازبینه)",
            "بازرسی ستاد", "بازرسی برنامه ریزی شده", "دوره تعالی و معنوی بصیرت",
            "موردی", "نامحسوس", "ناگهانی", "نظارت تخصصی", "نظارت ستادی",
            "گزارش۱۰۲(بازدید فرماندهی )", "گزارش ۱۰۳(بدون بازبینه)",
        ])
        self.prediction_count_input = QSpinBox()
        self.prediction_count_input.setRange(1, 999999)
        self.prediction_count_input.setValue(1)
        self.prediction_count_input.setGroupSeparatorShown(True)
        self.prediction_count_input.setToolTip("تعداد پیش‌بینی قابل تغییر است.")

        # A locally styled connection card: purple styling is scoped to this card only.
        self.intranet_connection_card = RightAlignedGroupBox("اتصال به سامانه")
        self.intranet_connection_card.setObjectName("intranetConnectionCard")
        self.intranet_connection_card.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.intranet_connection_card.setAlignment(Qt.AlignmentFlag.AlignRight)
        connection_row = QHBoxLayout()
        connection_row.setContentsMargins(10, 18, 10, 10)
        connection_row.setSpacing(8)

        connection_row.addWidget(QLabel("نام کاربری:"))
        self.intranet_username_input = QLineEdit()
        self.intranet_username_input.setPlaceholderText("نام کاربری")
        self.intranet_username_input.setFixedWidth(145)
        connection_row.addWidget(self.intranet_username_input)

        connection_row.addWidget(QLabel("پسورد:"))
        self.intranet_password_input = QLineEdit()
        self.intranet_password_input.setPlaceholderText("رمز عبور")
        self.intranet_password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.intranet_password_input.setFixedWidth(145)
        connection_row.addWidget(self.intranet_password_input)

        connection_row.addWidget(QLabel("کد کپچا:"))
        self.captcha_image_label = QLabel("تصویر کپچا")
        self.captcha_image_label.setObjectName("captchaImagePreview")
        self.captcha_image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.captcha_image_label.setFixedSize(94, 38)
        connection_row.addWidget(self.captcha_image_label)

        self.captcha_input = QLineEdit()
        self.captcha_input.setPlaceholderText("کد تصویر")
        self.captcha_input.setFixedWidth(112)
        connection_row.addWidget(self.captcha_input)

        self.intranet_connect_button = QPushButton("اتصال به سامانه")
        self.intranet_connect_button.setObjectName("intranetConnectButton")
        self.intranet_connect_button.setMinimumHeight(38)
        self.intranet_connect_button.clicked.connect(self._attempt_intranet_connection)
        connection_row.addWidget(self.intranet_connect_button)

        self.intranet_connection_status = QLabel("● متصل نیست")
        self.intranet_connection_status.setObjectName("intranetConnectionStatus")
        self.intranet_connection_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        connection_row.addWidget(self.intranet_connection_status)

        self.intranet_connection_card.setLayout(connection_row)
        self.intranet_connection_card.title_label.setStyleSheet(
            "QLabel#rightAlignedGroupTitle {"
            "background:#A855F7; color:#3B0764; border:1px solid #9333EA;"
            "border-radius:7px; padding:3px 11px; font-size:10.5pt; font-weight:800;"
            "}"
        )
        self.intranet_connection_card.setStyleSheet("""
            QGroupBox#intranetConnectionCard {
                background-color: #D8B4FE;
                border: 1px solid #A855F7;
                border-radius: 12px;
                margin-top: 12px;
                padding: 5px;
                color: #3B0764;
                font-weight: 700;
            }
            QGroupBox#intranetConnectionCard::title {
                subcontrol-origin: margin;
                subcontrol-position: top right;
                padding: 0 8px;
                color: #581C87;
            }
            QGroupBox#intranetConnectionCard QLabel {
                color: #3B0764;
                background: transparent;
                font-weight: 700;
            }
            QGroupBox#intranetConnectionCard QLineEdit {
                background: #FFFFFF;
                color: #1F2937;
                border: 1px solid #A855F7;
                border-radius: 7px;
                padding: 5px 7px;
                min-height: 27px;
            }
            QGroupBox#intranetConnectionCard QLineEdit:focus {
                border: 2px solid #7E22CE;
            }
            QGroupBox#intranetConnectionCard QPushButton#intranetConnectButton {
                background: #7E22CE;
                color: #FFFFFF;
                border: 1px solid #6B21A8;
                border-radius: 8px;
                padding: 5px 12px;
                font-weight: 700;
            }
            QGroupBox#intranetConnectionCard QPushButton#intranetConnectButton:hover {
                background: #6B21A8;
            }
            QGroupBox#intranetConnectionCard QLabel#captchaImagePreview {
                background: #F3E8FF;
                border: 1px dashed #7E22CE;
                border-radius: 7px;
                color: #7E22CE;
            }
            QGroupBox#intranetConnectionCard QLabel#intranetConnectionStatus {
                color: #6B21A8;
                min-width: 90px;
            }
        """)

        # Build the program form before placing it in the page layout.
        form.addRow("کد برنامه:", self.code_input)
        form.addRow("یگان بازدیدکننده:", self.visitor_input)
        form.addRow("یگان بازدیدشونده:", self.visited_input)
        form.addRow("تاریخ شروع:", self.start_date_input)
        form.addRow("تاریخ پایان:", self.end_date_input)
        form.addRow("نوع برنامه:", self.program_type_input)
        form.addRow("روش اجرا:", self.inspection_type_input)
        form.addRow("پیش‌بینی تعداد:", self.prediction_count_input)

        # Three compact file rows directly below the program fields.
        self.pending_source_files: dict[str, Path | None] = {
            "agreement": None, "report": None,
        }
        self.pending_source_program_id: int | None = None
        self.source_file_labels: dict[str, QLineEdit] = {}
        self.source_file_buttons: dict[str, QPushButton] = {}
        source_file_specs = [
            ("agreement", "انتخاب فایل توافقات"),
            ("report", "انتخاب فایل گزارش نهایی *"),
        ]
        for key, title in source_file_specs:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(6)
            file_name = QLineEdit()
            file_name.setReadOnly(True)
            file_name.setPlaceholderText("فایلی انتخاب نشده است")
            file_name.setObjectName("sourceFileName")
            choose_button = QPushButton("انتخاب فایل")
            choose_button.setObjectName("secondaryActionButton")
            choose_button.setFixedWidth(112)
            choose_button.clicked.connect(
                lambda _checked=False, file_key=key: self.select_source_file(file_key)
            )
            row_layout.addWidget(file_name, 1)
            row_layout.addWidget(choose_button)
            form.addRow(title + ":", row)
            self.source_file_labels[key] = file_name
            self.source_file_buttons[key] = choose_button

        # The step-selection panel must exist before it is added to the layout.
        self.step_selection_box = RightAlignedGroupBox("بخش‌هایی که ایجنت باید ثبت کند")
        self.step_selection_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.step_selection_box.setAlignment(Qt.AlignmentFlag.AlignRight)
        step_selection_layout = QVBoxLayout()
        step_selection_layout.setContentsMargins(8, 10, 8, 8)
        step_selection_layout.setSpacing(5)
        self.step_selection_checks: dict[str, QCheckBox] = {}
        for step_key, step_title in WORKFLOW_STEPS:
            check = QCheckBox(step_title)
            check.setChecked(True)
            self.step_selection_checks[step_key] = check
            step_selection_layout.addWidget(check)
        self.step_selection_box.setLayout(step_selection_layout)
        self.step_selection_box.setMaximumWidth(260)

        save_button = QPushButton("ذخیره و ادامه")
        save_button.setObjectName("primaryActionButton")
        save_button.clicked.connect(self.save_program)
        new_button = QPushButton("ثبت جدید")
        new_button.setObjectName("secondaryActionButton")
        new_button.clicked.connect(self.clear_new_program_form)
        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        action_row.addWidget(save_button)
        action_row.addWidget(new_button)

        form_column = QWidget()
        form_column_layout = QVBoxLayout()
        form_column_layout.setContentsMargins(0, 0, 0, 0)
        form_column_layout.setSpacing(9)
        for field in (
            self.code_input, self.visitor_input, self.visited_input,
            self.start_date_input, self.end_date_input,
            self.program_type_input, self.inspection_type_input,
            self.prediction_count_input,
        ):
            field.setMinimumWidth(0)
        form_column_layout.addLayout(form)
        form_column_layout.addLayout(action_row)
        form_column_layout.addStretch(1)
        form_column.setLayout(form_column_layout)
        form_column.setMinimumWidth(0)

        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(4, 4, 4, 4)
        content_layout.setSpacing(14)
        content_layout.addWidget(form_column, 3)
        content_layout.addWidget(
            self.step_selection_box, 2, alignment=Qt.AlignmentFlag.AlignTop
        )
        content_widget = QWidget()
        content_widget.setLayout(content_layout)

        page_layout = QVBoxLayout()
        page_layout.setContentsMargins(4, 4, 4, 4)
        page_layout.setSpacing(10)
        page_layout.addWidget(self.intranet_connection_card)
        page_layout.addWidget(content_widget, 1)
        page.setLayout(page_layout)
        return page

    @staticmethod
    def _gregorian_to_jalali(year: int, month: int, day: int) -> tuple[int, int, int]:
        """Convert a Gregorian date to the Solar Hijri calendar."""
        g_month_days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
        gy = year - 1600
        gm = month - 1
        gd = day - 1
        gregorian_leap = (
            year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        )
        days = (
            365 * gy
            + (gy + 3) // 4
            - (gy + 99) // 100
            + (gy + 399) // 400
        )
        days += sum(g_month_days[:gm]) + gd
        if gm > 1 and gregorian_leap:
            days += 1

        days -= 79
        jy = 979 + 33 * (days // 12053)
        days %= 12053
        jy += 4 * (days // 1461)
        days %= 1461
        if days >= 366:
            jy += (days - 1) // 365
            days = (days - 1) % 365

        if days < 186:
            jm = 1 + days // 31
            jd = 1 + days % 31
        else:
            jm = 7 + (days - 186) // 30
            jd = 1 + (days - 186) % 30
        return jy, jm, jd

    def _refresh_header_clock(self) -> None:
        now = datetime.now()
        jalali_year, jalali_month, jalali_day = self._gregorian_to_jalali(
            now.year, now.month, now.day
        )
        weekdays = {
            0: "دوشنبه",
            1: "سه‌شنبه",
            2: "چهارشنبه",
            3: "پنجشنبه",
            4: "جمعه",
            5: "شنبه",
            6: "یکشنبه",
        }
        digits = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
        self.header_time_label.setText(
            "ساعت " + now.strftime("%H:%M:%S").translate(digits)
        )
        self.header_date_label.setText(
            f"تاریخ {jalali_year:04d}/{jalali_month:02d}/{jalali_day:02d}".translate(digits)
        )
        self.header_weekday_label.setText(weekdays[now.weekday()])

    def _check_intranet_connection(self) -> None:
        """Refresh the lamp every five seconds from the verified session state."""
        # This remains false until the real intranet login/session check is connected.
        self._set_intranet_connection_state(self.intranet_connection_verified)

    def _attempt_intranet_connection(self) -> None:
        # Never mark the portal green before a real login/session is verified.
        self.intranet_connection_verified = False
        self._set_intranet_connection_state(False)
        QMessageBox.information(
            self,
            "اتصال به سامانه",
            "کادرهای ورود آماده شده‌اند؛ اما ارتباط با سامانه اداره، دریافت تصویر کپچا "
            "و بررسی موفقیت ورود هنوز پیاده‌سازی نشده است.",
        )

    def _set_intranet_connection_state(self, connected: bool) -> None:
        """Synchronize the card label and the header's green/red connection lamp."""
        self.intranet_connection_verified = bool(connected)
        if connected:
            self.intranet_connection_status.setText("✓ متصل شد")
            self.intranet_connection_status.setStyleSheet(
                "color: #15803D; font-weight: 800;"
            )
            self.header_connection_dot.setStyleSheet(
                "color:#22C55E; background:transparent; padding:0px; font-size:14pt; font-weight:900;"
            )
            self.header_connection_label.setText("اتصال سامانه: وصل")
        else:
            self.intranet_connection_status.setText("● متصل نیست")
            self.intranet_connection_status.setStyleSheet(
                "color: #6B21A8; font-weight: 700;"
            )
            self.header_connection_dot.setStyleSheet(
                "color:#EF4444; background:transparent; padding:0px; font-size:14pt; font-weight:900;"
            )
            self.header_connection_label.setText("اتصال سامانه: قطع")

    def _build_list_tab(self) -> QWidget:
        page = QWidget()
        self.program_table = QTableWidget(0, 12)
        self.program_table.setHorizontalHeaderLabels(
            ["انتخاب", "شناسه سامانه", "کد برنامه", "یگان بازدیدکننده",
             "یگان بازدیدشونده", "تاریخ شروع", "تاریخ پایان", "نوع برنامه",
             "روش اجرا", "تعداد", "وضعیت", "عملیات"]
        )
        self.program_table.setColumnWidth(0, 62)
        self.program_table.setColumnWidth(1, 135)
        self.program_table.setColumnWidth(2, 120)
        self.program_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.program_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.program_table.setSelectionMode(QTableWidget.SelectionMode.ExtendedSelection)
        self.program_table.setAlternatingRowColors(True)
        self.program_table.horizontalHeader().setStretchLastSection(True)
        refresh_button = QPushButton("بروزرسانی فهرست")
        refresh_button.clicked.connect(self.refresh_programs)
        open_button = QPushButton("بازکردن پرونده و ادامه مراحل")
        open_button.clicked.connect(self.open_selected_program)
        select_all_button = QPushButton("انتخاب همه")
        select_all_button.setObjectName("secondaryActionButton")
        select_all_button.clicked.connect(self.select_all_program_rows)
        delete_button = QPushButton("حذف موارد انتخاب‌شده")
        delete_button.setObjectName("dangerActionButton")
        delete_button.clicked.connect(self.delete_selected_programs)
        self.program_table.cellDoubleClicked.connect(lambda _row, _column: self.open_selected_program())
        actions = QHBoxLayout()
        actions.addWidget(open_button)
        actions.addWidget(select_all_button)
        actions.addWidget(delete_button)
        actions.addWidget(refresh_button)
        actions.addStretch(1)
        layout = QVBoxLayout()
        layout.setSpacing(10)
        # Keep list actions visible in a fixed toolbar above the expanding table.
        layout.addLayout(actions)
        layout.addWidget(self.program_table, 1)
        page.setLayout(layout)
        return page

    def save_program(self) -> None:
        if self.pending_source_program_id is not None:
            already_saved_report = self.store.list_source_files(
                self.pending_source_program_id, "report"
            )
            if self.pending_source_files.get("report") is None and not already_saved_report:
                QMessageBox.warning(
                    self, "گزارش نهایی اجباری است",
                    "برای ادامه، فایل گزارش نهایی را انتخاب کنید.",
                )
                return
            failures = self._store_initial_source_files(self.pending_source_program_id)
            if failures:
                QMessageBox.warning(
                    self, "ذخیره فایل‌ها کامل نشد",
                    "پرونده برنامه ذخیره شده است، اما انتقال این فایل‌ها ناموفق بود. "
                    "در صورت نیاز فایل را دوباره انتخاب کنید و مجدداً ذخیره و ادامه را بزنید:\\n"
                    + "\\n".join(failures),
                )
                return
            program_id = self.pending_source_program_id
            self.pending_source_program_id = None
            self.refresh_programs()
            self._start_program_workflow(program_id)
            return

        code = self.code_input.text().strip().translate(
            str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
        )
        visitor = self.visitor_input.text().strip()
        visited = self.visited_input.text().strip()
        start_date = self.start_date_input.text().strip()
        end_date = self.end_date_input.text().strip()
        program_type = self.program_type_input.currentText().strip()
        inspection_type = self.inspection_type_input.currentText().strip()
        prediction_count = self.prediction_count_input.value()

        required = {
            "کد برنامه": code,
            "یگان بازدیدکننده": visitor,
            "یگان بازدیدشونده": visited,
            "تاریخ شروع": start_date,
            "تاریخ پایان": end_date,
            "نوع برنامه": program_type,
            "روش اجرا": inspection_type,
            "گزارش نهایی": (
                str(self.pending_source_files["report"])
                if self.pending_source_files.get("report") is not None else ""
            ),
        }
        missing = [label for label, value in required.items() if not value]
        if missing:
            QMessageBox.warning(self, "اطلاعات ناقص", "این موارد را تکمیل کنید:\\n" + "\\n".join(missing))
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
            program_id = self.store.create_program(
                code,
                visitor_unit=visitor,
                visited_unit=visited,
                start_date=start_date,
                end_date=end_date,
                program_type=program_type,
                inspection_type=inspection_type,
                prediction_count=prediction_count,
                step_preferences={key: check.isChecked() for key, check in self.step_selection_checks.items()},
            )
        except Exception as exc:
            QMessageBox.critical(
                self, "خطا در ذخیره",
                f"ذخیره برنامه انجام نشد.\\n{type(exc).__name__}: {exc}",
            )
            return

        failures = self._store_initial_source_files(program_id)
        if failures:
            self.pending_source_program_id = program_id
            self.refresh_programs()
            QMessageBox.warning(
                self, "برنامه ذخیره شد؛ انتقال فایل‌ها ناقص است",
                "اطلاعات برنامه ذخیره شد، اما فایل‌های زیر منتقل نشدند. "
                "فایل را دوباره انتخاب کنید و دکمه ذخیره و ادامه را بزنید:\\n"
                + "\\n".join(failures),
            )
            return

        self.refresh_programs()
        self._start_program_workflow(program_id)

    def _install_tab_close_button(self, index: int) -> None:
        """Install a compact, consistently styled × control on a tab."""
        if index < 0 or index >= self.tabs.count():
            return
        page = self.tabs.widget(index)
        close_button = QPushButton("×")
        close_button.setObjectName("tabCloseButton")
        close_button.setToolTip("بستن این تب")
        close_button.setCursor(Qt.CursorShape.PointingHandCursor)
        close_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        close_button.setFixedSize(14, 14)
        close_button.clicked.connect(
            lambda checked=False, target=page: self._close_tab(self.tabs.indexOf(target))
            if self.tabs.indexOf(target) >= 0 else None
        )
        self.tabs.tabBar().setTabButton(
            index, self.tabs.tabBar().ButtonPosition.RightSide, close_button
        )

    def _close_tab(self, index: int) -> None:
        """Close a workflow tab only after clearing its own saved data."""
        if index < 0 or index >= self.tabs.count():
            return
        page = self.tabs.widget(index)
        if page in (
            getattr(self, "entry_page", None),
            getattr(self, "saved_programs_page", None),
            getattr(self, "reports_page", None),
        ):
            return

        controller = getattr(self, "workflow_page", None)
        if page not in getattr(self, "workflow_stage_pages", []) or controller is None:
            return

        stage_key = str(page.property("workflowStageKey") or "")
        stage_title = self.tabs.tabText(index)
        answer = QMessageBox.question(
            self,
            "بستن و پاک‌سازی مرحله",
            f"با بستن «{stage_title}»، اطلاعات ذخیره‌شده همین مرحله پاک می‌شود.\n"
            "اطلاعات مراحل دیگر دست‌نخورده باقی می‌ماند. ادامه می‌دهید؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        try:
            controller.clear_stage_data(stage_key)
        except Exception as exc:
            QMessageBox.critical(
                self, "پاک‌سازی مرحله ناموفق",
                f"تب بسته نشد و اطلاعات پاک نشد.\n{type(exc).__name__}: {exc}",
            )
            return

        self.tabs.removeTab(index)
        page.hide()
        page.setParent(controller)
        QApplication.processEvents()

    def _close_active_workflow(self) -> None:
        """Remove every stage tab belonging to the previous program."""
        controller = getattr(self, "workflow_page", None)
        pages = []
        for page in (
            list(getattr(self, "workflow_stage_pages", []))
            + list(getattr(controller, "main_stage_pages", []))
        ):
            if page is not None and page not in pages:
                pages.append(page)

        for page in pages:
            index = self.tabs.indexOf(page)
            if index >= 0:
                self.tabs.removeTab(index)
            page.hide()
            page.setParent(None)
            page.deleteLater()

        if controller is not None:
            controller.deleteLater()

        self.workflow_page = None
        self.workflow_stage_pages = []
        if self.tabs.indexOf(self.entry_page) >= 0:
            self.tabs.setCurrentWidget(self.entry_page)

    def _start_program_workflow(self, program_id: int, open_all_stages: bool = False) -> None:
        """Open a workflow; existing records may show all stages immediately."""
        program = next(
            (item for item in self.store.list_programs() if item["id"] == program_id),
            None,
        )
        if program is None:
            QMessageBox.warning(self, "پرونده پیدا نشد", "برنامه ذخیره شد، اما پرونده آن پیدا نشد.")
            return

        try:
            # Replace the previous view, then register every workflow page in
            # the same tab widget. Navigation no longer moves widgets between
            # two competing QTabWidgets.
            self._close_active_workflow()

            controller = ProgramWorkflowDialog(self.store, program_id, self)
            decorate_window(controller)
            self.workflow_page = controller
            self.workflow_stage_pages = []
            controller.main_tabs = self.tabs
            controller.main_stage_pages = []

            # Only the first stage is added at registration time.
            # Later stages are inserted one by one when the user presses Continue.
            first_page = controller.stage_two_page
            inner_index = controller.workflow_tabs.indexOf(first_page)
            if inner_index >= 0:
                controller.workflow_tabs.removeTab(inner_index)
            first_page.setParent(None)
            first_page.setProperty("workflowStageKey", "stage_one")
            first_index = self.tabs.insertTab(1, first_page, "مرحله اول")
            self.tabs.tabBar().setTabData(first_index, "workflow-stage")
            self._install_tab_close_button(first_index)
            self.workflow_stage_pages.append(first_page)
            controller.main_stage_pages.append(first_page)

            if open_all_stages:
                # Reopening an existing record from the saved-programs list
                # should expose all workflow tabs at once.
                if controller.review_stage_page is not None:
                    controller._show_workflow_stage(
                        controller.review_stage_page, "مرحله دوم"
                    )
                controller._show_workflow_stage(
                    controller.status_page, "مرحله سوم-اجرا"
                )

            # New predictions keep the original sequential flow: only stage one
            # is visible until the user presses the Continue buttons.
            self.tabs.setCurrentWidget(first_page)
            QApplication.processEvents()
        except Exception as exc:
            QMessageBox.critical(
                self, "پرونده ذخیره شد؛ بازکردن مرحله بعد ناموفق بود",
                "اطلاعات برنامه ذخیره شده است، اما صفحه مراحل باز نشد. "
                "از بخش «برنامه‌های ذخیره‌شده» می‌توانید پرونده را دوباره باز کنید.\n\n"
                f"جزئیات خطا: {type(exc).__name__}: {exc}",
            )
            self.refresh_programs()
            return

        self.refresh_programs()
        for field in (
            self.code_input, self.visitor_input, self.visited_input,
            self.start_date_input, self.end_date_input,
        ):
            field.clear()
        for key, check in self.step_selection_checks.items():
            check.setChecked(True)
        for key in self.pending_source_files:
            self.pending_source_files[key] = None
            self.source_file_labels[key].clear()

    def clear_new_program_form(self) -> None:
        """Clear the entry form so a new program can be entered."""
        answer = QMessageBox.question(
            self,
            "ثبت برنامه جدید",
            "اطلاعات واردشده و فایل‌های انتخابی پاک شوند؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        # A new registration starts with a clean workspace: close all three
        # stage tabs from the previous registration before clearing the form.
        self._close_active_workflow()

        self.code_input.setText("000")
        self.visitor_input.clear()
        self.visited_input.clear()
        self.start_date_input.clear()
        self.end_date_input.clear()
        self.program_type_input.setCurrentIndex(0)
        self.inspection_type_input.setCurrentIndex(0)
        self.prediction_count_input.setValue(1)
        self.pending_source_program_id = None
        for key in self.pending_source_files:
            self.pending_source_files[key] = None
            self.source_file_labels[key].clear()
        for check in self.step_selection_checks.values():
            check.setChecked(True)
        self.code_input.setFocus()

    def start_new_program_from_workflow(self) -> None:
        """Close the current workflow tabs and prepare a blank registration form."""
        self._close_active_workflow()
        self.code_input.setText("000")
        self.visitor_input.clear()
        self.visited_input.clear()
        self.start_date_input.clear()
        self.end_date_input.clear()
        self.program_type_input.setCurrentIndex(0)
        self.inspection_type_input.setCurrentIndex(0)
        self.prediction_count_input.setValue(1)
        self.pending_source_program_id = None
        for key in self.pending_source_files:
            self.pending_source_files[key] = None
            self.source_file_labels[key].clear()
        for check in self.step_selection_checks.values():
            check.setChecked(True)
        self.tabs.setCurrentWidget(self.entry_page)
        self.code_input.setFocus()

    def select_source_file(self, category: str) -> None:
        """Choose or replace the single source file assigned to a workflow stage."""
        if category not in self.pending_source_files:
            return
        if category == "agreement":
            file_filter = "فایل Word (*.docx)"
            title = "انتخاب فایل Word"
        else:
            patterns = " ".join(f"*{extension}" for extension in sorted(REPORT_FILE_EXTENSIONS))
            file_filter = f"فایل‌های گزارش ({patterns})"
            title = "انتخاب گزارش نهایی"
        selected, _ = QFileDialog.getOpenFileName(self, title, "", file_filter)
        if not selected:
            return
        path = Path(selected)
        if category == "agreement" and path.suffix.lower() != ".docx":
            QMessageBox.warning(self, "نوع فایل نامعتبر", "برای بازبینه و توافقات فقط فایل Word با پسوند .docx پذیرفته می‌شود.")
            return
        if category == "report" and path.suffix.lower() not in REPORT_FILE_EXTENSIONS:
            QMessageBox.warning(self, "نوع فایل نامعتبر", "این نوع فایل برای گزارش نهایی پشتیبانی نمی‌شود.")
            return
        self.pending_source_files[category] = path
        self.source_file_labels[category].setText(path.name)

    def _store_initial_source_files(self, program_id: int) -> list[str]:
        """Copy the three optional source files locally; never parse the final report."""
        failures: list[str] = []
        categories = {
            "agreement": ("agreement", "AgreementSource"),
            "report": ("report", "FinalReport"),
        }
        for key, source in self.pending_source_files.items():
            if source is None:
                continue
            try:
                digest = sha256_file(source)
                folder_name = categories[key][1]
                target_dir = self.store.database_path.parent / "Programs" / str(program_id) / folder_name
                stored = target_dir / f"{digest[:16]}_{source.name}"
                copy_report_file(source, stored, expected_sha256=digest)
                self.store.add_source_file(
                    program_id, source.name, str(stored), categories[key][0], digest
                )
            except (OSError, ValueError) as exc:
                failures.append(f"{source.name}: {exc}")
        return failures

    def open_selected_program(self) -> None:
        row = self.program_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب برنامه", "ابتدا یک برنامه را از فهرست انتخاب کنید.")
            return
        code_item = self.program_table.item(row, 2)
        if code_item is None:
            return
        code = code_item.text()
        program = next((p for p in self.store.list_programs() if p["program_code"] == code), None)
        if program is None:
            QMessageBox.warning(self, "پرونده پیدا نشد", "اطلاعات برنامه در پایگاه داده موجود نیست.")
            return
        self._start_program_workflow(program["id"], open_all_stages=True)

    def refresh_programs(self) -> None:
        rows = self.store.list_programs()
        self.program_table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            values = (
                row["program_code"], row["visitor_unit"], row["visited_unit"],
                row["start_date"], row["end_date"], row["program_type"],
                row["inspection_type"], row["prediction_count"], row["status"],
            )
            checkbox_item = QTableWidgetItem()
            checkbox_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable
            )
            checkbox_item.setCheckState(Qt.CheckState.Unchecked)
            self.program_table.setItem(row_index, 0, checkbox_item)
            system_id_item = QTableWidgetItem("—")
            system_id_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            system_id_item.setToolTip("شناسه پس از اتصال و ثبت موفق در سامانه اداره نمایش داده می‌شود.")
            self.program_table.setItem(row_index, 1, system_id_item)
            for column, value in enumerate(values, start=2):
                item = QTableWidgetItem(str(value or ""))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 2:
                    item.setData(Qt.ItemDataRole.UserRole, int(row["id"]))
                self.program_table.setItem(row_index, column, item)
            menu_button = QPushButton("☰")
            menu_button.setToolTip("عملیات برنامه")
            menu = QMenu(menu_button)
            execute_action = menu.addAction("اجرا")
            execute_action.triggered.connect(
                lambda _checked=False, target_row=row_index: self._execute_program_row(target_row)
            )
            menu_button.setMenu(menu)
            self.program_table.setCellWidget(row_index, 11, menu_button)

    def _execute_program_row(self, row: int) -> None:
        """Open the local workflow for the selected prediction record."""
        if row < 0 or row >= self.program_table.rowCount():
            return
        self.program_table.selectRow(row)
        self.open_selected_program()

    def select_all_program_rows(self) -> None:
        """Check every saved program row for bulk actions."""
        for row in range(self.program_table.rowCount()):
            checkbox = self.program_table.item(row, 0)
            if checkbox is not None:
                checkbox.setCheckState(Qt.CheckState.Checked)

    def delete_selected_programs(self) -> None:
        """Delete selected local program records after an explicit confirmation."""
        selected_rows = [
            row for row in range(self.program_table.rowCount())
            if (
                self.program_table.item(row, 0) is not None
                and self.program_table.item(row, 0).checkState() == Qt.CheckState.Checked
            )
        ]
        if not selected_rows:
            QMessageBox.information(
                self, "انتخاب پرونده",
                "ابتدا یک یا چند پرونده را انتخاب کنید. برای انتخاب همه از دکمه «انتخاب همه» استفاده کنید.",
            )
            return

        selected = []
        for row_index in selected_rows:
            item = self.program_table.item(row_index, 2)
            if item is None:
                continue
            program_id = item.data(Qt.ItemDataRole.UserRole)
            if program_id is not None:
                selected.append((int(program_id), item.text()))
        if not selected:
            return

        preview = "\\n".join(f"• {code}" for _program_id, code in selected[:12])
        if len(selected) > 12:
            preview += f"\\nو {len(selected) - 12} پرونده دیگر"
        answer = QMessageBox.question(
            self, "تأیید حذف پرونده‌ها",
            f"تعداد {len(selected)} پرونده برای همیشه از برنامه و حافظه محلی حذف می‌شود.\\n"
            f"{preview}\\n\\nآیا مطمئن هستید؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        active_controller = getattr(self, "workflow_page", None)
        active_id = getattr(active_controller, "program_id", None)
        if active_id is not None and any(pid == int(active_id) for pid, _ in selected):
            self._close_active_workflow()

        failed = []
        for program_id, code in selected:
            try:
                if not self.store.delete_program(program_id):
                    failed.append(f"{code}: پرونده در پایگاه داده پیدا نشد")
                    continue
                program_folder = (
                    self.store.database_path.parent / "Programs" / str(program_id)
                ).resolve()
                programs_root = (
                    self.store.database_path.parent / "Programs"
                ).resolve()
                if program_folder.is_relative_to(programs_root) and program_folder.is_dir():
                    shutil.rmtree(program_folder)
            except OSError as exc:
                failed.append(f"{code}: {exc}")
            except Exception as exc:
                failed.append(f"{code}: {type(exc).__name__}: {exc}")

        self.refresh_programs()
        if failed:
            QMessageBox.warning(
                self, "حذف ناقص",
                "برخی پرونده‌ها حذف نشدند یا پاک‌سازی پوشه آن‌ها کامل نشد:\\n"
                + "\\n".join(failed),
            )
        else:
            QMessageBox.information(
                self, "حذف انجام شد",
                f"{len(selected)} پرونده از فهرست و پایگاه داده محلی حذف شد.",
            )




class ReviewTargetDialog(QDialog):
    """Independent review checklist and Word source for one review target."""

    def __init__(self, store: LocalStore, target_id: int, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.target_id = target_id
        self.target = self.store.get_review_target(target_id)
        if self.target is None:
            raise ValueError("بازبینه موردنظر پیدا نشد.")
        self.setWindowTitle(f'جزئیات بازبینه {self.target["target_code"]}')
        self.resize(1120, 650)
        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        root = QVBoxLayout(self)
        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels(
            ["غیرفعال", "ردیف", "متن بند", "نمره", "کیفیت", "رده خودی", "رده مافوق", "توضیحات"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.table.setAlternatingRowColors(False)
        self.table.setItemDelegate(ReviewRowDelegate(self.table))
        self.table.setEditTriggers(
            QTableWidget.EditTrigger.DoubleClicked | QTableWidget.EditTrigger.EditKeyPressed
        )
        self.table.itemChanged.connect(self.on_item_changed)
        self.table.cellClicked.connect(self.edit_text_cell)
        root.addWidget(self.table, 1)
        action_row = QHBoxLayout()
        save_button = QPushButton("ثبت")
        save_button.setObjectName("primaryActionButton")
        save_button.clicked.connect(self.save_and_close)
        close_button = QPushButton("بستن")
        close_button.setObjectName("secondaryActionButton")
        close_button.clicked.connect(self.reject)
        action_row.addStretch(1)
        action_row.addWidget(close_button)
        action_row.addWidget(save_button)
        root.addLayout(action_row)
        self.refresh_items()

    def save_and_close(self) -> None:
        # Checkbox changes are persisted immediately; table edits are persisted
        # on each edit. Refresh once more before closing to keep the view current.
        self.refresh_items()
        self.accept()

    def choose_source(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self, "انتخاب فایل Word بازبینه", "", "Word Document (*.docx)"
        )
        if not selected:
            return
        source = Path(selected)
        if source.suffix.lower() != ".docx":
            QMessageBox.warning(self, "نوع فایل نامعتبر", "فقط فایل Word با پسوند .docx پذیرفته می‌شود.")
            return
        try:
            digest = sha256_file(source)
            target_dir = self.store.database_path.parent / "Programs" / str(self.target["program_id"]) / "ReviewTargets" / str(self.target_id)
            stored = target_dir / f"{digest[:16]}_{source.name}"
            copy_report_file(source, stored, expected_sha256=digest)
            self.store.set_review_target_source(self.target_id, str(stored))
            self.target = self.store.get_review_target(self.target_id)
            self.source_label.setText(source.name)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "ذخیره فایل ناموفق", str(exc))

    def import_source(self) -> None:
        source_path = str(self.target["source_path"] or "")
        if not source_path or not Path(source_path).is_file():
            QMessageBox.information(self, "فایل بازبینه", "ابتدا فایل Word همین بازبینه را انتخاب کنید.")
            return
        try:
            imported = extract_review_items(source_path)
            if not imported:
                raise ValueError("هیچ بندی از جدول Word شناسایی نشد.")
            # Import directly without a preview/confirmation; replacement is atomic
            # and scoped to this target, so repeated imports never duplicate rows.
            self.store.replace_review_items(self.target_id, imported)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "خواندن فایل بازبینه ناموفق", str(exc))
            return
        self.refresh_items()

    def refresh_items(self) -> None:
        rows = self.store.list_review_items(self.target_id)
        self.table.blockSignals(True)
        self.table.setRowCount(len(rows))
        for row_index, row in enumerate(rows):
            enabled = bool(row["enabled"])
            checkbox = QTableWidgetItem("")
            checkbox.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            checkbox.setCheckState(Qt.CheckState.Unchecked if enabled else Qt.CheckState.Checked)
            checkbox.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(row_index, 0, checkbox)
            values = (row["item_order"], row["item_text"], row["score"], row["execution_quality"], row["own_rank"], row["superior_rank"], row["notes"])
            for column, value in enumerate(values, start=1):
                cell = QTableWidgetItem(str(value))
                if column in (3, 4, 5, 6):
                    cell.setFlags(cell.flags() | Qt.ItemFlag.ItemIsEditable)
                if column == 2:
                    cell.setData(Qt.ItemDataRole.UserRole, int(row["id"]))
                self.table.setItem(row_index, column, cell)
            self.apply_row_state(row_index, enabled)
        self.table.blockSignals(False)

    def apply_row_state(self, row: int, enabled: bool) -> None:
        for column in range(self.table.columnCount()):
            cell = self.table.item(row, column)
            if cell is not None:
                cell.setData(ReviewRowDelegate.DISABLED_ROW_ROLE, not enabled)
        self.table.setRowHeight(row, 36)
        self.table.viewport().update()

    def on_item_changed(self, item: QTableWidgetItem) -> None:
        identity = self.table.item(item.row(), 2)
        item_id = identity.data(Qt.ItemDataRole.UserRole) if identity else None
        if item_id is None:
            return
        if item.column() == 0:
            enabled = item.checkState() != Qt.CheckState.Checked
            try:
                self.store.set_review_item_enabled(int(item_id), enabled)
            except ValueError as exc:
                QMessageBox.warning(self, "تغییر وضعیت ناموفق", str(exc))
                self.refresh_items()
                return
            self.apply_row_state(item.row(), enabled)
            return
        if item.column() not in (2, 3, 4, 5, 6, 7):
            return
        values = [self.table.item(item.row(), column).text() for column in range(2, 8)]
        try:
            number_map = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫", "01234567890123456789.")
            score = float(values[1].translate(number_map).replace(",", "."))
            quality = float(values[2].translate(number_map).replace(",", "."))
            self.store.update_review_item(int(item_id), values[0], score, quality, values[3], values[4], values[5])
        except (ValueError, TypeError) as exc:
            QMessageBox.warning(self, "ویرایش بند ناموفق", str(exc) or "نمره و کیفیت باید عدد معتبر باشند.")
            self.refresh_items()

    def edit_text_cell(self, row: int, column: int) -> None:
        if column not in (2, 7):
            return
        cell = self.table.item(row, column)
        identity = self.table.item(row, 2)
        item_id = identity.data(Qt.ItemDataRole.UserRole) if identity else None
        if cell is None or item_id is None:
            return
        is_text = column == 2
        dialog = QDialog(self)
        dialog.setWindowTitle("ویرایش متن بند" if is_text else "ویرایش توضیحات")
        dialog.resize(560, 300)
        layout = QVBoxLayout(dialog)
        editor = QTextEdit()
        editor.setPlainText(cell.text())
        layout.addWidget(editor)
        buttons = QHBoxLayout()
        save = QPushButton("ذخیره تغییرات")
        cancel = QPushButton("انصراف")
        buttons.addWidget(save)
        buttons.addWidget(cancel)
        layout.addLayout(buttons)
        cancel.clicked.connect(dialog.reject)
        def save_text() -> None:
            values = [self.table.item(row, index).text() for index in range(2, 8)]
            values[0 if is_text else 5] = editor.toPlainText().strip()
            try:
                number_map = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫", "01234567890123456789.")
                score = float(values[1].translate(number_map).replace(",", "."))
                quality = float(values[2].translate(number_map).replace(",", "."))
                self.store.update_review_item(int(item_id), values[0], score, quality, values[3], values[4], values[5])
            except (ValueError, TypeError) as exc:
                QMessageBox.warning(dialog, "ذخیره ناموفق", str(exc) or "اطلاعات واردشده معتبر نیست.")
                return
            self.refresh_items()
            dialog.accept()
        save.clicked.connect(save_text)
        dialog.exec()


class ProgramWorkflowDialog(QWidget):
    """Local program file with resumable step status and group personnel."""

    def __init__(self, store: LocalStore, program_id: int, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.program_id = program_id
        self.step_preferences = self.store.get_step_preferences(self.program_id)
        self.status_page = QWidget()
        status_layout = QVBoxLayout(self.status_page)
        status_layout.setContentsMargins(16, 12, 16, 16)
        status_layout.setSpacing(5)
        status_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.submission_step_names = [
            ("پیش‌بینی برنامه", "prediction"),
            ("اجرای برنامه", "execution"),
            ("سازماندهی", "organization"),
            ("گروه", "group"),
            ("بازبینه", "review"),
            ("توافقات", "agreements"),
            ("تشویقات", "commendations"),
            ("تنبیهات", "discipline"),
            ("گزارش", "report"),
        ]
        self.submission_overview_table = QTableWidget(len(self.submission_step_names), 3)
        self.submission_overview_table.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.submission_overview_table.horizontalHeader().setLayoutDirection(
            Qt.LayoutDirection.RightToLeft
        )
        self.submission_overview_table.setItemDelegateForColumn(
            2, RightAlignedItemDelegate(self.submission_overview_table)
        )
        self.submission_overview_table.setHorizontalHeaderLabels(
            ["ردیف", "بخش‌های قابل ارسال", "توضیحات و اطلاعات ثبت‌شده"]
        )
        self.submission_overview_table.horizontalHeaderItem(2).setTextAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.submission_overview_table.verticalHeader().setVisible(False)
        self.submission_overview_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.submission_overview_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.submission_overview_table.horizontalHeader().setStretchLastSection(True)
        self.submission_overview_table.setColumnWidth(0, 55)
        self.submission_overview_table.setColumnWidth(1, 150)
        self.submission_overview_table.setWordWrap(True)
        self.submission_overview_table.setMaximumHeight(310)
        for row, (title, _key) in enumerate(self.submission_step_names):
            number_item = QTableWidgetItem(str(row + 1))
            number_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            title_item = QTableWidgetItem(title)
            detail_item = QTableWidgetItem("در انتظار ثبت اطلاعات")
            detail_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignAbsolute
                | Qt.AlignmentFlag.AlignVCenter
            )
            self.submission_overview_table.setItem(row, 0, number_item)
            self.submission_overview_table.setItem(row, 1, title_item)
            self.submission_overview_table.setItem(row, 2, detail_item)
        status_layout.addWidget(self.submission_overview_table)

        run_agent = QPushButton("تأیید نهایی و ارسال به سامانه")
        run_agent.setObjectName("finalSubmitButton")
        run_agent.setMinimumHeight(46)
        run_agent.setStyleSheet(
            "QPushButton#finalSubmitButton { background-color:#FACC15; color:#111827; "
            "border:1px solid #D4A900; border-radius:8px; padding:8px 18px; "
            "font-weight:700; } "
            "QPushButton#finalSubmitButton:hover { background-color:#FDE047; } "
            "QPushButton#finalSubmitButton:disabled { background-color:#E5E7EB; color:#6B7280; }"
        )
        run_agent.clicked.connect(self.run_agent)
        status_layout.addWidget(run_agent)
        self.final_run_button = run_agent

        # Live submission status: remains at 0 until real intranet automation reports progress.
        self.submission_status_label = QLabel("وضعیت: آماده شروع فرایند ثبت")
        self.submission_status_label.setObjectName("submissionStatusLabel")
        self.submission_status_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.submission_progress_bar = QProgressBar()
        self.submission_progress_bar.setObjectName("submissionProgressBar")
        self.submission_progress_bar.setRange(0, 100)
        self.submission_progress_bar.setValue(0)
        self.submission_progress_bar.setFormat("۰٪")
        self.submission_progress_bar.setTextVisible(True)
        self.submission_progress_bar.setMinimumHeight(24)
        self.submission_progress_bar.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.submission_progress_bar.setStyleSheet(
            "QProgressBar#submissionProgressBar {"
            "background:#E8EDF3; color:#26364A; border:1px solid #CBD5E1;"
            "border-radius:8px; text-align:center; font-weight:700; }"
            "QProgressBar#submissionProgressBar::chunk {"
            "background:#159A78; border-radius:7px; }"
        )
        status_layout.addWidget(self.submission_status_label)
        status_layout.addWidget(self.submission_progress_bar)

        self.submission_progress_table = QTableWidget(10, 4)
        self.submission_progress_table.setHorizontalHeaderLabels(
            ["مرحله", "وضعیت ثبت", "درصد پیشرفت", "نتیجه / علت خطا"]
        )
        self.submission_progress_table.verticalHeader().setVisible(False)
        self.submission_progress_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.submission_progress_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.submission_progress_table.horizontalHeader().setStretchLastSection(True)
        self.submission_progress_table.setColumnWidth(0, 125)
        self.submission_progress_table.setColumnWidth(1, 115)
        self.submission_progress_table.setColumnWidth(2, 105)
        self.submission_progress_table.setMinimumHeight(300)
        self.submission_progress_table.setMaximumHeight(420)
        self.submission_progress_table.hide()
        self._reset_submission_progress_table()
        status_layout.addWidget(self.submission_progress_table)

        new_program_button = QPushButton("ثبت برنامه جدید")
        new_program_button.setObjectName("primaryActionButton")
        new_program_button.setMinimumHeight(42)
        new_program_button.clicked.connect(self.start_new_program)
        status_layout.addWidget(new_program_button)
        organization_box = RightAlignedGroupBox("سازماندهی .۱")
        organization_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        organization_box.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.organization_box = organization_box
        organization_row = QHBoxLayout()
        organization_row.setSpacing(14)

        self.travel_mode_input = QComboBox()
        self.travel_mode_input.addItems(["زمینی", "هوایی"])
        self.travel_mode_input.setMinimumHeight(42)
        self.travel_mode_input.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.supervision_days_input = QSpinBox()
        self.supervision_days_input.setRange(0, 365)
        self.supervision_days_input.setSpecialValueText(" ")
        self.supervision_days_input.setSingleStep(1)
        self.supervision_days_input.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.supervision_days_input.setValue(0)
        self.supervision_days_input.setMinimumHeight(42)
        self.supervision_days_input.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        self.distance_input = QSpinBox()
        self.distance_input.setRange(0, 1000000)
        self.distance_input.setSingleStep(1)
        self.distance_input.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.distance_input.setSpecialValueText(" ")
        self.distance_input.setValue(0)
        self.distance_input.setMinimumHeight(42)
        self.distance_input.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        for field_label, field_widget in (
            ("نحوه سفر", self.travel_mode_input),
            ("مدت نظارت (روز)", self.supervision_days_input),
            ("مسافت (کیلومتر)", self.distance_input),
        ):
            field_column = QVBoxLayout()
            field_column.setSpacing(5)
            label = QLabel(field_label)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("font-weight: 600;")
            field_column.addWidget(label)
            field_column.addWidget(field_widget)
            organization_row.addLayout(field_column, 1)

        organization_box.setLayout(organization_row)

        self.review_box = RightAlignedGroupBox("بازبینه .۳")
        self.review_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.review_box.setAlignment(Qt.AlignmentFlag.AlignRight)
        review_layout = QVBoxLayout()
        target_entry = QHBoxLayout()
        target_entry.setSpacing(8)
        code_column = QVBoxLayout()
        code_column.addWidget(QLabel("کد / شماره بازبینه"))
        self.review_target_code = QLineEdit()
        self.review_target_code.setPlaceholderText("کد بازبینه")
        code_column.addWidget(self.review_target_code)
        date_column = QVBoxLayout()
        date_column.addWidget(QLabel("تاریخ بازبینه"))
        self.review_date_input = JalaliDateEdit()
        date_column.addWidget(self.review_date_input)
        file_column = QVBoxLayout()
        file_column.addWidget(QLabel("فایل بازبینه (Word)"))
        file_row = QHBoxLayout()
        self.review_file_input = QLineEdit()
        self.review_file_input.setReadOnly(True)
        self.review_file_input.setPlaceholderText("فایل Word را انتخاب کنید")
        choose_review_file = QPushButton("انتخاب فایل")
        choose_review_file.setObjectName("secondaryActionButton")
        choose_review_file.clicked.connect(self.choose_review_file)
        file_row.addWidget(self.review_file_input, 1)
        file_row.addWidget(choose_review_file)
        file_column.addLayout(file_row)
        target_entry.addLayout(code_column, 1)
        target_entry.addLayout(date_column, 1)
        target_entry.addLayout(file_column, 3)
        review_layout.addLayout(target_entry)
        add_target = QPushButton("ثبت بازبینه")
        add_target.setObjectName("primaryActionButton")
        add_target.clicked.connect(self.add_review_target)
        review_layout.addWidget(add_target, alignment=Qt.AlignmentFlag.AlignLeft)
        self.review_targets_table = QTableWidget(0, 6)
        self.review_targets_table.setHorizontalHeaderLabels(
            ["ردیف", "کد / شماره بازبینه", "تاریخ", "کل بندها", "بندهای فعال", "بندهای غیرفعال"]
        )
        self.review_targets_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.review_targets_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.review_targets_table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.review_targets_table.horizontalHeader().setStretchLastSection(True)
        self.review_targets_table.cellClicked.connect(self.open_review_target)
        self.review_targets_table.setToolTip("برای نمایش جزئیات، روی ردیف بازبینه کلیک کنید.")
        review_layout.addWidget(self.review_targets_table)
        review_actions = QHBoxLayout()
        review_actions.setSpacing(5)
        to_final_button = QPushButton("ادامه به مرحله سوم-اجرا")
        to_final_button.setObjectName("primaryActionButton")
        to_final_button.setFixedSize(178, 48)
        to_final_button.clicked.connect(self.open_status_window)
        review_actions.addWidget(to_final_button)

        # Compact, equal-size summary boxes between Continue and the average score.
        summary_boxes = [
            ("تعداد محاسن", "#DCFCE7", "#166534", "#86EFAC"),
            ("تعداد معایب جزئی", "#FEF3C7", "#92400E", "#FCD34D"),
            ("تعداد معایب اساسی", "#FEF3C7", "#92400E", "#FCD34D"),
            ("تعداد نواقص جزئی", "#FEE2E2", "#991B1B", "#FCA5A5"),
            ("تعداد نواقص اساسی", "#FEE2E2", "#991B1B", "#FCA5A5"),
            ("تعداد انجام وظیفه", "#DBEAFE", "#1E40AF", "#93C5FD"),
            ("تعداد کل فعالیت‌ها", "#EDE9FE", "#5B21B6", "#C4B5FD"),
        ]
        for title, background, foreground, border in summary_boxes:
            box = QLabel(f"{title}\n۰")
            box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.setWordWrap(True)
            box.setFixedSize(91, 48)
            box.setStyleSheet(
                "QLabel {"
                f"color:{foreground}; background:{background}; border:1px solid {border};"
                "border-radius:7px; padding:2px; font-size:9px; font-weight:700;"
                "}"
            )
            review_actions.addWidget(box)

        average_score_label = QLabel("نمره میانگین\n۱۰۰")
        average_score_label.setObjectName("averageScoreLabel")
        average_score_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        average_score_label.setWordWrap(True)
        average_score_label.setFixedSize(91, 48)
        average_score_label.setStyleSheet(
            "QLabel#averageScoreLabel { color:#1D4ED8; background:#EFF6FF; "
            "border:1px solid #BFDBFE; border-radius:7px; padding:2px; "
            "font-size:10px; font-weight:700; }"
        )
        review_actions.addWidget(average_score_label)
        review_layout.addLayout(review_actions)
        self.review_box.setLayout(review_layout)

        self.agreements_box = RightAlignedGroupBox("توافقات .۴")
        self.agreements_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.agreements_box.setAlignment(Qt.AlignmentFlag.AlignRight)
        agreements_layout = QVBoxLayout()
        self.agreements_table = QTableWidget(0, 3)
        self.agreements_table.setHorizontalHeaderLabels(["متن توافق", "وضعیت پیگیری", "حذف"])
        self.agreements_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.agreements_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.agreements_table.horizontalHeader().setStretchLastSection(False)
        self.agreements_table.setColumnWidth(0, 570)
        self.agreements_table.setColumnWidth(1, 105)
        self.agreements_table.setColumnWidth(2, 76)
        agreements_layout.addWidget(self.agreements_table)
        agreements_note = QLabel("متن هر توافق از فایل انتخاب‌شده در صفحه اول وارد می‌شود. متن و وضعیت پیگیری را مستقیماً در همین جدول ویرایش کنید.")
        agreements_note.setWordWrap(True)
        agreements_layout.addWidget(agreements_note)
        self.agreements_box.setLayout(agreements_layout)

        self.commendations_box = self._build_personnel_action_box(
            "تشویقات .۳ — ماده ۱۱۳", "commendation", 113
        )
        self.discipline_box = self._build_personnel_action_box(
            "تنبیهات .۴ — ماده ۱۱۶", "discipline", 116
        )

        self.personnel_box = RightAlignedGroupBox("گروه .۲")
        self.personnel_box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.personnel_box.setAlignment(Qt.AlignmentFlag.AlignRight)
        personnel_layout = QVBoxLayout()
        personnel_entry = QHBoxLayout()
        self.group_code_input = QLineEdit()
        self.group_code_input.setPlaceholderText("شماره پرسنلی عضو گروه (دقیقاً ۹ رقم)")
        self.group_code_input.setMinimumHeight(36)
        group_add_button = QPushButton("🔍 افزودن عضو")
        group_add_button.setObjectName("primaryActionButton")
        group_add_button.setFixedHeight(36)
        group_add_button.clicked.connect(self.add_group_member)
        personnel_entry.addWidget(self.group_code_input, 1)
        personnel_entry.addWidget(group_add_button)
        personnel_layout.addLayout(personnel_entry)
        personnel_layout.addWidget(QLabel("اعضای ثبت‌شده گروه:"))
        self.group_members_table = QTableWidget(0, 1)
        self.group_members_table.setHorizontalHeaderLabels(["شماره پرسنلی"])
        self.group_members_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.group_members_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.group_members_table.setAlternatingRowColors(True)
        self.group_members_table.setMinimumHeight(105)
        self.group_members_table.setMaximumHeight(155)
        self.group_members_table.horizontalHeader().setStretchLastSection(True)
        personnel_layout.addWidget(self.group_members_table)
        group_actions = QHBoxLayout()
        group_delete_button = QPushButton("حذف عضو انتخاب‌شده")
        group_delete_button.clicked.connect(self.delete_group_member)
        group_actions.addWidget(group_delete_button)
        group_actions.addStretch(1)
        personnel_layout.addLayout(group_actions)
        self.personnel_box.setLayout(personnel_layout)
        self.personnel_box.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred
        )

        actions_row = QWidget()
        actions_row.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.actions_row = actions_row
        actions_row_layout = QHBoxLayout(actions_row)
        actions_row_layout.setContentsMargins(0, 0, 0, 0)
        actions_row_layout.setSpacing(12)
        actions_row_layout.addWidget(self.commendations_box, 1)
        actions_row_layout.addWidget(self.discipline_box, 1)

        self.workflow_tabs = QTabWidget()
        self.workflow_tabs.setLayoutDirection(Qt.LayoutDirection.RightToLeft)

        stage_two_page = QWidget()
        stage_two_layout = QVBoxLayout(stage_two_page)
        stage_two_layout.addWidget(organization_box)
        stage_two_layout.addWidget(self.personnel_box)
        stage_two_layout.addWidget(actions_row)
        stage_two_layout.addWidget(self.agreements_box)
        stage_two_layout.addStretch(1)
        self.review_stage_enabled = bool(self.step_preferences.get("review", True))

        to_review_button = QPushButton(
            "ادامه به مرحله دوم: بازبینه" if self.review_stage_enabled
            else "ادامه به مرحله سوم-اجرا"
        )
        to_review_button.setObjectName("primaryActionButton")
        to_review_button.setMinimumHeight(42)
        to_review_button.clicked.connect(self.continue_from_stage_two)
        stage_two_layout.addWidget(to_review_button, alignment=Qt.AlignmentFlag.AlignHCenter)

        self.stage_two_page = stage_two_page
        self.workflow_tabs.addTab(stage_two_page, "مرحله اول")
        if self.review_stage_enabled:
            stage_three_page = QWidget()
            stage_three_layout = QVBoxLayout(stage_three_page)
            stage_three_layout.addWidget(self.review_box)
            stage_three_layout.addStretch(1)
            self.review_stage_page = stage_three_page
            self.workflow_tabs.addTab(stage_three_page, "مرحله دوم")
        else:
            self.review_stage_page = None

        self.workflow_tabs.addTab(self.status_page, "مرحله سوم-اجرا")

        self.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(10, 10, 10, 10)
        page_layout.addWidget(self.workflow_tabs)
        saved_organization = self.store.get_organization(self.program_id)
        if saved_organization is not None:
            self.travel_mode_input.setCurrentText(saved_organization["travel_mode"])
            self.supervision_days_input.setValue(saved_organization["supervision_days"] or 0)
            self.distance_input.setValue(saved_organization["distance_km"] or 0)
        self.travel_mode_input.currentTextChanged.connect(self._save_organization_automatically)
        self.supervision_days_input.valueChanged.connect(self._save_organization_automatically)
        self.distance_input.valueChanged.connect(self._save_organization_automatically)
        self._apply_step_preferences()
        self._load_initial_agreements()
        self.refresh()
        decorate_window(self)

    def clear_stage_data(self, stage_key: str) -> None:
        """Clear only the data and widgets belonging to the closed stage tab."""
        # Load the program record before branching so every stage-cleanup path
        # has a defined record available (including the final stage).
        program = self.store.get_program(self.program_id)
        self.store.clear_workflow_stage_data(self.program_id, stage_key)

        if stage_key == "stage_one":
            # Suppress autosave signals while restoring the first stage defaults.
            for widget in (
                self.travel_mode_input,
                self.supervision_days_input,
                self.distance_input,
            ):
                widget.blockSignals(True)
            self.travel_mode_input.setCurrentText("زمینی")
            self.supervision_days_input.setValue(0)
            self.distance_input.setValue(0)
            for widget in (
                self.travel_mode_input,
                self.supervision_days_input,
                self.distance_input,
            ):
                widget.blockSignals(False)
            self.group_code_input.clear()
            self.commendation_code_input.clear()
            self.discipline_code_input.clear()

        elif stage_key == "stage_two":
            self.review_target_code.clear()
            end_date = str(program["end_date"] or "") if program else ""
            self.review_date_input.setText(
                end_date.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
            )
            self.review_targets_table.setRowCount(0)

        elif stage_key == "stage_three":
            self._reset_status_page()
        else:
            raise ValueError(f"Unknown workflow stage: {stage_key}")

        self.refresh()

    def continue_from_stage_two(self) -> None:
        """Open the next stage directly in the main window."""
        if self.step_preferences.get("organization", True):
            missing = []
            if self.supervision_days_input.value() <= 0:
                missing.append("مدت نظارت")
            if self.distance_input.value() <= 0:
                missing.append("مسافت (کیلومتر)")
            if missing:
                QMessageBox.warning(
                    self.stage_two_page, "اطلاعات سازماندهی ناقص است",
                    "برای رفتن به مرحله بعد، این موارد را وارد کنید:\\n"
                    + "\\n".join(missing),
                )
                return
            self._save_organization_automatically()
        if self.review_stage_enabled and self.review_stage_page is not None:
            self.open_review_final_window()
        else:
            self.open_status_window()

    def _show_workflow_stage(self, page: QWidget, title: str) -> None:
        """Ensure the requested stage tab exists, then make it the visible tab."""
        main_tabs = getattr(self, "main_tabs", None)
        if main_tabs is None:
            inner_index = self.workflow_tabs.indexOf(page)
            if inner_index >= 0:
                self.workflow_tabs.setCurrentIndex(inner_index)
            return

        if main_tabs.indexOf(page) < 0:
            inner_index = self.workflow_tabs.indexOf(page)
            if inner_index >= 0:
                self.workflow_tabs.removeTab(inner_index)
            page.hide()
            page.setParent(None)

            # Restore the original order when a previously closed stage is reopened.
            if page is self.review_stage_page:
                previous_page = self.stage_two_page
            else:
                previous_page = (
                    self.review_stage_page
                    if self.review_stage_page is not None
                    and main_tabs.indexOf(self.review_stage_page) >= 0
                    else self.stage_two_page
                )
            previous_index = main_tabs.indexOf(previous_page)
            insert_at = previous_index + 1 if previous_index >= 0 else 1

            tab_index = main_tabs.insertTab(insert_at, page, title)
            main_tabs.tabBar().setTabData(tab_index, "workflow-stage")
            stage_key = (
                "stage_two" if page is self.review_stage_page
                else "stage_three" if page is self.status_page
                else "stage_one"
            )
            page.setProperty("workflowStageKey", stage_key)
            if page not in getattr(self, "main_stage_pages", []):
                self.main_stage_pages.append(page)
            main_window = self.parent()
            if main_window is not None:
                # Keep the main-window close handler aware of every dynamically
                # inserted stage so all stage tabs behave identically.
                if hasattr(main_window, "workflow_stage_pages"):
                    if page not in main_window.workflow_stage_pages:
                        main_window.workflow_stage_pages.append(page)
                if hasattr(main_window, "_install_tab_close_button"):
                    main_window._install_tab_close_button(tab_index)

        # The target page is already in the main QTabWidget; select it directly.
        if main_tabs.indexOf(page) >= 0:
            main_tabs.setCurrentWidget(page)
            page.show()
            page.setFocus()
            page.updateGeometry()
            main_tabs.update()
            QApplication.processEvents()

            # Every newly opened workflow stage starts at the top of the main page.
            main_window = self.parent()
            scroll_area = getattr(main_window, "main_scroll_area", None)
            if scroll_area is not None:
                scroll_area.verticalScrollBar().setValue(0)
                QApplication.processEvents()

    def open_review_final_window(self) -> None:
        """Show the review tab as soon as the user requests the next stage."""
        if self.review_stage_page is None:
            self.open_status_window()
            return
        self._show_workflow_stage(self.review_stage_page, "مرحله دوم")
        try:
            self.refresh()
            # Refreshing widgets must not steal the active tab from the user.
            self.main_tabs.setCurrentWidget(self.review_stage_page)
            QApplication.processEvents()
        except Exception as exc:
            QMessageBox.warning(
                self.review_stage_page,
                "به‌روزرسانی اطلاعات",
                "تب مرحله دوم باز شد، اما تازه‌سازی بعضی اطلاعات با خطا روبه‌رو شد. "
                f"جزئیات: {type(exc).__name__}: {exc}",
            )

    def _reset_status_page(self) -> None:
        """Return the final-stage UI to its untouched initial state."""
        self.submission_progress_table.hide()
        self._reset_submission_progress_table()
        self.final_run_button.setEnabled(True)
        self.final_run_button.setToolTip("")

    def open_status_window(self) -> None:
        """Open a clean final-stage page and display it immediately."""
        self._reset_status_page()
        self._show_workflow_stage(self.status_page, "مرحله سوم-اجرا")
        try:
            self.refresh()
            self.main_tabs.setCurrentWidget(self.status_page)
            QApplication.processEvents()
        except Exception as exc:
            QMessageBox.warning(
                self.status_page,
                "به‌روزرسانی اطلاعات",
                "تب مرحله سوم-اجرا باز شد، اما تازه‌سازی بعضی اطلاعات با خطا روبه‌رو شد. "
                f"جزئیات: {type(exc).__name__}: {exc}",
            )

    def start_new_program(self) -> None:
        """Return to the entry form and close all tabs for this workflow."""
        main_window = self.parent()
        if main_window is None or not hasattr(main_window, "start_new_program_from_workflow"):
            QMessageBox.warning(
                self.status_page, "ثبت برنامه جدید",
                "امکان بازگشت به فرم ثبت برنامه وجود ندارد.",
            )
            return
        main_window.start_new_program_from_workflow()

    def _reset_submission_progress_table(self) -> None:
        rows = [name for name, _key in self.submission_step_names] + ["تکمیل نهایی"]
        self.submission_progress_table.setRowCount(len(rows))
        for row, title in enumerate(rows):
            title_item = QTableWidgetItem(title)
            status_item = QTableWidgetItem("در انتظار")
            percent_item = QTableWidgetItem("۰٪")
            detail_item = QTableWidgetItem("هنوز اجرا نشده است")
            for item in (title_item, status_item, percent_item, detail_item):
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            status_item.setForeground(QColor("#8A6D3B"))
            percent_item.setForeground(QColor("#64748B"))
            self.submission_progress_table.setItem(row, 0, title_item)
            self.submission_progress_table.setItem(row, 1, status_item)
            self.submission_progress_table.setItem(row, 2, percent_item)
            self.submission_progress_table.setItem(row, 3, detail_item)

    def _set_submission_step_result(
        self, row: int, status: str, detail: str, percent: int = 0
    ) -> None:
        """Update one row using success/error/skipped/running states."""
        if not 0 <= row < self.submission_progress_table.rowCount():
            return
        status_item = self.submission_progress_table.item(row, 1)
        percent_item = self.submission_progress_table.item(row, 2)
        detail_item = self.submission_progress_table.item(row, 3)
        if status_item is None or percent_item is None or detail_item is None:
            return

        percent = max(0, min(100, int(percent)))
        styles = {
            "success": ("✓ ثبت شد", "#16803C", "#E8F7EE"),
            "error": ("✕ خطا", "#D32F2F", "#FDECEC"),
            "skipped": ("— صرف‌نظر شد", "#7C3AED", "#F1EAFE"),
            "running": ("● در حال ثبت", "#176B7A", "#E6F4F6"),
            "pending": ("در انتظار", "#8A6D3B", "#FFF7E6"),
        }
        label, foreground, background = styles.get(status, styles["pending"])
        status_item.setText(label)
        percent_item.setText(f"{percent}٪".translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")))
        detail_item.setText(detail)
        for item in (status_item, percent_item, detail_item):
            item.setForeground(QColor(foreground))
            item.setBackground(QColor(background))

    def run_agent(self) -> None:
        answer = QMessageBox.question(
            self.status_page,
            "تأیید نهایی",
            "پس از تأیید، ثبت پیش‌بینی و اجرا و سپس هفت مرحله آغاز می‌شود. ادامه می‌دهید؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return

        self.submission_progress_table.show()
        self._reset_submission_progress_table()
        self.submission_progress_bar.setValue(0)
        self.submission_progress_bar.setFormat("۰٪")
        self.submission_status_label.setText("وضعیت: فرایند ثبت در حال آماده‌سازی است.")

        preferences = self.store.get_step_preferences(self.program_id)
        # No section is marked successful unless the portal adapter verifies it.
        # The adapter handlers will be connected when the intranet pages are mapped.
        result = run_submission(handlers={}, enabled_sections=preferences)
        total_steps = len(result.results)
        processed = 0
        for row, step_result in enumerate(result.results):
            if step_result.status == "pending":
                continue
            processed += 1
            percent = round(processed * 100 / max(1, total_steps))
            self._set_submission_step_result(
                row, step_result.status, step_result.detail, percent
            )

        progress = round(processed * 100 / 9)
        self.submission_progress_bar.setValue(progress)
        self.submission_progress_bar.setFormat(
            f"{progress}٪".translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))
        )

        if result.success:
            self._set_submission_step_result(
                9, "success", "تمام مراحل با موفقیت در سامانه ثبت شدند.", 100
            )
            self.submission_status_label.setText("وضعیت: ثبت همه بخش‌ها با موفقیت پایان یافت.")
            QMessageBox.information(
                self.status_page, "ثبت نهایی موفق",
                "تمام بخش‌ها با موفقیت در سامانه ثبت شدند.",
            )
        else:
            failed = [item for item in result.results if item.status == "error"]
            failed_names = "، ".join(item.title for item in failed)
            self._set_submission_step_result(
                9, "error",
                f"ثبت نهایی کامل نشد. بخش ناموفق: {failed_names or 'نامشخص'}؛ "
                "جزئیات در جدول بالا درج شده است.",
                progress,
            )
            self.submission_status_label.setText(
                "وضعیت: ثبت کامل نشد؛ بخش‌های ناموفق در جدول مشخص شده‌اند."
            )
            QMessageBox.warning(
                self.status_page, "ثبت نهایی کامل نشد",
                "ثبت کامل انجام نشد. بخش ناموفق و علت آن در جدول نتیجه‌ها مشخص شده است. "
                "پس از رفع مشکل می‌توانید دوباره تلاش کنید.",
            )

    def _apply_step_preferences(self) -> None:
        """Hide disabled section editors and keep them out of the workflow."""
        boxes = {
            "organization": self.organization_box,
            "group": self.personnel_box,
            "review": self.review_box,
            "agreements": self.agreements_box,
            "commendations": self.commendations_box,
            "discipline": self.discipline_box,
        }
        for key, widget in boxes.items():
            enabled = bool(self.step_preferences.get(key, True))
            widget.setVisible(enabled)
        # Hide the combined row too when both personnel-action sections are unchecked.
        self.actions_row.setVisible(
            bool(self.step_preferences.get("commendations", True))
            or bool(self.step_preferences.get("discipline", True))
        )

    def _build_personnel_action_box(
        self, title: str, action_type: str, article_number: int
    ) -> QGroupBox:
        box = RightAlignedGroupBox(title)
        box.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        box.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout = QVBoxLayout()
        table = QTableWidget(0, 4)
        table.setHorizontalHeaderLabels(
            ["شماره پرسنلی", "ماده", "صادرکننده / تأییدکننده", "علت"]
        )
        table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        table.setAlternatingRowColors(True)
        table.setMinimumHeight(145)
        table.setMaximumHeight(190)
        table.horizontalHeader().setStretchLastSection(True)
        table.setColumnWidth(0, 105)
        table.setColumnWidth(1, 55)
        table.setColumnWidth(2, 115)
        table.setWordWrap(True)
        setattr(self, f"{action_type}_table", table)
        entry_row = QHBoxLayout()
        code_input = QLineEdit()
        code_input.setPlaceholderText("شماره پرسنلی (دقیقاً ۹ رقم)")
        code_input.setMinimumWidth(150)
        code_input.setMaximumWidth(220)
        setattr(self, f"{action_type}_code_input", code_input)
        article_label = "۱۱۳" if action_type == "commendation" else "۱۱۶"
        action_label = "ثبت تشویق" if action_type == "commendation" else "ثبت تنبیه"
        add_button = QPushButton(f"{action_label} — ماده {article_label}")
        add_button.setObjectName("primaryActionButton")
        add_button.setMinimumHeight(36)
        add_button.clicked.connect(
            lambda _checked=False, kind=action_type: self.add_personnel_action(kind)
        )
        entry_row.addWidget(code_input, 1)
        entry_row.addWidget(add_button)
        layout.addLayout(entry_row)
        layout.addWidget(QLabel("سوابق ثبت‌شده (امکان افزودن چند نفر):"))
        layout.addWidget(table)
        buttons = QHBoxLayout()
        edit_button = QPushButton("ویرایش مورد انتخاب‌شده")
        edit_button.clicked.connect(
            lambda _checked=False, kind=action_type: self.edit_personnel_action(kind)
        )
        delete_button = QPushButton("حذف مورد انتخاب‌شده")
        delete_button.clicked.connect(
            lambda _checked=False, kind=action_type: self.delete_personnel_action(kind)
        )
        buttons.addWidget(edit_button)
        buttons.addWidget(delete_button)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        box.setLayout(layout)
        return box

    def refresh_personnel_actions(self) -> None:
        for action_type in ("commendation", "discipline"):
            table = getattr(self, f"{action_type}_table")
            rows = self.store.list_personnel_actions(self.program_id, action_type)
            table.setRowCount(len(rows))
            for row_index, record in enumerate(rows):
                values = (
                    record["personnel_code"], record["article_number"],
                    record["issuer"], record["reason"],
                )
                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    if column == 0:
                        item.setData(Qt.ItemDataRole.UserRole, record["id"])
                    table.setItem(row_index, column, item)

    def add_personnel_action(self, action_type: str) -> None:
        article = 113 if action_type == "commendation" else 116
        action_title = "تشویق" if action_type == "commendation" else "تنبیه"
        code_input = getattr(self, f"{action_type}_code_input")
        code = code_input.text().strip()
        if not code:
            QMessageBox.information(self, "شماره پرسنلی", "ابتدا شماره پرسنلی ۹ رقمی را وارد کنید.")
            code_input.setFocus()
            return
        if not code.isascii() or not code.isdigit() or len(code) != 9:
            QMessageBox.warning(self, "شماره پرسنلی نامعتبر", "شماره پرسنلی باید دقیقاً ۹ رقم انگلیسی باشد.")
            return
        reason, accepted = QInputDialog.getMultiLineText(
            self, f"علت {action_title}", f"علت {action_title} بر اساس ماده {article}:"
        )
        if not accepted:
            return
        try:
            self.store.add_personnel_action(
                self.program_id, action_type, code, reason, "فرمانده"
            )
        except ValueError as exc:
            QMessageBox.warning(self, "ثبت ناموفق", str(exc))
            return
        code_input.clear()
        self.refresh_personnel_actions()

    def _selected_action_id(self, action_type: str) -> int | None:
        table = getattr(self, f"{action_type}_table")
        row = table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب مورد", "ابتدا یک مورد را انتخاب کنید.")
            return None
        item = table.item(row, 0)
        return int(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def edit_personnel_action(self, action_type: str) -> None:
        action_id = self._selected_action_id(action_type)
        if action_id is None:
            return
        table = getattr(self, f"{action_type}_table")
        row = table.currentRow()
        code, accepted = QInputDialog.getText(
            self, "ویرایش شماره پرسنلی", "شماره پرسنلی:",
            text=table.item(row, 0).text(),
        )
        if not accepted:
            return
        reason, accepted = QInputDialog.getMultiLineText(
            self, "ویرایش علت", "علت:", table.item(row, 3).text()
        )
        if not accepted:
            return
        try:
            self.store.update_personnel_action(
                action_id, code, reason, table.item(row, 2).text()
            )
        except ValueError as exc:
            QMessageBox.warning(self, "ویرایش ناموفق", str(exc))
            return
        self.refresh_personnel_actions()

    def delete_personnel_action(self, action_type: str) -> None:
        action_id = self._selected_action_id(action_type)
        if action_id is None:
            return
        answer = QMessageBox.question(
            self, "تأیید حذف", "این مورد از پرونده محلی حذف شود؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.store.delete_personnel_action(action_id)
            self.refresh_personnel_actions()

    def _save_organization_automatically(self, *_args) -> None:
        """Persist organization fields immediately when the user changes them."""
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
                + (str(self.supervision_days_input.value()) + " روز"
                   if self.supervision_days_input.value() > 0 else "ثبت نشده"),
            )
        except (ValueError, OSError) as exc:
            QMessageBox.warning(self, "ذخیره ناموفق", str(exc))
            return
        self.refresh()

    def choose_review_file(self) -> None:
        selected, _ = QFileDialog.getOpenFileName(
            self, "انتخاب فایل Word بازبینه", "", "Word Document (*.docx)"
        )
        if selected:
            self.review_file_input.setText(selected)

    def refresh_review_targets(self) -> None:
        targets = self.store.list_review_targets(self.program_id)
        self.review_targets_table.setRowCount(len(targets))
        for row_index, target in enumerate(targets):
            items = self.store.list_review_items(int(target["id"]))
            active = sum(1 for item in items if bool(item["enabled"]))
            values = (
                row_index + 1, target["target_code"], target["review_date"],
                len(items), active, len(items) - active,
            )
            for column, value in enumerate(values):
                cell = QTableWidgetItem(str(value))
                cell.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if column == 1:
                    cell.setData(Qt.ItemDataRole.UserRole, int(target["id"]))
                self.review_targets_table.setItem(row_index, column, cell)

    def add_review_target(self) -> None:
        code = self.review_target_code.text().strip()
        review_date = self.review_date_input.text().strip()
        selected_file = self.review_file_input.text().strip()
        if not code or not review_date or not selected_file:
            QMessageBox.warning(
                self, "اطلاعات ناقص",
                "کد/شماره بازبینه، تاریخ بازبینه و فایل Word را تکمیل کنید.",
            )
            return
        source = Path(selected_file)
        if not source.is_file() or source.suffix.lower() != ".docx":
            QMessageBox.warning(self, "فایل نامعتبر", "فایل انتخاب‌شده باید یک فایل معتبر Word با پسوند .docx باشد.")
            return
        try:
            imported = extract_review_items(source)
            if not imported:
                raise ValueError("هیچ بندی از جدول Word شناسایی نشد.")
            target_id = self.store.add_review_target(
                self.program_id, code, review_date,
            )
            digest = sha256_file(source)
            target_dir = (
                self.store.database_path.parent / "Programs" / str(self.program_id)
                / "ReviewTargets" / str(target_id)
            )
            stored = target_dir / f"{digest[:16]}_{source.name}"
            copy_report_file(source, stored, expected_sha256=digest)
            self.store.set_review_target_source(target_id, str(stored))
            self.store.replace_review_items(target_id, imported)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "ثبت بازبینه ناموفق", str(exc))
            return
        self.review_target_code.clear()
        self.review_date_input.clear()
        self.review_file_input.clear()
        self.refresh_review_targets()
        for row in range(self.review_targets_table.rowCount()):
            cell = self.review_targets_table.item(row, 1)
            if cell and cell.data(Qt.ItemDataRole.UserRole) == target_id:
                self.review_targets_table.selectRow(row)
                break
        self._refresh_submission_overview()
        QMessageBox.information(
            self, "بازبینه ثبت شد",
            f"بازبینه با {len(imported)} بند خوانده و در پرونده محلی ذخیره شد.",
        )

    def open_review_target(self, row: int, _column: int = 0) -> None:
        cell = self.review_targets_table.item(row, 1)
        target_id = cell.data(Qt.ItemDataRole.UserRole) if cell else None
        if target_id is None:
            return
        dialog = ReviewTargetDialog(self.store, int(target_id), self)
        decorate_window(dialog)
        dialog.exec()
        self.refresh_review_targets()
        self._refresh_submission_overview()

    def import_agreements_from_docx(self) -> None:
        saved_files = self.store.list_source_files(self.program_id, "agreement")
        file_path = saved_files[-1]["stored_path"] if saved_files else ""
        if not file_path:
            file_path, _ = QFileDialog.getOpenFileName(
                self, "انتخاب فایل توافقات Word", "",
                "Word Document (*.docx)",
            )
        if not file_path:
            return
        try:
            descriptions = extract_agreement_descriptions(file_path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "استخراج ناموفق", str(exc))
            return
        preview = "\n".join(
            f"{index}. {description}"
            for index, description in enumerate(descriptions, start=1)
        )
        preview_dialog = QDialog(self)
        preview_dialog.setWindowTitle("پیش‌نمایش و تأیید توافقات")
        preview_dialog.resize(760, 560)
        preview_layout = QVBoxLayout(preview_dialog)
        preview_notice = QLabel(
            f"{len(descriptions)} شرح توافق شناسایی شد. فقط ستون «شرح توافق» خوانده شده است؛ "
            "ستون‌های یگان اجراکننده و مهلت اجرا نادیده گرفته شده‌اند. "
            "برای ثبت موارد، دکمه تأیید را انتخاب کنید."
        )
        preview_notice.setWordWrap(True)
        preview_content = QTextEdit()
        preview_content.setReadOnly(True)
        preview_content.setPlainText(preview)
        preview_buttons = QHBoxLayout()
        confirm_import = QPushButton("تأیید و ثبت همه موارد")
        cancel_import = QPushButton("انصراف")
        confirm_import.clicked.connect(preview_dialog.accept)
        cancel_import.clicked.connect(preview_dialog.reject)
        preview_buttons.addWidget(confirm_import)
        preview_buttons.addWidget(cancel_import)
        preview_buttons.addStretch(1)
        preview_layout.addWidget(preview_notice)
        preview_layout.addWidget(preview_content)
        preview_layout.addLayout(preview_buttons)
        if preview_dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            count = self.store.add_agreements(self.program_id, descriptions)
        except ValueError as exc:
            QMessageBox.warning(self, "ثبت توافق‌ها ناموفق", str(exc))
            return
        self.refresh_agreements()
        QMessageBox.information(
            self, "ثبت انجام شد",
            f"{count} شرح توافق در پرونده محلی ذخیره شد. نیاز به پیگیری برای همه موارد فعلاً «ندارد» است.",
        )

    def _load_initial_agreements(self) -> None:
        """Import agreement descriptions once unless the user cleared this stage."""
        if self.store.list_agreements(self.program_id):
            return
        steps = {row["step_key"]: row for row in self.store.list_steps(self.program_id)}
        agreement_step = steps.get("agreements")
        if agreement_step and agreement_step["details"] == "__VISITAGENT_STAGE_CLEARED__":
            return
        saved_files = self.store.list_source_files(self.program_id, "agreement")
        if not saved_files:
            return
        file_path = saved_files[-1]["stored_path"]
        if not file_path or not Path(file_path).is_file():
            return
        try:
            descriptions = extract_agreement_descriptions(file_path)
            if descriptions:
                self.store.add_agreements(self.program_id, descriptions)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "خواندن فایل توافقات", str(exc))

    def refresh_agreements(self) -> None:
        rows = self.store.list_agreements(self.program_id)
        self.agreements_table.setRowCount(len(rows))
        for index, agreement in enumerate(rows):
            agreement_id = int(agreement["id"])
            description = QLineEdit(str(agreement["description"]))
            description.setPlaceholderText("متن توافق")
            description.editingFinished.connect(
                lambda aid=agreement_id, field=description: self._save_agreement_row(aid, field, None)
            )
            follow_up = QComboBox()
            follow_up.addItems(["ندارد", "دارد"])
            follow_up.setCurrentIndex(1 if agreement["follow_up"] else 0)
            follow_up.currentIndexChanged.connect(
                lambda _index, aid=agreement_id, field=description, status=follow_up:
                    self._save_agreement_row(aid, field, status)
            )
            delete_button = QPushButton("حذف")
            delete_button.setObjectName("dangerActionButton")
            delete_button.setFixedWidth(64)
            delete_button.clicked.connect(
                lambda _checked=False, aid=agreement_id: self.delete_agreement_by_id(aid)
            )
            self.agreements_table.setCellWidget(index, 0, description)
            self.agreements_table.setCellWidget(index, 1, follow_up)
            self.agreements_table.setCellWidget(index, 2, delete_button)
            self.agreements_table.setRowHeight(index, 42)

    def _save_agreement_row(self, agreement_id: int, description_field, status_combo) -> None:
        current_rows = {
            int(row["id"]): row for row in self.store.list_agreements(self.program_id)
        }
        existing = current_rows.get(agreement_id)
        if existing is None:
            return
        description = description_field.text().strip()
        follow_up = (
            bool(status_combo.currentIndex())
            if status_combo is not None else bool(existing["follow_up"])
        )
        try:
            self.store.update_agreement(agreement_id, description, follow_up)
        except ValueError as exc:
            QMessageBox.warning(self, "ذخیره توافق ناموفق", str(exc))
            description_field.setText(existing["description"])
            return

    def delete_agreement_by_id(self, agreement_id: int) -> None:
        answer = QMessageBox.question(
            self, "تأیید حذف", "این توافق از پرونده حذف شود؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.store.delete_agreement(agreement_id)
            self.refresh_agreements()

    def selected_agreement_id(self) -> int | None:
        row = self.agreements_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب توافق", "ابتدا یک توافق را انتخاب کنید.")
            return None
        item = self.agreements_table.item(row, 0)
        return int(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def edit_agreement(self) -> None:
        agreement_id = self.selected_agreement_id()
        if agreement_id is None:
            return
        row = self.agreements_table.currentRow()
        current_description = self.agreements_table.item(row, 0).text()
        current_follow_up = self.agreements_table.item(row, 1).text() == "دارد"
        description, accepted = QInputDialog.getMultiLineText(
            self, "ویرایش توافق", "شرح توافق:", current_description
        )
        if not accepted:
            return
        choice = QMessageBox.question(
            self, "نیاز به پیگیری",
            "آیا این توافق نیاز به پیگیری دارد؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No if not current_follow_up else QMessageBox.StandardButton.Yes,
        )
        follow_up = choice == QMessageBox.StandardButton.Yes
        try:
            self.store.update_agreement(agreement_id, description, follow_up)
        except ValueError as exc:
            QMessageBox.warning(self, "ویرایش توافق ناموفق", str(exc))
            return
        self.refresh_agreements()

    def delete_agreement(self) -> None:
        agreement_id = self.selected_agreement_id()
        if agreement_id is None:
            return
        answer = QMessageBox.question(
            self, "تأیید حذف", "این توافق از پرونده حذف شود؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.store.delete_agreement(agreement_id)
            self.refresh_agreements()

    def refresh_report_files(self) -> None:
        rows = self.store.list_source_files(self.program_id, "report")
        self.report_table.setRowCount(len(rows))
        for index, record in enumerate(rows):
            values = (
                record["original_name"],
                Path(record["original_name"]).suffix.lower(),
                record["stored_path"],
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if column == 0:
                    item.setData(Qt.ItemDataRole.UserRole, record["id"])
                self.report_table.setItem(index, column, item)

    def delete_report_file(self) -> None:
        row = self.report_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب فایل", "ابتدا یک فایل گزارش را انتخاب کنید.")
            return
        item = self.report_table.item(row, 0)
        if item is None:
            return
        file_id = int(item.data(Qt.ItemDataRole.UserRole))
        records = self.store.list_source_files(self.program_id, "report")
        record = next((entry for entry in records if entry["id"] == file_id), None)
        if record is None:
                return
        answer = QMessageBox.question(
            self, "تأیید حذف", "فایل گزارش از پرونده محلی حذف شود؟",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            stored_path = Path(record["stored_path"]).resolve()
            report_root = (
                self.store.database_path.parent / "Programs" / str(self.program_id) / "Reports"
            ).resolve()
            if stored_path.is_relative_to(report_root) and stored_path.is_file():
                stored_path.unlink()
            self.store.delete_source_file(file_id)
        except OSError as exc:
            QMessageBox.warning(self, "حذف ناموفق", str(exc))
            return
        self.refresh_report_files()

    def _sync_saved_step_progress(self) -> None:
        """Reflect locally saved section data in the final status table."""
        preferences = self.store.get_step_preferences(self.program_id)

        def mark_saved(step_key: str, details: str) -> None:
            if preferences.get(step_key, True):
                self.store.update_step(self.program_id, step_key, "completed", details)

        organization = self.store.get_organization(self.program_id)
        if organization is not None:
            mark_saved(
                "organization",
                "اطلاعات سازماندهی در پرونده محلی ذخیره شد؛ سفر: "
                f'{organization["travel_mode"]}، مدت نظارت: '
                f'{organization["supervision_days"]} روز، مسافت: '
                f'{organization["distance_km"] if organization["distance_km"] is not None else "ثبت نشده"} کیلومتر. '
                "ثبت در سامانه اداره هنوز انجام نشده است.",
            )

        group_members = self.store.list_personnel(self.program_id, "group")
        if group_members:
            mark_saved(
                "group",
                f"{len(group_members)} عضو گروه در پرونده محلی ذخیره شده است؛ "
                "ثبت در سامانه اداره هنوز انجام نشده است.",
            )

        agreements = self.store.list_agreements(self.program_id)
        if agreements:
            mark_saved(
                "agreements",
                f"{len(agreements)} شرح توافق در پرونده محلی ذخیره شده است؛ "
                "ثبت در سامانه اداره هنوز انجام نشده است.",
            )

        for action_type, step_key, title in (
            ("commendation", "commendations", "تشویق"),
            ("discipline", "discipline", "تنبیه"),
        ):
            actions = self.store.list_personnel_actions(self.program_id, action_type)
            if actions:
                mark_saved(
                    step_key,
                    f"{len(actions)} مورد {title} در پرونده محلی ذخیره شده است؛ "
                    "ثبت در سامانه اداره هنوز انجام نشده است.",
                )

        review_targets = self.store.list_review_targets(self.program_id)
        if review_targets and preferences.get("review", True):
            target_summaries = []
            total_items = 0
            total_enabled = 0
            all_targets_complete = True
            for target in review_targets:
                items = self.store.list_review_items(int(target["id"]))
                enabled_count = sum(1 for item in items if bool(item["enabled"]))
                total_items += len(items)
                total_enabled += enabled_count
                all_targets_complete = all_targets_complete and len(items) >= 5
                target_summaries.append(
                    f'«{target["target_code"]}»: {len(items)} بند'
                    f' ({enabled_count} فعال)'
                )
            review_details = (
                f"{len(review_targets)} بازبینه و {total_items} بند ذخیره شد؛ "
                + "؛ ".join(target_summaries)
                + "؛ ثبت در سامانه اداره هنوز انجام نشده است."
            )
            if all_targets_complete:
                mark_saved("review", review_details)
            else:
                self.store.update_step(
                    self.program_id, "review", "in_progress",
                    review_details + " برای تکمیل، هر بازبینه باید حداقل پنج بند داشته باشد.",
                )

        report_files = self.store.list_source_files(self.program_id, "report")
        if report_files and preferences.get("report", True):
            self.store.update_step(
                self.program_id, "report", "pending",
                f'فایل اصلی گزارش «{report_files[-1]["original_name"]}» در پرونده محلی نگهداری می‌شود؛ '
                "پس از ثبت و تأیید در سامانه اداره وضعیت تکمیل خواهد شد.",
            )

    def _refresh_submission_overview(self) -> None:
        """Show a concise, live summary of the locally prepared data per section."""
        preferences = self.store.get_step_preferences(self.program_id)
        summaries = {
            "prediction": "اطلاعات پایه برنامه برای ثبت آماده است.",
            "execution": "اجرای برنامه پس از ثبت موفق پیش‌بینی انجام می‌شود.",
            "organization": "اطلاعات سازماندهی ثبت نشده است.",
            "group": "عضوی برای گروه ثبت نشده است.",
            "review": "بند بازبینه‌ای ثبت نشده است.",
            "agreements": "بند توافقی ثبت نشده است.",
            "commendations": "مورد تشویقی ثبت نشده است.",
            "discipline": "مورد تنبیهی ثبت نشده است.",
            "report": "فایل گزارش انتخاب نشده است.",
        }

        organization = self.store.get_organization(self.program_id)
        if organization is not None:
            distance = organization["distance_km"]
            summaries["organization"] = (
                f'سفر {organization["travel_mode"]}؛ '
                f'{organization["supervision_days"]} روز نظارت؛ '
                f'{distance if distance is not None else "مسافت ثبت نشده"} کیلومتر'
            )

        members = self.store.list_personnel(self.program_id, "group")
        if members:
            summaries["group"] = f"{len(members)} عضو گروه ثبت شده است."

        agreements = self.store.list_agreements(self.program_id)
        if agreements:
            summaries["agreements"] = f"{len(agreements)} بند توافق ثبت شده است."

        for action_type, key, label in (
            ("commendation", "commendations", "تشویق"),
            ("discipline", "discipline", "تنبیه"),
        ):
            actions = self.store.list_personnel_actions(self.program_id, action_type)
            if actions:
                summaries[key] = f"{len(actions)} نفر/مورد {label} ثبت شده است."

        targets = self.store.list_review_targets(self.program_id)
        if targets:
            total_items = 0
            total_enabled = 0
            target_details = []
            for target in targets:
                items = self.store.list_review_items(int(target["id"]))
                enabled = sum(1 for item in items if bool(item["enabled"]))
                total_items += len(items)
                total_enabled += enabled
                target_details.append(f'{target["target_code"]}: {len(items)} بند')
            summaries["review"] = (
                f"{len(targets)} بازبینه؛ {total_items} بند در مجموع، "
                f"{total_enabled} بند فعال؛ " + "، ".join(target_details)
            )

        reports = self.store.list_source_files(self.program_id, "report")
        if reports:
            summaries["report"] = f'فایل گزارش «{reports[-1]["original_name"]}» انتخاب و ذخیره شده است.'

        for row, (_title, key) in enumerate(self.submission_step_names):
            detail_item = self.submission_overview_table.item(row, 2)
            if detail_item is None:
                continue
            if not preferences.get(key, True):
                detail_item.setText("این بخش برای این برنامه غیرفعال شده است.")
            else:
                detail_item.setText(summaries.get(key, "اطلاعاتی ثبت نشده است."))
            detail_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignAbsolute
                | Qt.AlignmentFlag.AlignVCenter
            )

    def refresh(self) -> None:
        self._sync_saved_step_progress()
        self._refresh_submission_overview()
        self.refresh_review_targets()
        self.refresh_agreements()
        self.refresh_personnel_actions()
        people = self.store.list_personnel(self.program_id, "group")
        self.group_members_table.setRowCount(len(people))
        for row_index, personnel_code in enumerate(people):
            self.group_members_table.setItem(
                row_index, 0, QTableWidgetItem(str(personnel_code))
            )

    def add_group_member(self) -> None:
        code = self.group_code_input.text().strip()
        if not code:
            QMessageBox.information(self, "شماره پرسنلی", "ابتدا شماره پرسنلی را وارد کنید.")
            self.group_code_input.setFocus()
            return
        try:
            added = self.store.add_personnel(self.program_id, code, "group")
        except ValueError as exc:
            QMessageBox.warning(self, "شماره نامعتبر", str(exc))
            return
        if not added:
            QMessageBox.information(self, "عضو تکراری", "این شماره پرسنلی قبلاً به گروه اضافه شده است.")
            return
        self.group_code_input.clear()
        self.refresh()

    def delete_group_member(self) -> None:
        row = self.group_members_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "انتخاب عضو", "ابتدا عضو موردنظر را از جدول انتخاب کنید.")
            return
        item = self.group_members_table.item(row, 0)
        if item is None:
            return
        code = item.text()
        confirm = QMessageBox.question(
            self, "حذف عضو گروه",
            f"عضو با شماره پرسنلی {code} از گروه حذف شود؟",
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return
        self.store.delete_personnel(self.program_id, code, "group")
        self.refresh()


def main() -> int:
    app = QApplication(sys.argv)
    apply_application_theme(app)
    window = MainWindow()
    decorate_window(window)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
