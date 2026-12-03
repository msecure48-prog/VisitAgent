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
 background:#FFFFFF; border:1px solid #DCE5F0; border-radius:14px;
 padding:10px; top:-1px;
}
QTabWidget::tab-bar { left:5px; }
QTabBar { background:transparent; qproperty-drawBase:0; }
QTabBar::tab {
 background:#F0F4FA; color:#52627A; border:1px solid #DCE5F0;
 border-radius:9px; padding:7px 12px; margin:3px 3px 7px;
 min-width:72px; min-height:20px; font-weight:700;
}
QTabBar::tab:hover {
 background:#E4EEFF; color:#1D4ED8; border-color:#B8D0F5;
}
QTabBar::tab:selected {
 color:#FFFFFF;
 background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #2458C6,stop:1 #087F8C);
 border:1px solid #1D65B8;
}
QPushButton#tabCloseButton {
 background:rgba(100,116,139,22); color:#64748B;
 border:1px solid rgba(148,163,184,55); border-radius:10px;
 padding:0; min-width:14px; max-width:14px; min-height:14px; max-height:14px;
 font-size:14pt; font-weight:500;
}
QPushButton#tabCloseButton:hover {
 background:#FEE2E2; color:#C62828; border:1px solid #FCA5A5;
}
QPushButton#tabCloseButton:pressed {
 background:#FECACA; color:#991B1B; border:1px solid #F87171;
}
QGroupBox {
 background:#FFFFFF; border:1px solid #DCE5F0; border-radius:15px;
 margin-top:16px; padding:18px 14px 14px; font-size:11pt; font-weight:750; color:#1E3A8A;
}
QGroupBox::title {
 subcontrol-origin:margin; subcontrol-position:top right; right:16px;
 text-align:right;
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
QCheckBox#reviewDisableCheck {
 background:transparent; padding:2px; spacing:0;
}
QCheckBox#reviewDisableCheck::indicator {
 width:21px; height:21px; min-width:21px; min-height:21px;
 border:2px solid #8296B1; border-radius:6px; background:#FFFFFF;
}
QCheckBox#reviewDisableCheck::indicator:hover {
 border:2px solid #D62839; background:#FFF1F2;
}
QCheckBox#reviewDisableCheck::indicator:checked {
 background:#D62839; border:2px solid #A4161A;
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
QScrollBar:vertical {
 background:#E3ECF8; width:20px; margin:3px 3px; border:1px solid #C5D6EB;
 border-radius:8px;
}
QScrollBar::handle:vertical {
 background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
  stop:0 #8FAED4, stop:0.28 #D8E9FF, stop:0.52 #AFCDF1, stop:0.78 #DCEBFF, stop:1 #86A9D2);
 min-height:42px; border:1px solid #7398C4; border-radius:7px;
}
QScrollBar::handle:vertical:hover {
 background:qlineargradient(x1:0,y1:0,x2:1,y2:0,
  stop:0 #6F9BD0, stop:0.3 #EAF4FF, stop:0.55 #C4DFFF, stop:0.8 #EAF4FF, stop:1 #6F9BD0);
 border:1px solid #3978C5;
}
QScrollBar::handle:vertical:pressed {
 background:#6D9BD0; border:1px solid #245FA8;
}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {
 height:0; border:0; background:transparent;
}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical { background:transparent; }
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
