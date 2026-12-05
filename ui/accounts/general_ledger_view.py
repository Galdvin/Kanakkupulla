"""
Double-Entry General Ledger Explorer View:
Allows accountants, family heads, and users to inspect balanced journals,
audit trail, reconciliation status, and verify that Total Debits == Total Credits.
"""
from datetime import date
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox, 
    QFrame, QMessageBox, QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from core.accounting_service_engine import AccountingEngineService
from core.accounting_service import AccountService
from core.events import AppEvents
from core.financial_utils import format_inr, format_date
from ui.dialog_helper import wire_refresh_button
from ui.table_helper import configure_fintech_table, format_cell_tooltip, LEDGER_WIDTHS, PASSBOOK_WIDTHS


class GeneralLedgerView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.load_ledger()
        AppEvents.accounts_changed.connect(self.on_accounts_changed)
        AppEvents.transactions_changed.connect(self.load_ledger)

    def on_accounts_changed(self):
        self.reload_accounts_combo()
        self.load_ledger()

    def refresh(self):
        self.reload_accounts_combo()
        self.load_ledger()

    def reload_accounts_combo(self):
        curr_id = self.acc_combo.currentData()
        self.acc_combo.blockSignals(True)
        self.acc_combo.clear()
        self.acc_combo.addItem("All Accounts (Full General Ledger)", None)
        active_accounts = AccountService.get_all_accounts(active_only=True)
        active_accounts.sort(key=lambda a: a.name.lower())
        for acc in active_accounts:
            self.acc_combo.addItem(f"{acc.name} ({acc.account_type})", acc.id)

        idx = self.acc_combo.findData(curr_id)
        if idx >= 0:
            self.acc_combo.setCurrentIndex(idx)
        else:
            self.acc_combo.setCurrentIndex(0)
        self.acc_combo.blockSignals(False)

    def init_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(10)

        # 1. Header Bar
        header = QHBoxLayout()
        header.setSpacing(12)
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title = QLabel("Double-Entry General Ledger")
        title.setStyleSheet("font-size: 19px; font-weight: 800; color: #14b8a6;")
        sub = QLabel("Inspect balanced journal entries, account reconciliations, and audit logs")
        sub.setStyleSheet("color: #94a3b8; font-size: 12px;")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box)
        header.addStretch()

        verify_btn = QPushButton("⚖ Verify Ledger Balance")
        verify_btn.setFixedHeight(34)
        verify_btn.setCursor(Qt.PointingHandCursor)
        verify_btn.setStyleSheet("""
            QPushButton {
                background-color: #0f766e; color: #f8fafc; font-weight: 600;
                padding: 0 14px; border-radius: 6px; font-size: 12px; border: none;
            }
            QPushButton:hover { background-color: #0d9488; }
        """)
        verify_btn.clicked.connect(self.run_balance_verification)
        header.addWidget(verify_btn)

        refresh_btn = QPushButton("Refresh")
        refresh_btn.setFixedHeight(34)
        refresh_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b; color: #f8fafc; font-weight: 600;
                padding: 0 14px; border-radius: 6px; font-size: 12px; border: 1px solid #334155;
            }
            QPushButton:hover { background-color: #334155; }
        """)
        wire_refresh_button(refresh_btn, self.refresh)
        header.addWidget(refresh_btn)
        root.addLayout(header)

        # 2. Sleek 3-Card Summary Strip (2-row vertical layout: NEVER clips text or amounts)
        metrics_bar = QHBoxLayout()
        metrics_bar.setSpacing(12)

        CARD_STYLE = """
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #111a2e, stop:1 #0b1120);
                border: 1px solid #1e293b;
                border-radius: 8px;
            }
        """

        # Card 1: Expenses / Debits
        card1 = QFrame()
        card1.setStyleSheet(CARD_STYLE)
        card1.setFixedHeight(56)
        c1_lay = QVBoxLayout(card1)
        c1_lay.setContentsMargins(14, 8, 14, 8)
        c1_lay.setSpacing(2)
        self.card1_title = QLabel("TOTAL EXPENSES (DEBITED)")
        self.card1_title.setStyleSheet("font-size: 10px; font-weight: 700; color: #94a3b8; letter-spacing: 0.5px;")
        self.metric1_lbl = QLabel("₹0.00")
        self.metric1_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #fb7185;")
        c1_lay.addWidget(self.card1_title)
        c1_lay.addWidget(self.metric1_lbl)
        metrics_bar.addWidget(card1, 1)

        # Card 2: Income / Credits
        card2 = QFrame()
        card2.setStyleSheet(CARD_STYLE)
        card2.setFixedHeight(56)
        c2_lay = QVBoxLayout(card2)
        c2_lay.setContentsMargins(14, 8, 14, 8)
        c2_lay.setSpacing(2)
        self.card2_title = QLabel("TOTAL INCOME (CREDITED)")
        self.card2_title.setStyleSheet("font-size: 10px; font-weight: 700; color: #94a3b8; letter-spacing: 0.5px;")
        self.metric2_lbl = QLabel("₹0.00")
        self.metric2_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #10b981;")
        c2_lay.addWidget(self.card2_title)
        c2_lay.addWidget(self.metric2_lbl)
        metrics_bar.addWidget(card2, 1)

        # Card 3: Net / Status
        card3 = QFrame()
        card3.setStyleSheet(CARD_STYLE)
        card3.setFixedHeight(56)
        c3_lay = QVBoxLayout(card3)
        c3_lay.setContentsMargins(14, 8, 14, 8)
        c3_lay.setSpacing(2)
        self.card3_title = QLabel("NET SAVINGS / POSITION")
        self.card3_title.setStyleSheet("font-size: 10px; font-weight: 700; color: #94a3b8; letter-spacing: 0.5px;")
        self.metric3_lbl = QLabel("₹0.00")
        self.metric3_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #38bdf8;")
        c3_lay.addWidget(self.card3_title)
        c3_lay.addWidget(self.metric3_lbl)
        metrics_bar.addWidget(card3, 1)

        self.card1_sub = None
        self.card2_sub = None
        self.card3_sub = None

        root.addLayout(metrics_bar)

        # 3. Clean Dedicated Filter Bar (Roomy, no vertical squishing, no label clipping)
        filter_card = QFrame()
        filter_card.setStyleSheet("""
            QFrame {
                background-color: #0e1526;
                border: 1px solid #1e293b;
                border-radius: 8px;
            }
        """)
        filter_layout = QHBoxLayout(filter_card)
        filter_layout.setContentsMargins(16, 8, 16, 8)
        filter_layout.setSpacing(16)

        # View Mode dropdown
        vm_lbl = QLabel("View Mode:")
        vm_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #94a3b8;")
        filter_layout.addWidget(vm_lbl)

        self.view_mode_combo = QComboBox()
        self.view_mode_combo.setFixedHeight(34)
        self.view_mode_combo.setMinimumWidth(210)
        self.view_mode_combo.setStyleSheet("""
            QComboBox {
                background-color: #1e293b; border: 1px solid #334155;
                border-radius: 6px; padding: 0 12px; color: #f8fafc; font-size: 12px;
            }
            QComboBox:focus { border: 1px solid #14b8a6; }
        """)
        self.view_mode_combo.addItem("🏦 Bank Passbook Statement", "PASSBOOK")
        self.view_mode_combo.addItem("⚖ Double-Entry Journal", "JOURNAL")
        self.view_mode_combo.currentIndexChanged.connect(self.load_ledger)
        filter_layout.addWidget(self.view_mode_combo)

        # Account dropdown
        acc_lbl = QLabel("Account:")
        acc_lbl.setStyleSheet("font-size: 12px; font-weight: 700; color: #94a3b8;")
        filter_layout.addWidget(acc_lbl)

        self.acc_combo = QComboBox()
        self.acc_combo.setFixedHeight(34)
        self.acc_combo.setMinimumWidth(190)
        self.acc_combo.setStyleSheet("""
            QComboBox {
                background-color: #1e293b; border: 1px solid #334155;
                border-radius: 6px; padding: 0 12px; color: #f8fafc; font-size: 12px;
            }
            QComboBox:focus { border: 1px solid #14b8a6; }
        """)
        self.reload_accounts_combo()
        self.acc_combo.currentIndexChanged.connect(self.load_ledger)
        filter_layout.addWidget(self.acc_combo)

        filter_layout.addStretch()

        self.mode_badge = QLabel("Mode: Bank Passbook")
        self.mode_badge.setStyleSheet("color: #14b8a6; font-size: 11px; font-weight: 600; padding: 4px 10px; background-color: rgba(20, 184, 166, 0.15); border: 1px solid rgba(20, 184, 166, 0.3); border-radius: 6px;")
        filter_layout.addWidget(self.mode_badge)

        root.addWidget(filter_card)

        # 4. Informational Guidance Banner (Left accent border callout)
        self.info_card = QFrame()
        self.info_card.setStyleSheet("""
            QFrame {
                background-color: rgba(14, 165, 233, 0.08);
                border-left: 3px solid #0ea5e9;
                border-radius: 4px;
            }
        """)
        info_layout = QHBoxLayout(self.info_card)
        info_layout.setContentsMargins(12, 6, 12, 6)
        self.info_lbl = QLabel()
        self.info_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")
        info_layout.addWidget(self.info_lbl)
        root.addWidget(self.info_card)

        # 5. Journal / Statement Table (Full remaining screen area with internal scrollbar)
        self.table = QTableWidget()
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        root.addWidget(self.table, 1)

    def load_ledger(self):
        acc_id = self.acc_combo.currentData()
        mode = self.view_mode_combo.currentData()

        if mode == "PASSBOOK":
            # 1. Retail Bank Passbook Format (Expenses = Debits, Income = Credits)
            self.mode_badge.setText("Mode: Bank Passbook")
            self.mode_badge.setStyleSheet("color: #14b8a6; font-size: 12px; font-weight: 600; padding: 4px 10px; background-color: rgba(20, 184, 166, 0.15); border-radius: 6px;")

            headers = ["Txn ID", "Date", "Account", "Description", "Category / Head", "Debit / Money Out (₹)", "Credit / Money In (₹)"]
            self.table.setColumnCount(len(headers))
            self.table.setHorizontalHeaderLabels(headers)
            configure_fintech_table(self.table, stretch_col=3, col_widths=PASSBOOK_WIDTHS)

            txns, count, summary = AccountingEngineService.get_bank_passbook_entries(account_id=acc_id)
            self.table.setRowCount(len(txns))

            for row, t in enumerate(txns):
                # ID (centered)
                id_item = QTableWidgetItem(str(t.id))
                id_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, 0, id_item)

                # Date (centered, never truncated)
                date_item = QTableWidgetItem(format_date(t.transaction_date))
                date_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, 1, date_item)

                # Account & Description (with full hover tooltips)
                acc_name = t.account.name if t.account else "-"
                acc_item = QTableWidgetItem(acc_name)
                acc_item.setToolTip(format_cell_tooltip(acc_name))
                self.table.setItem(row, 2, acc_item)

                title_txt = t.title or "-"
                notes_txt = (getattr(t, "description", None) or "").strip()
                desc_tip = f"{title_txt}\nNotes: {notes_txt}" if (notes_txt and notes_txt != title_txt) else title_txt
                desc_item = QTableWidgetItem(title_txt)
                desc_item.setToolTip(format_cell_tooltip(desc_tip))
                self.table.setItem(row, 3, desc_item)

                # Category
                cat_name = t.category.name if t.category else (t.expense_kind or ("Income" if t.transaction_type == "Income" else "General"))
                cat_item = QTableWidgetItem(cat_name)
                cat_item.setToolTip(format_cell_tooltip(cat_name))
                self.table.setItem(row, 4, cat_item)

                if t.transaction_type == "Income":
                    dash_item = QTableWidgetItem("-")
                    dash_item.setTextAlignment(Qt.AlignCenter)
                    self.table.setItem(row, 5, dash_item)

                    c_item = QTableWidgetItem(format_inr(t.amount_paise))
                    c_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    c_item.setForeground(QColor("#10b981"))
                    self.table.setItem(row, 6, c_item)
                else: # Expense / Payment
                    d_item = QTableWidgetItem(format_inr(t.amount_paise))
                    d_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    d_item.setForeground(QColor("#fb7185"))
                    self.table.setItem(row, 5, d_item)

                    dash_item = QTableWidgetItem("-")
                    dash_item.setTextAlignment(Qt.AlignCenter)
                    self.table.setItem(row, 6, dash_item)

            # Update KPI Cards
            self.card1_title.setText("TOTAL EXPENSES (DEBITED)")
            self.metric1_lbl.setText(format_inr(summary['total_debits']))
            self.metric1_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #fb7185;")
            if self.card1_sub:
                self.card1_sub.setText("Total outflow from accounts")

            self.card2_title.setText("TOTAL INCOME (CREDITED)")
            self.metric2_lbl.setText(format_inr(summary['total_credits']))
            self.metric2_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #10b981;")
            if self.card2_sub:
                self.card2_sub.setText("Total inflow to accounts")

            net = summary["net_inflow"]
            net_prefix = "+" if net >= 0 else ""
            self.card3_title.setText("NET SAVINGS / CASHFLOW")
            self.metric3_lbl.setText(f"{net_prefix}{format_inr(net)}")
            self.metric3_lbl.setStyleSheet(f"font-size: 17px; font-weight: 800; color: {'#38bdf8' if net >= 0 else '#ef4444'};")
            if self.card3_sub:
                self.card3_sub.setText("Net cash balance change")

            self.info_lbl.setText("💡 Bank Passbook View: Money spent (Petrol ₹220, Groceries ₹320) is recorded as Debits (Money Out). Only income receipts (Salary ₹50,000) are recorded as Credits (Money In).")

        else:
            # 2. Formal Double-Entry Journal Mode
            self.mode_badge.setText("Mode: Double-Entry Journal")
            self.mode_badge.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 600; padding: 4px 10px; background-color: rgba(56, 189, 248, 0.15); border-radius: 6px;")

            headers = ["Entry ID", "Txn ID", "Date", "Ledger Account", "Description", "Debit (₹)", "Credit (₹)"]
            self.table.setColumnCount(len(headers))
            self.table.setHorizontalHeaderLabels(headers)
            configure_fintech_table(self.table, stretch_col=4, col_widths=LEDGER_WIDTHS)

            entries, count, summary = AccountingEngineService.get_general_ledger_entries(account_id=acc_id)
            self.table.setRowCount(len(entries))

            for row, e in enumerate(entries):
                # Entry ID & Txn ID (centered)
                e_id_item = QTableWidgetItem(str(e.id))
                e_id_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, 0, e_id_item)

                t_id_item = QTableWidgetItem(str(e.transaction_id))
                t_id_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, 1, t_id_item)

                # Date (centered, never truncated)
                date_item = QTableWidgetItem(format_date(e.entry_date))
                date_item.setTextAlignment(Qt.AlignCenter)
                self.table.setItem(row, 2, date_item)

                # Meaningful double-entry account distinction
                desc = e.description or ""
                if e.entry_type == "CREDIT" and desc.startswith("Paid for:"):
                    acc_display = f"{e.account.name} (Asset Outflow)" if e.account else "Cash/Bank Account"
                elif e.entry_type == "DEBIT" and desc.startswith("Expense Category:"):
                    cat_name = desc.replace("Expense Category: ", "").strip()
                    acc_display = f"Expense: {cat_name} (Expense Incurred)"
                elif e.entry_type == "DEBIT" and desc.startswith("Received Income:"):
                    acc_display = f"{e.account.name} (Asset Inflow)" if e.account else "Bank Account"
                elif e.entry_type == "CREDIT" and desc.startswith("Revenue Credit:"):
                    rev_name = desc.replace("Revenue Credit: ", "").strip()
                    acc_display = f"Revenue: {rev_name} (Revenue Earned)"
                else:
                    acc_display = e.account.name if e.account else "-"

                acc_item = QTableWidgetItem(acc_display)
                acc_item.setToolTip(format_cell_tooltip(acc_display))
                self.table.setItem(row, 3, acc_item)

                desc_text = desc or "-"
                desc_item = QTableWidgetItem(desc_text)
                desc_item.setToolTip(format_cell_tooltip(desc_text))
                self.table.setItem(row, 4, desc_item)

                # Debit column
                if e.entry_type == "DEBIT":
                    d_item = QTableWidgetItem(format_inr(e.amount_paise))
                    d_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    d_item.setForeground(QColor("#10b981"))
                    self.table.setItem(row, 5, d_item)

                    dash_item = QTableWidgetItem("-")
                    dash_item.setTextAlignment(Qt.AlignCenter)
                    self.table.setItem(row, 6, dash_item)
                else: # CREDIT
                    dash_item = QTableWidgetItem("-")
                    dash_item.setTextAlignment(Qt.AlignCenter)
                    self.table.setItem(row, 5, dash_item)

                    c_item = QTableWidgetItem(format_inr(e.amount_paise))
                    c_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    c_item.setForeground(QColor("#fb7185"))
                    self.table.setItem(row, 6, c_item)

            # Update KPI Cards
            self.card1_title.setText("TOTAL DEBITS (DR)")
            self.metric1_lbl.setText(format_inr(summary['total_debits']))
            self.metric1_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #10b981;")
            if self.card1_sub:
                self.card1_sub.setText("Assets increased & Expenses incurred")

            self.card2_title.setText("TOTAL CREDITS (CR)")
            self.metric2_lbl.setText(format_inr(summary['total_credits']))
            self.metric2_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #fb7185;")
            if self.card2_sub:
                self.card2_sub.setText("Assets decreased & Revenues earned")

            self.card3_title.setText("EQUATION INTEGRITY")
            if summary["is_balanced"]:
                self.metric3_lbl.setText("BALANCED ✓")
                self.metric3_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #14b8a6;")
                if self.card3_sub:
                    self.card3_sub.setText("Total Debits == Total Credits")
            else:
                self.metric3_lbl.setText("UNBALANCED ✗")
                self.metric3_lbl.setStyleSheet("font-size: 17px; font-weight: 800; color: #ef4444;")
                if self.card3_sub:
                    self.card3_sub.setText("Imbalance detected in ledger")

            self.info_lbl.setText("💡 Double-Entry Bookkeeping Rule: In formal accounting books, cash asset accounts credit when money goes out (Credit ₹220) and debit when money enters (Debit ₹50,000) to balance with category nominal accounts.")

    def run_balance_verification(self):
        result = AccountingEngineService.verify_ledger_integrity()
        if result["is_system_balanced"] and result["unbalanced_transaction_count"] == 0:
            QMessageBox.information(
                self, "Ledger Integrity Verified",
                f"Double-Entry Accounting Check Passed!\n\n"
                f"Total Entries Audited: {result['total_entries']}\n"
                f"Total Debits: {format_inr(result['total_debits_paise'])}\n"
                f"Total Credits: {format_inr(result['total_credits_paise'])}\n"
                f"Equation Invariant: Total Debits == Total Credits (Balanced)"
            )
        else:
            QMessageBox.critical(
                self, "Ledger Integrity Warning",
                f"Found {result['unbalanced_transaction_count']} unbalanced journal transactions!\n"
                f"Unbalanced IDs: {result['unbalanced_transaction_ids']}"
            )
