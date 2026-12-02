"""
Fintech Date Picker Component:
Provides an interactive, modern date picker that opens a sleek dark-themed calendar
popup when clicking anywhere on the field or on its calendar icon button.
"""
from typing import Optional
from PySide6.QtWidgets import (
    QDateEdit, QCalendarWidget, QWidget, QFrame, QVBoxLayout, QHBoxLayout,
    QToolButton, QPushButton, QLabel, QGridLayout, QStackedWidget
)
from PySide6.QtCore import Qt, QDate, QPoint, QEvent, QSize
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QPen, QTextCharFormat

CALENDAR_WIDGET_STYLE = """
QCalendarWidget QTableView {
    background-color: #0b1120;
    alternate-background-color: #0b1120;
    color: #f8fafc;
    selection-background-color: #14b8a6;
    selection-color: #090d16;
    font-size: 13px;
    font-weight: 600;
    outline: none;
    border: none;
    gridline-color: transparent;
}
QCalendarWidget QTableView::item {
    padding: 4px;
    border-radius: 6px;
}
QCalendarWidget QTableView::item:hover {
    background-color: #1e293b;
    color: #ffffff;
}
QCalendarWidget QTableView::item:selected {
    background-color: #14b8a6;
    color: #090d16;
    font-weight: 800;
}
QCalendarWidget QHeaderView::section {
    background-color: #0f172a;
    color: #94a3b8;
    font-size: 11px;
    font-weight: 700;
    border: none;
    padding: 6px 0px;
}
"""


def _create_calendar_icon(color_hex: str = "#14b8a6") -> QIcon:
    """Draws a crisp 16x16 vector calendar icon with QPainter."""
    pm = QPixmap(18, 18)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)

    pen = QPen(QColor(color_hex))
    pen.setWidthF(1.6)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)

    # Outer calendar frame
    p.drawRoundedRect(2, 4, 14, 12, 2.5, 2.5)
    # Top rings
    p.drawLine(6, 2, 6, 5)
    p.drawLine(12, 2, 12, 5)
    # Header divider line
    p.drawLine(2, 8, 16, 8)
    # Date dots inside calendar
    p.setBrush(QColor(color_hex))
    p.setPen(Qt.NoPen)
    for x in (5, 8, 11):
        p.drawRect(x, 10, 2, 2)
        p.drawRect(x, 13, 2, 2)
    p.end()
    return QIcon(pm)


