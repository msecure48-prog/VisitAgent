"""Colorful, polished Persian-first theme for VisitAgent."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QMainWindow, QPushButton, QStyle, QTabWidget

STYLE = """
QMainWindow, QDialog, QWidget { background:#F2F6FC; color:#24324A; }
QLabel { background:transparent; color:#34445D; padding:3px; font-size:10pt; }
QLabel#appTitle {
 color:white; font-size:11pt; font-weight:800; padding:10px 12px;
 border:1px solid #3475D8; border-radius:12px;
 background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #1746A2,stop:0.52 #2563EB,stop:1 #0E9F9A);
}
QTabWidget::pane {
 background:#FFFFFF; border:1px solid #DCE5F0; border-radius:16px;
 padding:12px; top:-1px;
}
QTabWidget::tab-bar { left:8px; }
QTabBar {
 background:transparent; qproperty-drawBase:0;
}
QTabBar::tab {
 background:#E8EEF8; color:#52627A; border:1px solid #D9E3F1;
 border-bottom:3px solid transparent; border-radius:11px;
 padding:10px 18px; margin:4px 4px 8px; min-width:112px;
 min-height:22px; font-weight:750;
}
QTabBar::tab:hover {
 background:#DCEAFE; color:#1D4ED8; border-color:#B8D0F5;
}
QTabBar::tab:selected {
 color:white;
 background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #2563EB,stop:1 #0E9F9A);
 border:1px solid #2563EB; border-bottom:3px solid #0E7490;
}
QTabBar::close-button {
 subcontrol-position:right; subcontrol-origin:padding;
 width:17px; height:17px; margin-left:7px; border-radius:8px;
 background:rgba(100,116,139,35);
}
QTabBar::close-button:hover {
 background:#FEE2E2; border:1px solid #FCA5A5;
}
QTabBar::close-button:pressed { background:#FECACA; }
QTabBar::tab:selected QTabBar::close-button {
 background:rgba(255,255,255,48);
}
QTabBar::tab:selected QTabBar::close-button:hover {
 background:#FFFFFF; border:1px solid #FFFFFF;
}
QGroupBox {
 background:#FFFFFF; border:1px solid #DCE5F0; border-radius:15px;
 margin-top:16px; padding:18px 14px 14px; font-size:11pt; font-weight:750; color:#1E3A8A;
}
QGroupBox::title {
 subcontrol-origin:margin; subcontrol-position:top right; right:16px;
 padding:2px 10px; background:#EAF1FF; color:#1D4ED8; border-radius:7px;
}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox,QDateEdit,QTextEdit,QPlainTextEdit {
 background:#FFFFFF; color:#1F2D43; border:1.5px solid #CBD7E7; border-radius:10px;
 padding:9px 11px; min-height:22px; selection-background-color:#2563EB; selection-color:white;
}
QLineEdit:hover,QComboBox:hover,QSpinBox:hover,QDoubleSpinBox:hover,QTextEdit:hover { border-color:#7EA8F4; }
QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus,QTextEdit:focus {
 border:2px solid #3B82F6; background:#FFFFFF;
}
QComboBox::drop-down { border:0; width:30px; }
QComboBox QAbstractItemView {
 background:white; color:#24324A; border:1px solid #CBD7E7; selection-background-color:#DBEAFE;
 selection-color:#1D4ED8; padding:5px;
}
QPushButton {
 background:#2563EB; color:white; border:0; border-radius:8px;
 padding:6px 11px; min-height:16px; font-size:9pt; font-weight:700;
}
QPushButton:hover { background:#1D4ED8; }
QPushButton:pressed { background:#1E40AF; }
QPushButton:disabled { background:#D8E0EB; color:#8794A8; }
QPushButton[variant="success"] { background:#16A36A; }
QPushButton[variant="success"]:hover { background:#128457; }
QPushButton[variant="purple"] { background:#7C3AED; }
QPushButton[variant="purple"]:hover { background:#6D28D9; }
QPushButton[variant="cyan"] { background:#0891B2; }
QPushButton[variant="cyan"]:hover { background:#0E7490; }
QPushButton[variant="warning"] { background:#EA8A17; }
QPushButton[variant="warning"]:hover { background:#C76D0C; }
QPushButton[variant="danger"] { background:#DC4B55; }
QPushButton[variant="danger"]:hover { background:#BE3542; }
QCheckBox {
 spacing:7px; color:#34445D; font-weight:650;
 padding:5px 6px; min-height:28px;
}
QCheckBox#workflowStepCheck {
 background:#F5F8FF; border:1px solid #D5E1F2; border-radius:7px;
 padding:3px 6px; min-height:17px; font-size:9pt;
}
QCheckBox#workflowStepCheck::indicator {
 width:16px; height:16px; min-width:16px; min-height:16px;
}
QCheckBox#workflowStepCheck:hover {
 background:#EAF1FF; border-color:#8CB2F2;
}
QCheckBox::indicator {
 width:22px; height:22px; min-width:22px; min-height:22px;
 border:2px solid #8296B1; border-radius:6px; background:#FFFFFF;
}
QCheckBox::indicator:hover { border:2px solid #2563EB; background:#EFF6FF; }
QCheckBox::indicator:checked {
 background:#16A36A; border:2px solid #128457;
}
QCheckBox:disabled { color:#9AA8BA; }
QDialog#jalaliCalendarDialog {
 background:#F4F8FF; border:1px solid #B9D0F4; border-radius:14px;
}
QLabel#calendarTitle {
 color:#1D4ED8; background:#E7F0FF; border-radius:9px;
 padding:8px; font-size:11pt; font-weight:800;
}
QCalendarWidget {
 background:#FFFFFF; border:1px solid #D7E4F5; border-radius:10px;
}
QCalendarWidget QToolButton {
 color:white; background:#2563EB; border:0; border-radius:6px;
 padding:5px; margin:3px; font-weight:700;
}
QCalendarWidget QToolButton:hover { background:#0E9F9A; }
QCalendarWidget QMenu {
 background:white; color:#24324A; border:1px solid #CBD7E7;
}
QCalendarWidget QSpinBox {
 color:#1E40AF; background:#EFF6FF; border:1px solid #CBD7E7;
 border-radius:5px; padding:3px;
}
QCalendarWidget QAbstractItemView {
 color:#26364F; background:white; selection-background-color:#2563EB;
 selection-color:white; outline:0; font-size:10pt;
}
QPushButton#calendarTodayButton { background:#0891B2; }
QPushButton#calendarTodayButton:hover { background:#0E7490; }
QPushButton#calendarConfirmButton { background:#16A36A; }
QPushButton#calendarConfirmButton:hover { background:#128457; }
QPushButton#calendarCancelButton { background:#E5EAF2; color:#475569; }
QPushButton#calendarCancelButton:hover { background:#D6DFEC; }
QScrollArea { background:transparent; border:0; }
QScrollArea > QWidget > QWidget { background:transparent; }
QTableWidget,QTableView {
 background:#FFFFFF; alternate-background-color:#F5F8FD; color:#26364F;
 border:1px solid #DCE5F0; border-radius:12px; gridline-color:#E8EEF6;
 selection-background-color:#DBEAFE; selection-color:#1E40AF; padding:5px;
}
QHeaderView::section {
 background:#EAF1FF; color:#1E40AF; border:0; border-bottom:2px solid #BFD4FA;
 padding:10px 7px; font-weight:800;
}
QTableWidget::item { padding:7px; border-bottom:1px solid #EDF1F7; }
QScrollBar:vertical { background:#E9EFF7; width:11px; margin:4px 2px; border-radius:5px; }
QScrollBar::handle:vertical { background:#A9BCD7; min-height:28px; border-radius:5px; }
QToolTip { background:#172554; color:white; border:1px solid #3B82F6; border-radius:6px; padding:6px 9px; }
"""

def apply_application_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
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
