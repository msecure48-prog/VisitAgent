"""Colorful, polished Persian-first theme for VisitAgent."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QStyle, QTabWidget

STYLE = """
/* VisitAgent — modern Fluent-inspired light interface */
QMainWindow, QDialog, QWidget {
    background: #F4F7FB;
    color: #17243A;
    font-size: 10pt;
}
QLabel { background: transparent; color: #34445D; padding: 2px; }
QLabel#appTitle {
    color: #FFFFFF;
    font-size: 15pt;
    font-weight: 800;
    padding: 15px 20px;
    border: 1px solid #1B477A;
    border-radius: 16px;
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
        stop:0 #142B4A, stop:0.55 #1E527A, stop:1 #087E83);
}
QTabWidget::pane {
    background: #FFFFFF;
    border: 1px solid #E1E8F0;
    border-radius: 16px;
    padding: 14px;
    top: -1px;
}
QTabWidget::tab-bar { left: 8px; }
QTabBar { background: transparent; qproperty-drawBase: 0; }
QTabBar::tab {
    background: #EAF0F6;
    color: #53647A;
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 10px 17px;
    margin: 4px 4px 9px;
    min-width: 82px;
    min-height: 23px;
    font-weight: 700;
}
QTabBar::tab:hover {
    background: #DCEAF3;
    color: #145B70;
}
QTabBar::tab:selected {
    color: #FFFFFF;
    background: #155E75;
    border: 1px solid #155E75;
}
QPushButton#tabCloseButton {
    background: #EEF2F7; color: #64748B;
    border: 1px solid #D9E1EA; border-radius: 8px;
    padding: 0; min-width: 16px; max-width: 16px;
    min-height: 16px; max-height: 16px; font-size: 13pt;
}
QPushButton#tabCloseButton:hover { background: #FEE4E2; color: #B42318; border-color: #F3B4AE; }
QGroupBox {
    background: #FFFFFF;
    border: 1px solid #DFE7EF;
    border-radius: 14px;
    margin-top: 18px;
    padding: 20px 14px 14px;
    color: #183B56;
    font-size: 10.5pt;
    font-weight: 750;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top right;
    right: 15px;
    padding: 3px 11px;
    background: #E7F2F4;
    color: #126477;
    border-radius: 7px;
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit,
QTextEdit, QPlainTextEdit {
    background: #FFFFFF;
    color: #17243A;
    border: 1px solid #CDD8E4;
    border-radius: 9px;
    padding: 9px 11px;
    min-height: 22px;
    selection-background-color: #167D8D;
    selection-color: #FFFFFF;
}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover,
QDateEdit:hover, QTextEdit:hover, QPlainTextEdit:hover { border-color: #83AAB7; }
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QDateEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 2px solid #168092;
    background: #FCFEFF;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled,
QDoubleSpinBox:disabled, QTextEdit:disabled {
    background: #F0F3F6; color: #8996A7; border-color: #E2E7ED;
}
QComboBox::drop-down { border: 0; width: 30px; }
QComboBox QAbstractItemView {
    background: #FFFFFF; color: #17243A; border: 1px solid #D6E0E9;
    selection-background-color: #DCEFF1; selection-color: #124D5A;
    padding: 5px; outline: 0;
}
QPushButton {
    background: #176B7A;
    color: #FFFFFF;
    border: 1px solid #176B7A;
    border-radius: 9px;
    padding: 9px 15px;
    min-height: 19px;
    font-size: 9.5pt;
    font-weight: 700;
}
QPushButton:hover { background: #125968; border-color: #125968; }
QPushButton:pressed { background: #0D4652; border-color: #0D4652; padding-top: 10px; }
QPushButton:disabled { background: #E4E9EF; color: #98A3B1; border-color: #E4E9EF; }
QPushButton[variant="primary"] { background: #176B7A; border-color: #176B7A; }
QPushButton[variant="success"] { background: #18845B; border-color: #18845B; }
QPushButton[variant="success"]:hover { background: #116B49; }
QPushButton[variant="purple"] { background: #6653A6; border-color: #6653A6; }
QPushButton[variant="purple"]:hover { background: #51418A; }
QPushButton[variant="cyan"] { background: #287FA0; border-color: #287FA0; }
QPushButton[variant="cyan"]:hover { background: #206783; }
QPushButton[variant="warning"] { background: #B97822; border-color: #B97822; }
QPushButton[variant="warning"]:hover { background: #965D16; }
QPushButton[variant="danger"] { background: #C4474D; border-color: #C4474D; }
QPushButton[variant="danger"]:hover { background: #A7353B; }
QCheckBox {
    spacing: 8px; color: #34445D; font-weight: 650;
    padding: 5px 6px; min-height: 27px;
}
QCheckBox#workflowStepCheck {
    background: #F4F8FA; border: 1px solid #E0E8EE;
    border-radius: 8px; padding: 4px 8px; min-height: 18px;
}
QCheckBox#workflowStepCheck::indicator {
    width: 17px; height: 17px; min-width: 17px; min-height: 17px;
}
QCheckBox#workflowStepCheck:hover { background: #EAF3F5; border-color: #9BBCC4; }
QCheckBox#reviewDisableCheck { background: transparent; padding: 2px; spacing: 0; }
QCheckBox#reviewDisableCheck::indicator {
    width: 21px; height: 21px; min-width: 21px; min-height: 21px;
    border: 2px solid #91A0B1; border-radius: 6px; background: #FFFFFF;
}
QCheckBox#reviewDisableCheck::indicator:hover { border-color: #C4474D; background: #FFF1F1; }
QCheckBox#reviewDisableCheck::indicator:checked { background: #C93642; border: 2px solid #A9232E; }
QCheckBox::indicator {
    width: 20px; height: 20px; min-width: 20px; min-height: 20px;
    border: 1.7px solid #91A0B1; border-radius: 6px; background: #FFFFFF;
}
QCheckBox::indicator:hover { border: 2px solid #176B7A; background: #EAF5F6; }
QCheckBox::indicator:checked { background: #18845B; border: 2px solid #116B49; }
QCheckBox:disabled { color: #9AA5B2; }
QTableWidget, QTableView {
    background: #FFFFFF; alternate-background-color: #F6F9FC;
    color: #26364A; border: 1px solid #DFE7EF;
    border-radius: 12px; gridline-color: #EAF0F5;
    selection-background-color: #DDEEF0; selection-color: #124D5A;
    padding: 5px; outline: 0;
}
QHeaderView::section {
    background: #EAF1F5; color: #24485C;
    border: 0; border-bottom: 2px solid #BDD1D9;
    padding: 11px 8px; font-weight: 800;
}
QTableWidget::item { padding: 8px; border-bottom: 1px solid #EDF1F5; }
QTableWidget::item:hover { background: #F0F7F8; }
QScrollArea { background: transparent; border: 0; }
QScrollArea > QWidget > QWidget { background: transparent; }
QScrollBar:vertical {
    background: #EDF2F6; width: 20px; margin: 3px;
    border: 0; border-radius: 6px;
}
QScrollBar::handle:vertical {
    background: #B8C9D2; min-height: 38px; border-radius: 6px;
}
QScrollBar::handle:vertical:hover { background: #829FAB; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0; border: 0; background: transparent;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QDialog#jalaliCalendarDialog {
    background: #F5F8FA; border: 1px solid #D6E1E8; border-radius: 14px;
}
QLabel#calendarTitle {
    color: #155E75; background: #E5F0F2; border-radius: 9px;
    padding: 9px; font-size: 11pt; font-weight: 800;
}
QCalendarWidget { background: #FFFFFF; border: 1px solid #DFE7EF; border-radius: 10px; }
QCalendarWidget QToolButton {
    color: #FFFFFF; background: #176B7A; border: 0;
    border-radius: 7px; padding: 6px; margin: 3px; font-weight: 700;
}
QCalendarWidget QToolButton:hover { background: #125968; }
QCalendarWidget QMenu { background: #FFFFFF; color: #17243A; border: 1px solid #D6E0E9; }
QCalendarWidget QSpinBox {
    color: #155E75; background: #F0F6F7; border: 1px solid #D2E0E4;
    border-radius: 6px; padding: 3px;
}
QCalendarWidget QAbstractItemView {
    color: #26364A; background: #FFFFFF; selection-background-color: #176B7A;
    selection-color: #FFFFFF; outline: 0; font-size: 10pt;
}
QPushButton#calendarTodayButton { background: #287FA0; border-color: #287FA0; }
QPushButton#calendarConfirmButton { background: #18845B; border-color: #18845B; }
QPushButton#calendarCancelButton { background: #E8EDF2; color: #435267; border-color: #DCE4EB; }
QToolTip {
    background: #172B3A; color: #FFFFFF; border: 1px solid #3C6675;
    border-radius: 6px; padding: 7px 10px;
}
"""

def apply_application_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    palette = app.palette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#F4F7FB"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#17243A"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#F6F9FC"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#17243A"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#176B7A"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#176B7A"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(palette)
    available = set(QFontDatabase().families())
    family = next((name for name in ("Vazirmatn", "Vazir", "Segoe UI", "Tahoma") if name in available), "Arial")
    font = QFont(family, 10)
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    app.setFont(font)
    app.setStyleSheet(STYLE)

def _variant(label: str) -> str:
    if any(word in label for word in ("حذف", "پاک‌کردن")): return "danger"
    if any(word in label for word in ("ذخیره", "ثبت", "افزودن")): return "success"
    if any(word in label for word in ("استخراج", "ویرایش", "خروجی", "چاپ")): return "purple"
    if any(word in label for word in ("بروزرسانی", "به‌روزرسانی", "جست‌وجو", "اعمال فیلتر")): return "cyan"
    if any(word in label for word in ("لغو", "بازگشت")): return "warning"
    return "primary"

def decorate_window(window: QMainWindow) -> None:
    style = window.style()
    rules = (
        (("ذخیره", "ثبت"), QStyle.StandardPixmap.SP_DialogSaveButton),
        (("حذف", "پاک‌کردن"), QStyle.StandardPixmap.SP_TrashIcon),
        (("افزودن", "انتخاب", "بازکردن"), QStyle.StandardPixmap.SP_DialogOpenButton),
        (("بروزرسانی", "به‌روزرسانی"), QStyle.StandardPixmap.SP_BrowserReload),
        (("استخراج", "فایل", "گزارش"), QStyle.StandardPixmap.SP_FileIcon),
        (("ویرایش",), QStyle.StandardPixmap.SP_FileDialogDetailedView),
        (("چاپ",), QStyle.StandardPixmap.SP_DialogHelpButton),
        (("جست‌وجو", "فیلتر"), QStyle.StandardPixmap.SP_FileDialogDetailedView),
    )
    for button in window.findChildren(QPushButton):
        label = button.text()
        button.setProperty("variant", _variant(label))
        for words, icon_kind in rules:
            if any(word in label for word in words):
                button.setIcon(style.standardIcon(icon_kind))
                break
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.style().unpolish(button)
        button.style().polish(button)
    for tabs in window.findChildren(QTabWidget):
        for index in range(tabs.count()):
            title = tabs.tabText(index)
            icon_kind = QStyle.StandardPixmap.SP_DialogSaveButton if "ثبت" in title else QStyle.StandardPixmap.SP_FileDialogListView
            if "گزارش" in title:
                icon_kind = QStyle.StandardPixmap.SP_FileDialogDetailedView
            tabs.setTabIcon(index, style.standardIcon(icon_kind))