class _FintechCalendarPopup(QFrame):
    """Frameless dark-themed popup container housing month/year navigation & full date grid."""
    def __init__(self, picker: "FintechDatePicker"):
        super().__init__(picker, Qt.Popup | Qt.FramelessWindowHint)
        self.picker = picker
        self.setObjectName("FintechCalendarPopup")
        self.setFixedSize(336, 340)
        self.setStyleSheet("""
            QFrame#FintechCalendarPopup {
                background-color: #0b1120;
                border: 1px solid #334155;
                border-radius: 12px;
            }
            QFrame#FintechCalendarPopup QLabel {
                background-color: transparent;
                border: none;
                padding: 0px;
            }
        """)

        self._view_mode = "days"  # "days" or "months"
        self._display_year = picker.date().year()
        self._display_month = picker.date().month()

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        # 1. Navigation Header: [«] [‹]  [December 2027 ▾]  [›] [»]
        nav_bar = QFrame()
        nav_bar.setObjectName("calendarNavBar")
        nav_bar.setFixedHeight(40)
        nav_bar.setStyleSheet("""
            QFrame#calendarNavBar {
                background-color: #0f172a;
                border: 1px solid #1e293b;
                border-radius: 8px;
            }
        """)
        nav_lay = QHBoxLayout(nav_bar)
        nav_lay.setContentsMargins(8, 6, 8, 6)
        nav_lay.setSpacing(4)

        nav_btn_style = """
            QPushButton {
                background-color: transparent;
                color: #94a3b8;
                border: none;
                border-radius: 6px;
                font-size: 14px;
                font-weight: 700;
                padding: 0px;
                margin: 0px;
                min-width: 28px;
                max-width: 28px;
                min-height: 28px;
                max-height: 28px;
            }
            QPushButton:hover {
                background-color: #1e293b;
                color: #14b8a6;
            }
        """

        self.prev_year_btn = QPushButton("«")
        self.prev_year_btn.setFixedSize(28, 28)
        self.prev_year_btn.setToolTip("Previous Year")
        self.prev_year_btn.setCursor(Qt.PointingHandCursor)
        self.prev_year_btn.setStyleSheet(nav_btn_style)
        self.prev_year_btn.clicked.connect(lambda: self._shift_year(-1))

        self.prev_month_btn = QPushButton("‹")
        self.prev_month_btn.setFixedSize(28, 28)
        self.prev_month_btn.setToolTip("Previous Month")
        self.prev_month_btn.setCursor(Qt.PointingHandCursor)
        self.prev_month_btn.setStyleSheet(nav_btn_style)
        self.prev_month_btn.clicked.connect(lambda: self._shift_month(-1))

        self.title_btn = QPushButton()
        self.title_btn.setFixedHeight(28)
        self.title_btn.setMinimumWidth(145)
        self.title_btn.setCursor(Qt.PointingHandCursor)
        self.title_btn.setToolTip("Click to choose month")
        self.title_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: #f8fafc;
                border: none;
                border-radius: 6px;
                font-size: 13px;
                font-weight: 700;
                padding: 0px 10px;
                margin: 0px;
                min-height: 0px;
            }
            QPushButton:hover {
                background-color: #1e293b;
                color: #2dd4bf;
            }
        """)
        self.title_btn.clicked.connect(self._toggle_month_grid)

        self.next_month_btn = QPushButton("›")
        self.next_month_btn.setFixedSize(28, 28)
        self.next_month_btn.setToolTip("Next Month")
        self.next_month_btn.setCursor(Qt.PointingHandCursor)
        self.next_month_btn.setStyleSheet(nav_btn_style)
        self.next_month_btn.clicked.connect(lambda: self._shift_month(1))

        self.next_year_btn = QPushButton("»")
        self.next_year_btn.setFixedSize(28, 28)
        self.next_year_btn.setToolTip("Next Year")
        self.next_year_btn.setCursor(Qt.PointingHandCursor)
        self.next_year_btn.setStyleSheet(nav_btn_style)
        self.next_year_btn.clicked.connect(lambda: self._shift_year(1))

        nav_lay.addWidget(self.prev_year_btn)
        nav_lay.addWidget(self.prev_month_btn)
        nav_lay.addWidget(self.title_btn, stretch=1)
        nav_lay.addWidget(self.next_month_btn)
        nav_lay.addWidget(self.next_year_btn)
        root.addWidget(nav_bar)

        # 2. Stacked Views: Page 0 = Days Calendar Grid, Page 1 = Quick 12-Month Grid
        self.stack = QStackedWidget()

        self.cal = QCalendarWidget()
        self.cal.setNavigationBarVisible(False)
        self.cal.setVerticalHeaderFormat(QCalendarWidget.NoVerticalHeader)
        self.cal.setHorizontalHeaderFormat(QCalendarWidget.ShortDayNames)
        self.cal.setGridVisible(False)
        self.cal.setFirstDayOfWeek(Qt.Monday)
        self.cal.setStyleSheet(CALENDAR_WIDGET_STYLE)

        # Clean weekday & weekend colors
        wknd_fmt = QTextCharFormat()
        wknd_fmt.setForeground(QColor("#fb7185"))
        self.cal.setWeekdayTextFormat(Qt.Saturday, wknd_fmt)
        self.cal.setWeekdayTextFormat(Qt.Sunday, wknd_fmt)

        wkday_fmt = QTextCharFormat()
        wkday_fmt.setForeground(QColor("#e2e8f0"))
        for day in (Qt.Monday, Qt.Tuesday, Qt.Wednesday, Qt.Thursday, Qt.Friday):
            self.cal.setWeekdayTextFormat(day, wkday_fmt)

        self.cal.clicked.connect(self._on_date_clicked)
        self.cal.currentPageChanged.connect(self._on_page_changed)
        self.stack.addWidget(self.cal)

        # Month quick-picker page (3x4 grid inside same popup — no nested popup bug!)
        month_page = QWidget()
        month_page.setStyleSheet("background-color: transparent;")
        m_grid = QGridLayout(month_page)
        m_grid.setContentsMargins(4, 8, 4, 8)
        m_grid.setSpacing(8)
        self._month_btns = []
        month_names = [
            "Jan", "Feb", "Mar", "Apr",
            "May", "Jun", "Jul", "Aug",
            "Sep", "Oct", "Nov", "Dec"
        ]
        for idx, m_name in enumerate(month_names):
            btn = QPushButton(m_name)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFixedHeight(44)
            btn.clicked.connect(lambda _, m=idx + 1: self._select_month(m))
            m_grid.addWidget(btn, idx // 4, idx % 4)
            self._month_btns.append(btn)
        self.stack.addWidget(month_page)

        root.addWidget(self.stack, stretch=1)

        # 3. Footer Quick Actions ("Today" button + selected indicator)
        footer = QHBoxLayout()
        footer.setContentsMargins(2, 0, 2, 0)

        today_btn = QPushButton("Today")
        today_btn.setCursor(Qt.PointingHandCursor)
        today_btn.setFixedHeight(28)
        today_btn.setStyleSheet("""
            QPushButton {
                background-color: rgba(20, 184, 166, 0.15);
                color: #2dd4bf;
                border: 1px solid rgba(20, 184, 166, 0.35);
                border-radius: 6px;
                padding: 0px 12px;
                margin: 0px;
                min-height: 0px;
                font-size: 11px;
                font-weight: 700;
            }
            QPushButton:hover {
                background-color: #14b8a6;
                color: #090d16;
            }
        """)
        today_btn.clicked.connect(self._pick_today)
        footer.addWidget(today_btn)
        footer.addStretch()

        self.footer_lbl = QLabel()
        self.footer_lbl.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        footer.addWidget(self.footer_lbl)
        root.addLayout(footer)

    def sync_to_date(self, qdate: QDate):
        if not qdate.isValid():
            qdate = QDate.currentDate()
        self._view_mode = "days"
        self.stack.setCurrentIndex(0)
        self._display_year = qdate.year()
        self._display_month = qdate.month()
        self.cal.setSelectedDate(qdate)
        self.cal.setCurrentPage(self._display_year, self._display_month)
        self._update_header()
        self.footer_lbl.setText(f"Selected: {qdate.toString('dd-MM-yyyy')}")

    def _update_header(self):
        d = QDate(self._display_year, self._display_month, 1)
        if self._view_mode == "days":
            self.title_btn.setText(f"{d.toString('MMMM yyyy')} ▾")
        else:
            self.title_btn.setText(f"{self._display_year} ▴")
        for idx, btn in enumerate(self._month_btns, start=1):
            is_curr = (idx == self._display_month)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background-color: {'#14b8a6' if is_curr else '#111827'};
                    color: {'#090d16' if is_curr else '#e2e8f0'};
                    border: 1px solid {'#2dd4bf' if is_curr else '#1e293b'};
                    border-radius: 8px;
                    padding: 0px;
                    margin: 0px;
                    min-height: 0px;
                    font-size: 12px;
                    font-weight: 700;
                }}
                QPushButton:hover {{
                    background-color: {'#2dd4bf' if is_curr else '#1e293b'};
                    border-color: #14b8a6;
                }}
            """)

    def _toggle_month_grid(self):
        self._view_mode = "months" if self._view_mode == "days" else "days"
        self.stack.setCurrentIndex(1 if self._view_mode == "months" else 0)
        self._update_header()

    def _select_month(self, month: int):
        self._display_month = month
        self._view_mode = "days"
        self.stack.setCurrentIndex(0)
        self.cal.setCurrentPage(self._display_year, self._display_month)
        self._update_header()

    def _shift_month(self, delta: int):
        d = QDate(self._display_year, self._display_month, 1).addMonths(delta)
        self._display_year = d.year()
        self._display_month = d.month()
        self.cal.setCurrentPage(self._display_year, self._display_month)
        self._update_header()

    def _shift_year(self, delta: int):
        new_year = max(1900, min(2100, self._display_year + delta))
        self._display_year = new_year
        self.cal.setCurrentPage(self._display_year, self._display_month)
        self._update_header()

    def _on_page_changed(self, year: int, month: int):
        self._display_year = year
        self._display_month = month
        self._update_header()

    def _on_date_clicked(self, qdate: QDate):
        self.picker.setDate(qdate)
        self.close()

    def _pick_today(self):
        self.picker.setDate(QDate.currentDate())
        self.close()


