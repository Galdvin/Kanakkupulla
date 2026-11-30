"""
Fintech Date Picker Component:
Provides an interactive, modern date picker that opens a sleek dark-themed calendar
when clicking anywhere on the field or on the calendar icon, eliminating clumsy text editing.
"""
from typing import Optional
from datetime import date
from PySide6.QtWidgets import QDateEdit, QCalendarWidget, QWidget
from PySide6.QtCore import Qt, QDate, QPoint, QEvent
from PySide6.QtGui import QAction

CALENDAR_STYLE = """
QCalendarWidget {
    background-color: #0b1120;
    border: 1px solid #334155;
    border-radius: 10px;
}
QCalendarWidget QWidget#qt_calendar_navigationbar {
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #1a2538, stop:1 #0f172a);
    border-bottom: 1px solid #1e293b;
    min-height: 40px;
}
QCalendarWidget QToolButton {
    color: #f8fafc;
    background-color: transparent;
    border: none;
    border-radius: 6px;
    font-weight: 700;
    font-size: 13px;
    padding: 6px 10px;
    margin: 2px 4px;
}
QCalendarWidget QToolButton:hover {
    background-color: #1e293b;
    color: #14b8a6;
}
QCalendarWidget QToolButton#qt_calendar_prevmonth {
    qproperty-icon: none;
    qproperty-text: "◀";
}
QCalendarWidget QToolButton#qt_calendar_nextmonth {
    qproperty-icon: none;
    qproperty-text: "▶";
}
QCalendarWidget QMenu {
    background-color: #0f172a;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px;
}
QCalendarWidget QMenu::item:selected {
    background-color: #14b8a6;
    color: #090d16;
}
QCalendarWidget QSpinBox {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 4px;
    padding: 2px 6px;
    font-size: 13px;
    font-weight: 700;
}
QCalendarWidget QTableView {
    background-color: #0b1120;
    alternate-background-color: #0b1120;
    color: #f8fafc;
    selection-background-color: #14b8a6;
    selection-color: #090d16;
    font-size: 12px;
    outline: none;
    border: none;
}
QCalendarWidget QTableView:item:hover {
    background-color: #1e293b;
    border-radius: 4px;
    color: #ffffff;
}
QCalendarWidget QTableView:item:selected {
    background-color: #14b8a6;
    color: #090d16;
    font-weight: 800;
    border-radius: 4px;
}
QCalendarWidget QHeaderView::section {
    background-color: #0f172a;
    color: #94a3b8;
    font-size: 11px;
    font-weight: 700;
    border: none;
    padding: 6px 2px;
}
"""


class FintechDatePicker(QDateEdit):
    def __init__(self, initial_date: Optional[QDate] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setCalendarPopup(True)
        self.setDisplayFormat("dd-MM-yyyy")
        if initial_date:
            self.setDate(initial_date)
        else:
            self.setDate(QDate.currentDate())
        self.setFixedHeight(38)

        self.setStyleSheet("""
            QDateEdit {
                background-color: #111827;
                border: 1px solid #334155;
                border-radius: 6px;
                padding-left: 12px;
                padding-right: 32px;
                color: #f8fafc;
                font-size: 13px;
                font-weight: 600;
            }
            QDateEdit:focus {
                border: 1px solid #14b8a6;
                background-color: #0d1322;
            }
            QDateEdit::drop-down {
                subcontrol-origin: padding;
                subcontrol-position: top right;
                width: 32px;
                border-left: 1px solid #334155;
                background-color: #0f172a;
                border-top-right-radius: 6px;
                border-bottom-right-radius: 6px;
            }
            QDateEdit::drop-down:hover {
                background-color: #1e293b;
            }
        """)

        # Add calendar icon action into lineEdit
        self.cal_action = QAction("📅", self)
        self.cal_action.setToolTip("Click to pick date from calendar")
        self.cal_action.triggered.connect(self.show_calendar_popup)
        if self.lineEdit():
            self.lineEdit().addAction(self.cal_action, self.lineEdit().ActionPosition.TrailingPosition)
            self.lineEdit().installEventFilter(self)

        # Style the popup calendar
        cal = self.calendarWidget()
        if cal:
            cal.setStyleSheet(CALENDAR_STYLE)

    def eventFilter(self, obj, event):
        if obj == self.lineEdit() and event.type() == QEvent.MouseButtonPress:
            self.show_calendar_popup()
            return True
        return super().eventFilter(obj, event)

    def show_calendar_popup(self):
        cal = self.calendarWidget()
        if cal and cal.parentWidget():
            cal.setSelectedDate(self.date())
            pos = self.mapToGlobal(QPoint(0, self.height() + 2))
            cal.parentWidget().move(pos)
            cal.parentWidget().show()
