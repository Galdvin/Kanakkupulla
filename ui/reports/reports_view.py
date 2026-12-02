"""
Financial Reports & Analytics View:
Displays executive summaries, category-wise breakdowns, and family member attribution.
Exports professional PDF statements and multi-tab Excel workbooks.
"""
from typing import Optional
from pathlib import Path
from datetime import date
import calendar
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QFrame, QMessageBox, QFileDialog, QSplitter
)
from PySide6.QtCore import Qt, QDate
from PySide6.QtGui import QColor
from reports.reporting_service import ReportingService
from core.events import AppEvents
from core.family_service import FamilyService
from ui.table_helper import configure_fintech_table, REPORTS_CAT_WIDTHS, REPORTS_MEMBER_WIDTHS
from ui.widgets.datepicker import FintechDatePicker

FILTER_COMBO_STYLE = """
QComboBox {
    background-color: #0f172a;
    color: #f8fafc;
    padding: 0px 10px;
    border-radius: 6px;
    border: 1px solid #334155;
    font-size: 12px;
    font-weight: 600;
}
QComboBox:focus { border: 1px solid #14b8a6; }
QComboBox::drop-down { border: none; width: 22px; }
QComboBox QAbstractItemView {
    background-color: #0f172a;
    color: #f8fafc;
    selection-background-color: #14b8a6;
    selection-color: #090d16;
    border: 1px solid #334155;
}
"""


class ReportsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 18, 20, 18)
        self.layout.setSpacing(12)

        # 1. Header Bar
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_lbl = QLabel("Reports & Financial Analytics")
        title_lbl.setStyleSheet("font-size: 20px; font-weight: 700; color: #f8fafc;")
        sub_lbl = QLabel("Generate day-wise, month-wise, and category reports. Export publication-quality PDF and Excel files.")
        sub_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        title_box.addWidget(title_lbl)
        title_box.addWidget(sub_lbl)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Export Buttons
        pdf_btn = QPushButton("📄 Export PDF Statement")
        pdf_btn.setFixedHeight(36)
        pdf_btn.setCursor(Qt.PointingHandCursor)
        pdf_btn.setStyleSheet("""
            QPushButton {
                background-color: #f43f5e; color: white; font-weight: 700;
                padding: 0 16px; border-radius: 6px; font-size: 12px; border: none;
            }
            QPushButton:hover { background-color: #e11d48; }
        """)
        pdf_btn.clicked.connect(self.export_pdf)
        header_layout.addWidget(pdf_btn)

        excel_btn = QPushButton("📊 Export Excel Workbook")
        excel_btn.setFixedHeight(36)
        excel_btn.setCursor(Qt.PointingHandCursor)
        excel_btn.setStyleSheet("""
            QPushButton {
                background-color: #0f766e; color: white; font-weight: 700;
                padding: 0 16px; border-radius: 6px; font-size: 12px; border: none;
            }
            QPushButton:hover { background-color: #0d9488; }
        """)
        excel_btn.clicked.connect(self.export_excel)
        header_layout.addWidget(excel_btn)

        self.layout.addLayout(header_layout)

        # 2. Filter Bar Frame (ID-scoped so padding never squeezes dates or inner labels)
        filter_frame = QFrame()
        filter_frame.setObjectName("reportsFilterBar")
        filter_frame.setStyleSheet("""
            QFrame#reportsFilterBar {
                background-color: #111827;
                border-radius: 8px;
                border: 1px solid #1e293b;
            }
            QFrame#reportsFilterBar QLabel {
                border: none;
                padding: 0px;
                background: transparent;
                color: #94a3b8;
                font-size: 12px;
                font-weight: 600;
            }
        """)
        filter_lay = QHBoxLayout(filter_frame)
        filter_lay.setContentsMargins(14, 10, 14, 10)
        filter_lay.setSpacing(10)

        # Period preset selector
        filter_lay.addWidget(QLabel("Period:"))
        self.period_combo = QComboBox()
        self.period_combo.setFixedHeight(38)
        self.period_combo.setMinimumWidth(115)
        self.period_combo.addItems(["This Month", "Last Month", "This Quarter", "This Year", "All Time", "Custom"])
        self.period_combo.currentIndexChanged.connect(self.on_period_changed)
        self.period_combo.setStyleSheet(FILTER_COMBO_STYLE)
        filter_lay.addWidget(self.period_combo)

        # Dates (wide enough for full dd-MM-yyyy + calendar icon!)
        filter_lay.addWidget(QLabel("From:"))
        today = date.today()
        self.start_date_edit = FintechDatePicker(QDate(today.year, today.month, 1))
        self.start_date_edit.setMinimumWidth(150)
        filter_lay.addWidget(self.start_date_edit)

        filter_lay.addWidget(QLabel("To:"))
        self.end_date_edit = FintechDatePicker(QDate(today.year, today.month, today.day))
        self.end_date_edit.setMinimumWidth(150)
        filter_lay.addWidget(self.end_date_edit)

        # Member filter
        filter_lay.addWidget(QLabel("Member:"))
        self.member_combo = QComboBox()
        self.member_combo.setFixedHeight(38)
        self.member_combo.setMinimumWidth(135)
        self.member_combo.setStyleSheet(FILTER_COMBO_STYLE)
        self.reload_member_combo()
        filter_lay.addWidget(self.member_combo)

        filter_lay.addStretch()

        apply_btn = QPushButton("Apply Filter")
        apply_btn.setFixedHeight(38)
        apply_btn.setCursor(Qt.PointingHandCursor)
        apply_btn.setStyleSheet("""
            QPushButton {
                background-color: #0284c7; color: white; font-weight: 700;
                padding: 0 16px; border-radius: 6px; border: none; font-size: 12px;
            }
            QPushButton:hover { background-color: #0369a1; }
        """)
        apply_btn.clicked.connect(self.load_data)
        filter_lay.addWidget(apply_btn)

        self.layout.addWidget(filter_frame)

        # 3. KPI Summary Cards Bar
        self.kpi_layout = QHBoxLayout()
        self.kpi_layout.setSpacing(12)
        self.layout.addLayout(self.kpi_layout)

        # 4. Splitter: Left Category Breakdown, Right Member Attribution
        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)
        splitter.setStyleSheet("QSplitter::handle { background-color: transparent; }")

        # Category Table Box (ID-scoped so borders/padding NEVER crush QTableWidget headers!)
        cat_box = QFrame()
        cat_box.setObjectName("catBox")
        cat_box.setStyleSheet("""
            QFrame#catBox {
                background-color: #111827;
                border-radius: 8px;
                border: 1px solid #1e293b;
            }
        """)
        cat_lay = QVBoxLayout(cat_box)
        cat_lay.setContentsMargins(14, 12, 14, 14)
        cat_lay.setSpacing(10)
        cat_title = QLabel("Category-Wise Expense Distribution")
        cat_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #38bdf8; border: none; padding: 0; background: transparent;")
        cat_lay.addWidget(cat_title)

        self.cat_table = QTableWidget()
        self.cat_table.setColumnCount(4)
        self.cat_table.setHorizontalHeaderLabels(["Category", "Count", "Total (₹)", "Share"])
        self.cat_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.cat_table.setEditTriggers(QTableWidget.NoEditTriggers)
        configure_fintech_table(self.cat_table, stretch_col=0, col_widths=REPORTS_CAT_WIDTHS, min_col_width=60)
        cat_lay.addWidget(self.cat_table)
        splitter.addWidget(cat_box)

        # Member Table Box (ID-scoped)
        member_box = QFrame()
        member_box.setObjectName("memberBox")
        member_box.setStyleSheet("""
            QFrame#memberBox {
                background-color: #111827;
                border-radius: 8px;
                border: 1px solid #1e293b;
            }
        """)
        mem_lay = QVBoxLayout(member_box)
        mem_lay.setContentsMargins(14, 12, 14, 14)
        mem_lay.setSpacing(10)
        mem_title = QLabel("Family Member Attribution (Payer vs Beneficiary)")
        mem_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #10b981; border: none; padding: 0; background: transparent;")
        mem_lay.addWidget(mem_title)

        self.member_table = QTableWidget()
        self.member_table.setColumnCount(5)
        self.member_table.setHorizontalHeaderLabels(["Member", "Role", "Paid (₹)", "Benefited (₹)", "Net (₹)"])
        self.member_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.member_table.setEditTriggers(QTableWidget.NoEditTriggers)
        configure_fintech_table(self.member_table, stretch_col=0, col_widths=REPORTS_MEMBER_WIDTHS, min_col_width=65)
        mem_lay.addWidget(self.member_table)
        splitter.addWidget(member_box)

        # Give 5-column Member table slightly more width than 4-column Category table
        splitter.setStretchFactor(0, 43)
        splitter.setStretchFactor(1, 57)
        splitter.setSizes([430, 570])
        self.layout.addWidget(splitter, stretch=1)

        self.load_data()
        AppEvents.transactions_changed.connect(self.load_data)
        AppEvents.accounts_changed.connect(self.load_data)
        AppEvents.members_changed.connect(self.on_members_changed)
        AppEvents.data_changed.connect(self.load_data)

    def reload_member_combo(self):
        curr_id = self.member_combo.currentData() if hasattr(self, "member_combo") else None
        self.member_combo.blockSignals(True)
        self.member_combo.clear()
        self.member_combo.addItem("All Family", None)
        for m in FamilyService.get_all_members():
            self.member_combo.addItem(f"👤 {m.name}", m.id)
        idx = self.member_combo.findData(curr_id)
        if idx >= 0:
            self.member_combo.setCurrentIndex(idx)
        self.member_combo.blockSignals(False)

    def on_members_changed(self):
        self.reload_member_combo()
        self.load_data()

    def refresh(self):
        self.reload_member_combo()
        self.load_data()

    def on_period_changed(self):
        choice = self.period_combo.currentText()
        today = date.today()
        if choice == "This Month":
            self.start_date_edit.setDate(QDate(today.year, today.month, 1))
            self.end_date_edit.setDate(QDate(today.year, today.month, today.day))
        elif choice == "Last Month":
            prev_m = 12 if today.month == 1 else today.month - 1
            prev_y = today.year - 1 if today.month == 1 else today.year
            _, last_d = calendar.monthrange(prev_y, prev_m)
            self.start_date_edit.setDate(QDate(prev_y, prev_m, 1))
            self.end_date_edit.setDate(QDate(prev_y, prev_m, last_d))
        elif choice == "This Quarter":
            q_start_month = ((today.month - 1) // 3) * 3 + 1
            self.start_date_edit.setDate(QDate(today.year, q_start_month, 1))
            self.end_date_edit.setDate(QDate(today.year, today.month, today.day))
        elif choice == "This Year":
            self.start_date_edit.setDate(QDate(today.year, 1, 1))
            self.end_date_edit.setDate(QDate(today.year, today.month, today.day))
        elif choice == "All Time":
            self.start_date_edit.setDate(QDate(2020, 1, 1))
            self.end_date_edit.setDate(QDate(today.year, today.month, today.day))

        self.load_data()

    def get_filter_params(self):
        s = self.start_date_edit.date()
        e = self.end_date_edit.date()
        s_date = date(s.year(), s.month(), s.day())
        e_date = date(e.year(), e.month(), e.day())
        m_id = self.member_combo.currentData()
        return s_date, e_date, m_id

    def load_data(self):
        s_date, e_date, m_id = self.get_filter_params()
        report = ReportingService.get_financial_report(s_date, e_date, m_id)

        # Clear KPIs
        while self.kpi_layout.count():
            item = self.kpi_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        net = report["net_savings_paise"]
        net_col = "#10b981" if net >= 0 else "#f43f5e"
        net_prefix = "+" if net >= 0 else ""

        self._add_kpi_card("Total Income", f"₹{report['total_income_paise'] / 100:,.2f}", "#10b981")
        self._add_kpi_card("Total Expenditure", f"₹{report['total_expense_paise'] / 100:,.2f}", "#f43f5e")
        self._add_kpi_card("Net Savings Surplus", f"{net_prefix}₹{net / 100:,.2f}", net_col)
        self._add_kpi_card("Savings Rate", f"{report['savings_rate_pct']}%", "#06b6d4")

        # Category Table
        cats = report["category_breakdown"]
        self.cat_table.setRowCount(len(cats))
        for row, c in enumerate(cats):
            self.cat_table.setItem(row, 0, QTableWidgetItem(c["name"]))

            cnt_it = QTableWidgetItem(str(c["count"]))
            cnt_it.setTextAlignment(Qt.AlignCenter)
            self.cat_table.setItem(row, 1, cnt_it)

            amt_it = QTableWidgetItem(f"₹{c['total_paise'] / 100:,.2f}")
            amt_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.cat_table.setItem(row, 2, amt_it)

            share_it = QTableWidgetItem(f"{c['percentage']}%")
            share_it.setTextAlignment(Qt.AlignCenter)
            self.cat_table.setItem(row, 3, share_it)

        # Member Table
        members = report["member_attribution"]
        self.member_table.setRowCount(len(members))
        for row, m in enumerate(members):
            self.member_table.setItem(row, 0, QTableWidgetItem(m["name"]))
            self.member_table.setItem(row, 1, QTableWidgetItem(m["relation"]))

            paid_it = QTableWidgetItem(f"₹{m['paid_paise'] / 100:,.2f}")
            paid_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.member_table.setItem(row, 2, paid_it)

            bene_it = QTableWidgetItem(f"₹{m['benefited_paise'] / 100:,.2f}")
            bene_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.member_table.setItem(row, 3, bene_it)

            net_m = m["net_contribution_paise"]
            net_it = QTableWidgetItem(f"{'+' if net_m >= 0 else ''}₹{net_m / 100:,.2f}")
            net_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            net_it.setForeground(QColor("#10b981") if net_m >= 0 else QColor("#fb7185"))
            self.member_table.setItem(row, 4, net_it)

    def _add_kpi_card(self, title: str, value: str, val_color: str):
        card = QFrame()
        card.setObjectName("reportsKpiCard")
        card.setFixedHeight(68)
        card.setStyleSheet("""
            QFrame#reportsKpiCard {
                background-color: #111827;
                border: 1px solid #1e293b;
                border-radius: 8px;
            }
            QFrame#reportsKpiCard QLabel {
                border: none;
                padding: 0px;
                background: transparent;
            }
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(4)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.4px;")
        v_lbl = QLabel(value)
        v_lbl.setStyleSheet(f"color: {val_color}; font-size: 19px; font-weight: 800;")
        lay.addWidget(t_lbl)
        lay.addWidget(v_lbl)
        self.kpi_layout.addWidget(card)

    def export_pdf(self):
        s_date, e_date, m_id = self.get_filter_params()
        save_path_str, _ = QFileDialog.getSaveFileName(
            self, "Save Financial Statement PDF",
            f"Kanakkupulla_Statement_{date.today().strftime('%Y%m%d')}.pdf",
            "PDF Documents (*.pdf)"
        )
        if save_path_str:
            p = Path(save_path_str)
            try:
                ReportingService.export_summary_to_pdf(p, s_date, e_date, m_id)
                QMessageBox.information(self, "Export Successful", f"PDF Statement exported to:\n{p}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Could not export PDF: {str(e)}")

    def export_excel(self):
        s_date, e_date, m_id = self.get_filter_params()
        save_path_str, _ = QFileDialog.getSaveFileName(
            self, "Save Financial Workbook Excel",
            f"Kanakkupulla_Report_{date.today().strftime('%Y%m%d')}.xlsx",
            "Excel Workbooks (*.xlsx)"
        )
        if save_path_str:
            p = Path(save_path_str)
            try:
                ReportingService.export_transactions_to_excel(p, s_date, e_date, m_id)
                QMessageBox.information(self, "Export Successful", f"Excel Workbook exported to:\n{p}")
            except Exception as e:
                QMessageBox.critical(self, "Export Failed", f"Could not export Excel: {str(e)}")