class FintechDatePicker(QDateEdit):
    def __init__(self, initial_date: Optional[QDate] = None, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setObjectName("FintechDatePicker")
        self.setCalendarPopup(False)
        self.setDisplayFormat("dd-MM-yyyy")
        if initial_date and initial_date.isValid():
            self.setDate(initial_date)
        else:
            self.setDate(QDate.currentDate())
        self.setFixedHeight(38)
        self.setCursor(Qt.PointingHandCursor)

        self.setStyleSheet("""
            QDateEdit#FintechDatePicker {
                background-color: #111827;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 0px 38px 0px 12px;
                color: #f8fafc;
                font-size: 13px;
                font-weight: 600;
            }
            QDateEdit#FintechDatePicker:hover {
                border: 1px solid #475569;
            }
            QDateEdit#FintechDatePicker:focus {
                border: 1px solid #14b8a6;
                background-color: #0d1322;
            }
            QDateEdit#FintechDatePicker::up-button,
            QDateEdit#FintechDatePicker::down-button {
                width: 0px;
                height: 0px;
                border: none;
                background: transparent;
            }
            QDateEdit#FintechDatePicker QLineEdit {
                background-color: transparent;
                border: none;
                border-radius: 0px;
                padding: 0px;
                margin: 0px;
                min-height: 0px;
                color: #f8fafc;
                font-size: 13px;
                font-weight: 600;
            }
        """)

        # Real vector calendar button anchored inside the right side of the field
        self._cal_btn = QToolButton(self)
        self._cal_btn.setIcon(_create_calendar_icon("#14b8a6"))
        self._cal_btn.setIconSize(QSize(16, 16))
        self._cal_btn.setCursor(Qt.PointingHandCursor)
        self._cal_btn.setToolTip("Open Calendar")
        self._cal_btn.setStyleSheet("""
            QToolButton {
                background-color: #0f172a;
                border: none;
                border-left: 1px solid #334155;
                border-top-right-radius: 7px;
                border-bottom-right-radius: 7px;
            }
            QToolButton:hover {
                background-color: #1e293b;
            }
        """)
        self._cal_btn.clicked.connect(self.show_calendar_popup)

        if self.lineEdit():
            self.lineEdit().setCursor(Qt.PointingHandCursor)
            self.lineEdit().installEventFilter(self)

        self._popup: Optional[_FintechCalendarPopup] = None

    def _ensure_popup(self) -> _FintechCalendarPopup:
        if self._popup is None:
            self._popup = _FintechCalendarPopup(self)
        return self._popup

    def calendarWidget(self) -> QCalendarWidget:
        return self._ensure_popup().cal

    def resizeEvent(self, event):
        super().resizeEvent(event)
        btn_w = 34
        self._cal_btn.setGeometry(self.width() - btn_w - 1, 1, btn_w, self.height() - 2)
        if self.lineEdit():
            self.lineEdit().setGeometry(12, 4, max(40, self.width() - btn_w - 16), self.height() - 8)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.show_calendar_popup()
            event.accept()
            return
        super().mousePressEvent(event)

    def eventFilter(self, obj, event):
        if obj == self.lineEdit() and event.type() == QEvent.MouseButtonPress:
            self.show_calendar_popup()
            return True
        return super().eventFilter(obj, event)

    def show_calendar_popup(self):
        popup = self._ensure_popup()
        popup.sync_to_date(self.date())

        # Position below field, clamped inside screen bounds so nothing clips off-screen
        pos = self.mapToGlobal(QPoint(0, self.height() + 4))
        screen = self.screen()
        if screen:
            avail = screen.availableGeometry()
            if pos.x() + popup.width() > avail.right():
                pos.setX(max(avail.left(), avail.right() - popup.width()))
            if pos.y() + popup.height() > avail.bottom():
                above_y = self.mapToGlobal(QPoint(0, -popup.height() - 4)).y()
                if above_y >= avail.top():
                    pos.setY(above_y)
                else:
                    pos.setY(max(avail.top(), avail.bottom() - popup.height()))
        popup.move(pos)
        popup.show()
        popup.raise_()
