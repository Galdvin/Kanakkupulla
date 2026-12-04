"""
Loans & Liabilities View:
Monitors family mortgages, auto loans, personal debt, EMI schedules,
and amortization progress.
"""
from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QScrollArea, QFrame, QProgressBar, QMessageBox,
    QTableWidget, QTableWidgetItem
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from core.loan_service import LoanService
from core.family_service import FamilyService
from core.events import AppEvents
from config.constants import LoanStatus
from ui.loans.loan_dialog import LoanDialog, LoanPaymentDialog
from ui.dialog_helper import make_kpi_card
from ui.table_helper import configure_fintech_table

class LoansView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(24, 24, 24, 24)
        self.layout.setSpacing(16)

        # Header bar
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_lbl = QLabel("Loans & EMI Liabilities")
        title_lbl.setStyleSheet("font-size: 22px; font-weight: 700; color: #f8fafc;")
        sub_lbl = QLabel("Track mortgages, auto financing, personal debt, and systematic repayment amortization.")
        sub_lbl.setStyleSheet("font-size: 13px; color: #94a3b8;")
        title_box.addWidget(title_lbl)
        title_box.addWidget(sub_lbl)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Member Filter
        self.member_combo = QComboBox()
        self.member_combo.addItem("All Family Liabilities", None)
        members = FamilyService.get_all_members()
        for m in members:
            self.member_combo.addItem(f"👤 {m.name}", m.id)
        self.member_combo.currentIndexChanged.connect(self.load_data)
        self.member_combo.setStyleSheet("""
            QComboBox {
                background-color: #1e293b; border: 1px solid #334155;
                border-radius: 6px; padding: 6px 12px; color: #f8fafc; font-size: 13px;
            }
        """)
        header_layout.addWidget(self.member_combo)

        # Pay EMI Button
        pay_btn = QPushButton("💳 Record EMI Payment")
        pay_btn.setStyleSheet("""
            QPushButton {
                background-color: #10b981; color: white; font-weight: 600;
                padding: 8px 16px; border-radius: 6px; font-size: 13px;
            }
            QPushButton:hover { background-color: #059669; }
        """)
        pay_btn.clicked.connect(self.open_payment_dialog)
        header_layout.addWidget(pay_btn)

        # Add Loan Button
        add_btn = QPushButton("+ New Loan")
        add_btn.setStyleSheet("""
            QPushButton {
                background-color: #f43f5e; color: white; font-weight: 600;
                padding: 8px 16px; border-radius: 6px; font-size: 13px;
            }
            QPushButton:hover { background-color: #e11d48; }
        """)
        add_btn.clicked.connect(self.open_add_dialog)
        header_layout.addWidget(add_btn)

        self.layout.addLayout(header_layout)

        # KPI Summary Cards
        self.kpi_layout = QHBoxLayout()
        self.kpi_layout.setSpacing(16)
        self.layout.addLayout(self.kpi_layout)

        # Scroll Area for Loan Cards
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setSpacing(14)
        self.cards_layout.setAlignment(Qt.AlignTop)
        self.scroll_area.setWidget(self.cards_container)
        self.layout.addWidget(self.scroll_area)

        AppEvents.data_changed.connect(self.load_data)
        self.load_data()

    def open_add_dialog(self):
        dlg = LoanDialog(self)
        if dlg.exec():
            self.load_data()

    def open_payment_dialog(self, loan_id: Optional[int] = None):
        dlg = LoanPaymentDialog(preselected_loan_id=loan_id, parent=self)
        if dlg.exec():
            self.load_data()

    def load_data(self):
        # Clear KPIs
        while self.kpi_layout.count():
            item = self.kpi_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Clear Cards
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        selected_member_id = self.member_combo.currentData()
        summary = LoanService.get_loan_summary(selected_member_id)
        loans = LoanService.get_all_loans(selected_member_id)

        self._add_kpi_card("Total Borrowed", f"₹{summary['total_principal_paise'] / 100:,.2f}", "#94a3b8")
        self._add_kpi_card("Outstanding Balance", f"₹{summary['total_outstanding_paise'] / 100:,.2f}", "#f43f5e")
        self._add_kpi_card("Monthly EMI Outflow", f"₹{summary['monthly_emi_paise'] / 100:,.2f}", "#fb923c")
        self._add_kpi_card("Active Loans", str(summary['active_loans_count']), "#38bdf8")

        if not loans:
            empty_lbl = QLabel("No active loans or liabilities recorded. Your family is debt free! 🎉")
            empty_lbl.setStyleSheet("color: #64748b; font-size: 14px; padding: 40px; font-weight: 500;")
            empty_lbl.setAlignment(Qt.AlignCenter)
            self.cards_layout.addWidget(empty_lbl)
            return

        for idx, l in enumerate(loans):
            self._add_loan_card(l, expanded_by_default=(idx == 0))

    def _add_kpi_card(self, title: str, value: str, val_color: str):
        self.kpi_layout.addWidget(make_kpi_card(title, value, val_color))

    def _add_loan_card(self, loan, expanded_by_default: bool = True):
        card = QFrame()
        card.setObjectName("loanCard")
        card.setStyleSheet("""
            QFrame#loanCard {
                background-color: #1e293b; border: 1px solid #334155;
                border-radius: 8px;
            }
            QFrame#loanCard QLabel {
                border: none; padding: 0px; background: transparent;
            }
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        # Header Row: Name, Lender, Borrower, Status, Actions
        top_row = QHBoxLayout()
        top_row.setSpacing(8)
        name_lbl = QLabel(loan.loan_name)
        name_lbl.setStyleSheet("font-size: 15px; font-weight: 700; color: #f8fafc;")
        top_row.addWidget(name_lbl)

        lender_badge = QLabel(f"🏦 {loan.lender}")
        lender_badge.setObjectName("lenderBadge")
        lender_badge.setStyleSheet("QLabel#lenderBadge { background-color: #0f172a; color: #94a3b8; padding: 3px 8px; border-radius: 6px; font-size: 11px; }")
        top_row.addWidget(lender_badge)

        borrower_name = loan.family_member.name if loan.family_member else "Family"
        borrower_badge = QLabel(f"👤 {borrower_name}")
        borrower_badge.setObjectName("borrowerBadge")
        borrower_badge.setStyleSheet("QLabel#borrowerBadge { background-color: #0f172a; color: #38bdf8; padding: 3px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }")
        top_row.addWidget(borrower_badge)

        top_row.addStretch()

        is_active = loan.status == LoanStatus.ACTIVE.value
        status_badge = QLabel("ACTIVE" if is_active else "CLOSED")
        status_badge.setObjectName("loanStatusBadge")
        status_badge.setStyleSheet(
            "QLabel#loanStatusBadge { background-color: #1e3a8a; color: #60a5fa; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700; }"
            if is_active else
            "QLabel#loanStatusBadge { background-color: #065f46; color: #34d399; padding: 3px 8px; border-radius: 6px; font-size: 11px; font-weight: 700; }"
        )
        top_row.addWidget(status_badge)

        if is_active:
            pay_btn = QPushButton("Pay EMI")
            pay_btn.setStyleSheet("QPushButton { background-color: #10b981; color: white; padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 600; min-height: 0px; }")
            pay_btn.clicked.connect(lambda _, l_id=loan.id: self.open_payment_dialog(l_id))
            top_row.addWidget(pay_btn)

        del_btn = QPushButton("✕")
        del_btn.setFixedSize(26, 26)
        del_btn.setStyleSheet("QPushButton { background-color: #334155; color: #cbd5e1; border: none; border-radius: 4px; font-weight: bold; font-size: 12px; padding: 0px; margin: 0px; } QPushButton:hover { background-color: #ef4444; color: white; }")
        del_btn.clicked.connect(lambda _, l_id=loan.id: self.delete_loan(l_id))
        top_row.addWidget(del_btn)

        lay.addLayout(top_row)

        # Financial Details Row
        details_row = QHBoxLayout()
        p_repaid = loan.principal_amount_paise - loan.outstanding_principal_paise
        repaid_pct = (p_repaid / loan.principal_amount_paise * 100) if loan.principal_amount_paise > 0 else 100

        emi_str = f"Monthly EMI: ₹{loan.emi_amount_paise / 100:,.2f}"
        rate_str = f"Rate: {loan.interest_rate_percent}% p.a."
        due_str = f"Due: {loan.emi_due_day}th of every month"
        tenure_str = f"Tenure: {loan.tenure_months} months"

        lbl_spec = QLabel(f"{emi_str}  |  {rate_str}  |  {due_str}  |  {tenure_str}")
        lbl_spec.setStyleSheet("color: #cbd5e1; font-size: 13px; font-weight: 500;")
        details_row.addWidget(lbl_spec)
        details_row.addStretch()

        out_lbl = QLabel(f"Outstanding: ₹{loan.outstanding_principal_paise / 100:,.2f}")
        out_lbl.setStyleSheet("font-weight: 700; color: #f43f5e; font-size: 14px;")
        details_row.addWidget(out_lbl)
        lay.addLayout(details_row)

        # Repayment Progress bar
        bar_row = QHBoxLayout()
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(min(100, int(repaid_pct)))
        bar.setTextVisible(False)
        bar.setFixedHeight(8)
        bar.setStyleSheet("""
            QProgressBar {
                background-color: #0f172a; border: none; border-radius: 4px;
            }
            QProgressBar::chunk {
                background-color: #38bdf8; border-radius: 4px;
            }
        """)
        bar_row.addWidget(bar)

        pct_repaid_lbl = QLabel(f"{repaid_pct:.1f}% Repaid")
        pct_repaid_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 600;")
        bar_row.addWidget(pct_repaid_lbl)
        lay.addLayout(bar_row)

        if loan.notes:
            note_lbl = QLabel(f"Note: {loan.notes}")
            note_lbl.setStyleSheet("color: #64748b; font-size: 12px; font-style: italic;")
            lay.addWidget(note_lbl)

        # Ledger & Schedule Summary Strip
        ledger_data = LoanService.get_loan_ledger_and_schedule(loan.id)
        sched_summary = ledger_data.get("summary", {})
        history_rows = ledger_data.get("payment_history", [])
        schedule_rows = ledger_data.get("schedule", [])

        paid_cnt = sched_summary.get("paid_count", 0)
        overdue_cnt = sched_summary.get("overdue_count", 0)
        pending_cnt = sched_summary.get("pending_count", 0)
        excess_paise = sched_summary.get("total_excess_paise", 0)

        strip_row = QHBoxLayout()
        strip_row.setSpacing(8)

        def _make_pill(text: str, bg: str, fg: str, obj_name: str) -> QLabel:
            lbl = QLabel(text)
            lbl.setObjectName(obj_name)
            lbl.setStyleSheet(
                f"QLabel#{obj_name} {{ background-color: {bg}; color: {fg}; "
                "padding: 3px 9px; border-radius: 6px; font-size: 11px; font-weight: 700; }"
            )
            return lbl

        strip_row.addWidget(_make_pill(f"✓ Paid EMIs: {paid_cnt}", "#064e3b", "#34d399", "paidPill"))
        if overdue_cnt > 0:
            strip_row.addWidget(_make_pill(f"⚠ Overdue: {overdue_cnt}", "#881337", "#fb7185", "overduePill"))
        else:
            strip_row.addWidget(_make_pill("Overdue: 0", "#0f172a", "#94a3b8", "overduePill"))
        strip_row.addWidget(_make_pill(f"⏳ Pending: {pending_cnt}", "#1e293b", "#fbbf24", "pendingPill"))
        if excess_paise > 0:
            strip_row.addWidget(_make_pill(f"Excess → Principal: ₹{excess_paise / 100:,.2f}", "#0c4a6e", "#38bdf8", "excessPill"))

        strip_row.addStretch()

        toggle_btn = QPushButton("▾ Schedule & History" if expanded_by_default else "▸ Schedule & History")
        toggle_btn.setCheckable(True)
        toggle_btn.setChecked(expanded_by_default)
        toggle_btn.setCursor(Qt.PointingHandCursor)
        toggle_btn.setStyleSheet(
            "QPushButton { background-color: #0f172a; color: #38bdf8; border: 1px solid #334155; "
            "border-radius: 6px; padding: 4px 10px; font-size: 11px; font-weight: 700; min-height: 0px; }"
            "QPushButton:hover { background-color: #1e293b; }"
        )
        strip_row.addWidget(toggle_btn)
        lay.addLayout(strip_row)

        # Expandable Panel: Paid EMI History + Full Repayment Schedule
        details_panel = QFrame()
        details_panel.setObjectName("loanScheduleBox")
        details_panel.setStyleSheet("""
            QFrame#loanScheduleBox {
                background-color: #0b1120;
                border: 1px solid #334155;
                border-radius: 8px;
            }
            QFrame#loanScheduleBox QLabel {
                border: none; padding: 0px; background: transparent;
            }
        """)
        details_lay = QVBoxLayout(details_panel)
        details_lay.setContentsMargins(12, 10, 12, 12)
        details_lay.setSpacing(10)

        # --- Section 1: Paid EMI History ---
        hist_hdr = QLabel(f"Paid EMI History ({len(history_rows)} payment{'s' if len(history_rows) != 1 else ''})")
        hist_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #34d399;")
        details_lay.addWidget(hist_hdr)

        if not history_rows:
            no_hist = QLabel("No EMI payments recorded yet. Click 'Pay EMI' to record regular or excess payments.")
            no_hist.setStyleSheet("color: #64748b; font-size: 12px; font-style: italic;")
            details_lay.addWidget(no_hist)
        else:
            hist_table = QTableWidget()
            hist_table.setColumnCount(8)
            hist_table.setHorizontalHeaderLabels([
                "#", "Payment Date", "Paid (₹)", "Principal (₹)",
                "Interest (₹)", "Excess → Prin (₹)", "Balance Principal (₹)", "Mode / Ref"
            ])
            hist_table.setSelectionBehavior(QTableWidget.SelectRows)
            hist_table.setEditTriggers(QTableWidget.NoEditTriggers)
            hist_table.setStyleSheet("QTableWidget::item { padding: 4px 8px; }")
            hist_widths = {0: 45, 1: 105, 2: 110, 3: 110, 4: 105, 5: 130, 6: 145, 7: 150}
            configure_fintech_table(hist_table, stretch_col=7, col_widths=hist_widths, row_height=34, header_height=36, min_col_width=45)

            hist_table.setRowCount(len(history_rows))
            # Show latest payment first for quick visibility
            for r_idx, h in enumerate(reversed(history_rows)):
                idx_item = QTableWidgetItem(f"#{h['index']}")
                idx_item.setTextAlignment(Qt.AlignCenter)
                hist_table.setItem(r_idx, 0, idx_item)

                hist_table.setItem(r_idx, 1, QTableWidgetItem(h["payment_date"].strftime("%d-%m-%Y")))

                amt_it = QTableWidgetItem(f"₹{h['amount_paise'] / 100:,.2f}")
                amt_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                hist_table.setItem(r_idx, 2, amt_it)

                prin_it = QTableWidgetItem(f"₹{h['principal_paise'] / 100:,.2f}")
                prin_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                prin_it.setForeground(QColor("#34d399"))
                hist_table.setItem(r_idx, 3, prin_it)

                intr_it = QTableWidgetItem(f"₹{h['interest_paise'] / 100:,.2f}")
                intr_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                intr_it.setForeground(QColor("#94a3b8"))
                hist_table.setItem(r_idx, 4, intr_it)

                ex_str = f"+₹{h['excess_paise'] / 100:,.2f}" if h["excess_paise"] > 0 else "-"
                if h["is_prepayment"] and h["excess_paise"] > 0:
                    ex_str += " (Prepay)"
                ex_it = QTableWidgetItem(ex_str)
                ex_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if h["excess_paise"] > 0:
                    ex_it.setForeground(QColor("#38bdf8"))
                hist_table.setItem(r_idx, 5, ex_it)

                bal_it = QTableWidgetItem(f"₹{h['balance_principal_paise'] / 100:,.2f}")
                bal_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                bold_f = QFont()
                bold_f.setBold(True)
                bal_it.setFont(bold_f)
                bal_it.setForeground(QColor("#f8fafc"))
                hist_table.setItem(r_idx, 6, bal_it)

                mode_ref = h["payment_method"]
                if h["reference"] and h["reference"] != "-":
                    mode_ref = f"{mode_ref} ({h['reference']})"
                hist_table.setItem(r_idx, 7, QTableWidgetItem(mode_ref))

            visible_hist_rows = min(4, len(history_rows))
            hist_table.setFixedHeight(38 + visible_hist_rows * 34 + 6)
            details_lay.addWidget(hist_table)

        # --- Section 2: Repayment Schedule ---
        sched_bar = QHBoxLayout()
        sched_hdr = QLabel(
            f"Repayment Schedule ({len(schedule_rows)} EMIs  •  {paid_cnt} Paid, {overdue_cnt} Overdue, {pending_cnt} Pending)"
        )
        sched_hdr.setStyleSheet("font-size: 13px; font-weight: 700; color: #38bdf8;")
        sched_bar.addWidget(sched_hdr)
        sched_bar.addStretch()

        filter_combo = QComboBox()
        filter_combo.addItem("All Installments", "ALL")
        filter_combo.addItem(f"Paid ({paid_cnt})", "PAID")
        filter_combo.addItem(f"Overdue ({overdue_cnt})", "OVERDUE")
        filter_combo.addItem(f"Pending ({pending_cnt})", "PENDING")
        filter_combo.setStyleSheet(
            "QComboBox { background-color: #111827; border: 1px solid #334155; border-radius: 6px; "
            "padding: 3px 10px; color: #f8fafc; font-size: 11px; min-height: 24px; }"
        )
        sched_bar.addWidget(filter_combo)
        details_lay.addLayout(sched_bar)

        sched_table = QTableWidget()
        sched_table.setColumnCount(9)
        sched_table.setHorizontalHeaderLabels([
            "EMI #", "Due Date", "EMI Due (₹)", "Principal (₹)",
            "Interest (₹)", "Excess Paid (₹)", "Balance Principal (₹)", "Status", "Paid Date"
        ])
        sched_table.setSelectionBehavior(QTableWidget.SelectRows)
        sched_table.setEditTriggers(QTableWidget.NoEditTriggers)
        sched_table.setStyleSheet("QTableWidget::item { padding: 4px 8px; }")
        sched_widths = {0: 60, 1: 100, 2: 110, 3: 110, 4: 105, 5: 120, 6: 145, 7: 95, 8: 100}
        configure_fintech_table(sched_table, stretch_col=6, col_widths=sched_widths, row_height=34, header_height=36, min_col_width=55)
        sched_table.setFixedHeight(250)

        def populate_schedule(status_filter: str = "ALL"):
            rows = schedule_rows if status_filter == "ALL" else [r for r in schedule_rows if r["status"] == status_filter]
            sched_table.setUpdatesEnabled(False)
            sched_table.setRowCount(len(rows))
            bold_font = QFont()
            bold_font.setBold(True)
            for r_idx, s in enumerate(rows):
                no_it = QTableWidgetItem(f"#{s['installment_no']}")
                no_it.setTextAlignment(Qt.AlignCenter)
                sched_table.setItem(r_idx, 0, no_it)

                sched_table.setItem(r_idx, 1, QTableWidgetItem(s["due_date"].strftime("%d-%m-%Y")))

                emi_it = QTableWidgetItem(f"₹{s['emi_due_paise'] / 100:,.2f}")
                emi_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                sched_table.setItem(r_idx, 2, emi_it)

                p_it = QTableWidgetItem(f"₹{s['principal_paise'] / 100:,.2f}")
                p_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                sched_table.setItem(r_idx, 3, p_it)

                i_it = QTableWidgetItem(f"₹{s['interest_paise'] / 100:,.2f}")
                i_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                sched_table.setItem(r_idx, 4, i_it)

                ex_str = f"+₹{s['excess_paise'] / 100:,.2f}" if s["excess_paise"] > 0 else "-"
                ex_it = QTableWidgetItem(ex_str)
                ex_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if s["excess_paise"] > 0:
                    ex_it.setForeground(QColor("#38bdf8"))
                    ex_it.setFont(bold_font)
                sched_table.setItem(r_idx, 5, ex_it)

                b_it = QTableWidgetItem(f"₹{s['balance_principal_paise'] / 100:,.2f}")
                b_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                b_it.setFont(bold_font)
                b_it.setForeground(QColor("#f8fafc"))
                sched_table.setItem(r_idx, 6, b_it)

                st_it = QTableWidgetItem(s["status"])
                st_it.setTextAlignment(Qt.AlignCenter)
                st_it.setFont(bold_font)
                if s["status"] == "PAID":
                    st_it.setForeground(QColor("#10b981"))
                elif s["status"] == "OVERDUE":
                    st_it.setForeground(QColor("#f43f5e"))
                else:
                    st_it.setForeground(QColor("#fbbf24"))
                sched_table.setItem(r_idx, 7, st_it)

                pd_str = s["paid_date"].strftime("%d-%m-%Y") if s["paid_date"] else "-"
                pd_it = QTableWidgetItem(pd_str)
                pd_it.setTextAlignment(Qt.AlignCenter)
                sched_table.setItem(r_idx, 8, pd_it)
            sched_table.setUpdatesEnabled(True)

        populate_schedule("ALL")
        filter_combo.currentIndexChanged.connect(lambda _: populate_schedule(filter_combo.currentData()))
        details_lay.addWidget(sched_table)

        details_panel.setVisible(expanded_by_default)

        def on_toggle(checked: bool):
            details_panel.setVisible(checked)
            toggle_btn.setText("▾ Schedule & History" if checked else "▸ Schedule & History")

        toggle_btn.toggled.connect(on_toggle)
        lay.addWidget(details_panel)

        self.cards_layout.addWidget(card)

    def delete_loan(self, loan_id: int):
        reply = QMessageBox.question(
            self, "Confirm Delete",
            "Are you sure you want to delete this loan record and its payment history?",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            success, msg = LoanService.delete_loan(loan_id)
            if success:
                self.load_data()
            else:
                QMessageBox.critical(self, "Error", msg)
