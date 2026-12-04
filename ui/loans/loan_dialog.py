"""
Loan Dialogs:
- LoanDialog: Create loans with live EMI amortization calculation.
- LoanPaymentDialog: Pay EMI with automatic principal vs interest breakdown.
"""
from typing import Optional
from datetime import date
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
    QComboBox, QDateEdit, QPushButton, QMessageBox, QTextEdit,
    QSpinBox, QDoubleSpinBox, QFrame, QWidget, QCheckBox
)
from PySide6.QtCore import Qt, QDate
from core.family_service import FamilyService
from core.account_service import AccountService
from core.loan_service import LoanService
from ui.dialog_helper import fit_dialog_to_screen, make_dialog_scroll_area
from ui.widgets.datepicker import FintechDatePicker

LOAN_DIALOG_STYLE = """
QDialog {
    background-color: #0b1120;
    color: #f8fafc;
}
QLabel {
    color: #94a3b8;
    font-size: 12px;
    font-weight: 600;
    background: transparent;
    border: none;
}
QLineEdit, QComboBox, QTextEdit {
    background-color: #111827;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 0px 12px;
    color: #f8fafc;
    font-size: 13px;
}
QSpinBox, QDoubleSpinBox {
    background-color: #111827;
    border: 1px solid #334155;
    border-radius: 8px;
    padding-left: 12px;
    padding-right: 26px;
    color: #f8fafc;
    font-size: 13px;
    font-weight: 600;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus, QTextEdit:focus {
    border: 1px solid #14b8a6;
    background-color: #0d1322;
}
QComboBox::drop-down {
    border: none;
    width: 26px;
}
QComboBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #94a3b8;
}
QComboBox QAbstractItemView {
    background-color: #111827;
    color: #f8fafc;
    selection-background-color: #14b8a6;
    selection-color: #090d16;
    border: 1px solid #334155;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid #334155;
    border-bottom: 1px solid #334155;
    border-top-right-radius: 7px;
    background-color: #1e293b;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 24px;
    border-left: 1px solid #334155;
    border-bottom-right-radius: 7px;
    background-color: #1e293b;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #334155;
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-bottom: 5px solid #cbd5e1;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    width: 0px;
    height: 0px;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 5px solid #cbd5e1;
}
"""


class LoanDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Loan & Liability")
        fit_dialog_to_screen(self, 640, 580, min_w=540, min_h=440)
        self.setStyleSheet(LOAN_DIALOG_STYLE)

        outer_layout = QVBoxLayout(self)
        outer_layout.setSpacing(12)
        outer_layout.setContentsMargins(20, 18, 20, 18)

        # Header (Pinned top)
        header_wrap = QVBoxLayout()
        header_wrap.setSpacing(2)
        title = QLabel("New Loan / Mortgage / EMI")
        title.setStyleSheet("font-size: 18px; font-weight: 800; color: #f43f5e;")
        sub = QLabel("Track mortgages, auto loans, and personal EMIs with live amortization")
        sub.setStyleSheet("font-size: 12px; color: #64748b; font-weight: 500;")
        header_wrap.addWidget(title)
        header_wrap.addWidget(sub)
        outer_layout.addLayout(header_wrap)

        form_body = QWidget()
        layout = QVBoxLayout(form_body)
        layout.setContentsMargins(2, 2, 6, 2)
        layout.setSpacing(12)

        # Form Card
        form_card = QFrame()
        form_card.setObjectName("loanFormCard")
        form_card.setStyleSheet("""
            QFrame#loanFormCard {
                background-color: #0f172a;
                border: 1px solid #1e293b;
                border-radius: 10px;
            }
        """)
        grid = QGridLayout(form_card)
        grid.setContentsMargins(18, 16, 18, 16)
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        def make_cell(label_text: str, widget: QWidget) -> QWidget:
            cell = QWidget()
            c_lay = QVBoxLayout(cell)
            c_lay.setContentsMargins(0, 0, 0, 0)
            c_lay.setSpacing(6)
            lbl = QLabel(label_text)
            lbl.setFixedHeight(16)
            lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 700; letter-spacing: 0.4px; text-transform: uppercase;")
            widget.setFixedHeight(38)
            c_lay.addWidget(lbl)
            c_lay.addWidget(widget)
            return cell

        # Row 0: Loan Name (full width)
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("e.g. SBI Home Loan, Creta Car Loan")
        grid.addWidget(make_cell("Loan Name *", self.name_input), 0, 0, 1, 2)

        # Row 1: Lender & Borrower
        self.lender_input = QLineEdit()
        self.lender_input.setPlaceholderText("e.g. State Bank of India, HDFC")
        grid.addWidget(make_cell("Lender / Financial Institution *", self.lender_input), 1, 0)

        self.member_combo = QComboBox()
        self.member_combo.addItem("Family Shared Liability", None)
        members = FamilyService.get_all_members()
        for m in members:
            self.member_combo.addItem(f"👤 {m.name} ({m.relation_type})", m.id)
        grid.addWidget(make_cell("Borrower (Family Member)", self.member_combo), 1, 1)

        # Row 2: Principal & Interest Rate
        self.principal_input = QLineEdit()
        self.principal_input.setPlaceholderText("e.g. 2500000")
        self.principal_input.textChanged.connect(self.update_emi_preview)
        grid.addWidget(make_cell("Principal Borrowed (₹) *", self.principal_input), 2, 0)

        self.rate_input = QDoubleSpinBox()
        self.rate_input.setRange(0.1, 45.0)
        self.rate_input.setValue(8.50)
        self.rate_input.setSingleStep(0.25)
        self.rate_input.setSuffix(" % p.a.")
        self.rate_input.valueChanged.connect(self.update_emi_preview)
        grid.addWidget(make_cell("Annual Interest Rate (%) *", self.rate_input), 2, 1)

        # Row 3: Tenure & Loan Start Date (2 roomy columns so date never truncates!)
        self.tenure_input = QSpinBox()
        self.tenure_input.setRange(1, 360)
        self.tenure_input.setValue(120)
        self.tenure_input.setSuffix(" months")
        self.tenure_input.valueChanged.connect(self.update_emi_preview)
        grid.addWidget(make_cell("Tenure (Total Months) *", self.tenure_input), 3, 0)

        self.start_date_edit = FintechDatePicker(QDate.currentDate())
        grid.addWidget(make_cell("Loan Start Date *", self.start_date_edit), 3, 1)

        # Row 4: EMI Due Day & Notes
        self.due_day_spin = QSpinBox()
        self.due_day_spin.setRange(1, 31)
        self.due_day_spin.setValue(5)
        self.due_day_spin.setPrefix("Day ")
        self.due_day_spin.setSuffix(" of every month")
        grid.addWidget(make_cell("Monthly EMI Due Day *", self.due_day_spin), 4, 0)

        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Account no, branch, collateral...")
        grid.addWidget(make_cell("Notes (Optional)", self.notes_input), 4, 1)

        layout.addWidget(form_card)

        # Live EMI Calculator Box (isolated ID selector so borders/padding don't cascade to labels!)
        self.calc_box = QFrame()
        self.calc_box.setObjectName("calcBox")
        self.calc_box.setStyleSheet("""
            QFrame#calcBox {
                background-color: #0f172a;
                border-radius: 10px;
                border: 1px solid #1e3a5f;
            }
            QFrame#calcBox QLabel {
                border: none;
                padding: 0px;
                background: transparent;
            }
        """)
        calc_lay = QVBoxLayout(self.calc_box)
        calc_lay.setContentsMargins(16, 12, 16, 12)
        calc_lay.setSpacing(4)
        self.emi_preview_lbl = QLabel("Estimated Monthly EMI: ₹0.00")
        self.emi_preview_lbl.setStyleSheet("font-size: 16px; font-weight: 800; color: #38bdf8;")
        self.total_payable_lbl = QLabel("Total Repayment: ₹0.00  |  Total Interest: ₹0.00")
        self.total_payable_lbl.setStyleSheet("font-size: 12px; color: #94a3b8; font-weight: 600;")
        calc_lay.addWidget(self.emi_preview_lbl)
        calc_lay.addWidget(self.total_payable_lbl)
        layout.addWidget(self.calc_box)
        layout.addStretch(1)

        outer_layout.addWidget(make_dialog_scroll_area(form_body), stretch=1)

        # Buttons (Pinned bottom)
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(40)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b; color: #cbd5e1; border: 1px solid #334155;
                padding: 0 20px; border-radius: 8px; font-weight: 600; font-size: 13px;
            }
            QPushButton:hover { background-color: #334155; color: #ffffff; }
        """)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Add Loan")
        save_btn.setFixedHeight(40)
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #f43f5e; color: white; font-weight: 700;
                padding: 0 24px; border-radius: 8px; border: none; font-size: 13px;
            }
            QPushButton:hover { background-color: #e11d48; }
        """)
        save_btn.clicked.connect(self.save)

        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        outer_layout.addLayout(btn_layout)

        self.update_emi_preview()

    def update_emi_preview(self):
        try:
            p_rs = float(self.principal_input.text().strip() or "0")
            p_paise = int(round(p_rs * 100))
        except ValueError:
            p_paise = 0

        rate = self.rate_input.value()
        tenure = self.tenure_input.value()

        if p_paise > 0 and tenure > 0:
            emi_paise = LoanService.calculate_emi_paise(p_paise, rate, tenure)
            total_repay = emi_paise * tenure
            interest_paise = total_repay - p_paise
            self.emi_preview_lbl.setText(f"Estimated Monthly EMI: ₹{emi_paise / 100:,.2f}")
            self.total_payable_lbl.setText(f"Total Repayment: ₹{total_repay / 100:,.0f}  |  Total Interest: ₹{interest_paise / 100:,.0f}")
        else:
            self.emi_preview_lbl.setText("Estimated Monthly EMI: ₹0.00")
            self.total_payable_lbl.setText("Total Repayment: ₹0.00  |  Total Interest: ₹0.00")

    def save(self):
        name = self.name_input.text().strip()
        lender = self.lender_input.text().strip()
        if not name or not lender:
            QMessageBox.warning(self, "Validation Error", "Loan name and lender are required.")
            return

        try:
            p_rs = float(self.principal_input.text().strip() or "0")
            if p_rs <= 0:
                raise ValueError()
            p_paise = int(round(p_rs * 100))
        except ValueError:
            QMessageBox.warning(self, "Validation Error", "Please enter a valid positive principal amount.")
            return

        rate = self.rate_input.value()
        tenure = self.tenure_input.value()
        member_id = self.member_combo.currentData()
        due_day = self.due_day_spin.value()
        notes = self.notes_input.text().strip() or None

        d = self.start_date_edit.date()
        s_date = date(d.year(), d.month(), d.day())

        success, msg, _ = LoanService.create_loan(
            loan_name=name,
            lender=lender,
            principal_amount_paise=p_paise,
            interest_rate_percent=rate,
            loan_start_date=s_date,
            tenure_months=tenure,
            family_member_id=member_id,
            emi_due_day=due_day,
            notes=notes
        )

        if success:
            self.accept()
        else:
            QMessageBox.critical(self, "Error", f"Failed to create loan: {msg}")


class LoanPaymentDialog(QDialog):
    def __init__(self, preselected_loan_id: Optional[int] = None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Record EMI Payment")
        fit_dialog_to_screen(self, 520, 520, min_w=460, min_h=420)
        self.setStyleSheet(LOAN_DIALOG_STYLE)

        outer_layout = QVBoxLayout(self)
        outer_layout.setSpacing(12)
        outer_layout.setContentsMargins(20, 18, 20, 18)

        title = QLabel("Record EMI Repayment")
        title.setStyleSheet("font-size: 18px; font-weight: 800; color: #10b981;")
        outer_layout.addWidget(title)

        form_body = QWidget()
        layout = QVBoxLayout(form_body)
        layout.setSpacing(11)
        layout.setContentsMargins(2, 2, 6, 2)

        # Select Loan
        layout.addWidget(QLabel("Active Loan *"))
        self.loan_combo = QComboBox()
        self.loan_combo.setFixedHeight(38)
        self.loans = LoanService.get_all_loans()
        for l in self.loans:
            self.loan_combo.addItem(f"{l.loan_name} ({l.lender}) - Outstanding: ₹{l.outstanding_principal_paise/100:,.2f}", l.id)
            if preselected_loan_id and l.id == preselected_loan_id:
                self.loan_combo.setCurrentIndex(self.loan_combo.count() - 1)
        self.loan_combo.currentIndexChanged.connect(self.on_loan_changed)
        layout.addWidget(self.loan_combo)

        # Payment Amount
        layout.addWidget(QLabel("Payment Amount (₹) *"))
        self.amount_input = QLineEdit()
        self.amount_input.setFixedHeight(38)
        self.amount_input.textChanged.connect(self.update_amortization_preview)
        layout.addWidget(self.amount_input)

        self.prepay_checkbox = QCheckBox("Extra Principal Prepayment only (100% reduces Principal Balance, ₹0 interest)")
        self.prepay_checkbox.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 600;")
        self.prepay_checkbox.stateChanged.connect(self.update_amortization_preview)
        layout.addWidget(self.prepay_checkbox)

        # Source Account
        layout.addWidget(QLabel("Payment Account *"))
        self.account_combo = QComboBox()
        self.account_combo.setFixedHeight(38)
        accounts = AccountService.get_all_accounts()
        for a in accounts:
            self.account_combo.addItem(f"{a.name} (Bal: ₹{a.current_balance_paise/100:,.2f})", a.id)
        layout.addWidget(self.account_combo)

        # Payment Date & Mode Row
        row1 = QHBoxLayout()
        row1.setSpacing(12)
        v1 = QVBoxLayout()
        v1.setSpacing(6)
        v1.addWidget(QLabel("Payment Date"))
        self.date_edit = FintechDatePicker(QDate.currentDate())
        v1.addWidget(self.date_edit)
        row1.addLayout(v1, 1)

        v2 = QVBoxLayout()
        v2.setSpacing(6)
        v2.addWidget(QLabel("Payment Mode"))
        self.mode_combo = QComboBox()
        self.mode_combo.setFixedHeight(38)
        self.mode_combo.addItems(["Auto Debit / ECS", "Bank Transfer", "UPI", "Cheque", "Cash"])
        v2.addWidget(self.mode_combo)
        row1.addLayout(v2, 1)
        layout.addLayout(row1)

        # Amortization Preview Box (isolated ID selector so borders/padding don't cascade!)
        self.amort_box = QFrame()
        self.amort_box.setObjectName("amortBox")
        self.amort_box.setStyleSheet("""
            QFrame#amortBox {
                background-color: #0f172a;
                border-radius: 10px;
                border: 1px solid #334155;
            }
            QFrame#amortBox QLabel {
                border: none;
                padding: 0px;
                background: transparent;
            }
        """)
        amort_lay = QVBoxLayout(self.amort_box)
        amort_lay.setContentsMargins(14, 12, 14, 12)
        amort_lay.setSpacing(4)
        self.principal_split_lbl = QLabel("Principal Reduction: ₹0.00")
        self.principal_split_lbl.setStyleSheet("color: #10b981; font-weight: 700; font-size: 13px;")
        self.excess_split_lbl = QLabel("Excess Principal Reduction: ₹0.00")
        self.excess_split_lbl.setStyleSheet("color: #2dd4bf; font-weight: 600; font-size: 12px;")
        self.excess_split_lbl.setVisible(False)
        self.interest_split_lbl = QLabel("Interest Expense: ₹0.00")
        self.interest_split_lbl.setStyleSheet("color: #f43f5e; font-weight: 700; font-size: 13px;")
        self.new_balance_lbl = QLabel("New Balance Principal: ₹0.00")
        self.new_balance_lbl.setStyleSheet("color: #38bdf8; font-size: 12px; font-weight: 600;")
        amort_lay.addWidget(self.principal_split_lbl)
        amort_lay.addWidget(self.excess_split_lbl)
        amort_lay.addWidget(self.interest_split_lbl)
        amort_lay.addWidget(self.new_balance_lbl)
        layout.addWidget(self.amort_box)

        # Reference
        layout.addWidget(QLabel("Transaction Reference / UTR"))
        self.ref_input = QLineEdit()
        self.ref_input.setFixedHeight(38)
        self.ref_input.setPlaceholderText("e.g. UTR123456789")
        layout.addWidget(self.ref_input)
        layout.addStretch(1)

        outer_layout.addWidget(make_dialog_scroll_area(form_body), stretch=1)

        # Buttons (Pinned bottom)
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(40)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b; color: #cbd5e1; border: 1px solid #334155;
                padding: 0 20px; border-radius: 8px; font-weight: 600; font-size: 13px;
            }
            QPushButton:hover { background-color: #334155; color: #ffffff; }
        """)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Confirm Payment")
        save_btn.setFixedHeight(40)
        save_btn.setStyleSheet("""
            QPushButton {
                background-color: #10b981; color: white; font-weight: 700;
                padding: 0 24px; border-radius: 8px; border: none; font-size: 13px;
            }
            QPushButton:hover { background-color: #059669; }
        """)
        save_btn.clicked.connect(self.save)

        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        outer_layout.addLayout(btn_layout)

        self.on_loan_changed()

    def on_loan_changed(self):
        loan_id = self.loan_combo.currentData()
        target_loan = next((l for l in self.loans if l.id == loan_id), None)
        if target_loan:
            self.amount_input.setText(str(target_loan.emi_amount_paise / 100))
        self.update_amortization_preview()

    def update_amortization_preview(self):
        loan_id = self.loan_combo.currentData()
        target_loan = next((l for l in self.loans if l.id == loan_id), None)
        if not target_loan:
            return

        try:
            amt_rs = float(self.amount_input.text().strip() or "0")
            amt_paise = int(round(amt_rs * 100))
        except ValueError:
            amt_paise = 0

        is_prepay = self.prepay_checkbox.isChecked()
        if is_prepay:
            interest_paise = 0
            principal_paise = amt_paise
            excess_paise = amt_paise
        else:
            monthly_rate = (target_loan.interest_rate_percent / 100.0) / 12.0
            interest_paise = int(round(target_loan.outstanding_principal_paise * monthly_rate))
            interest_paise = min(interest_paise, amt_paise)
            principal_paise = max(0, amt_paise - interest_paise)
            excess_paise = max(0, amt_paise - target_loan.emi_amount_paise)

        new_balance = max(0, target_loan.outstanding_principal_paise - principal_paise)

        self.principal_split_lbl.setText(f"Principal Reduction: ₹{principal_paise / 100:,.2f}")
        if excess_paise > 0:
            self.excess_split_lbl.setText(f"Excess → Principal Reduction: +₹{excess_paise / 100:,.2f}")
            self.excess_split_lbl.setVisible(True)
        else:
            self.excess_split_lbl.setVisible(False)
        self.interest_split_lbl.setText(f"Interest Expense: ₹{interest_paise / 100:,.2f}")
        self.new_balance_lbl.setText(f"New Balance Principal: ₹{new_balance / 100:,.2f}")

    def save(self):
        loan_id = self.loan_combo.currentData()
        if not loan_id:
            QMessageBox.warning(self, "Validation Error", "No loan selected.")
            return

        acc_id = self.account_combo.currentData()
        if not acc_id:
            QMessageBox.warning(self, "Validation Error", "Please select a payment account.")
            return

        try:
            amt_rs = float(self.amount_input.text().strip() or "0")
            if amt_rs <= 0:
                raise ValueError()
            amt_paise = int(round(amt_rs * 100))
        except ValueError:
            QMessageBox.warning(self, "Validation Error", "Please enter a valid positive payment amount.")
            return

        d = self.date_edit.date()
        p_date = date(d.year(), d.month(), d.day())
        mode = self.mode_combo.currentText()
        ref = self.ref_input.text().strip() or None

        success, msg = LoanService.record_emi_payment(
            loan_id=loan_id,
            amount_paise=amt_paise,
            payment_date=p_date,
            account_id=acc_id,
            payment_method=mode,
            reference=ref,
            is_prepayment=self.prepay_checkbox.isChecked(),
        )

        if success:
            self.accept()
        else:
            QMessageBox.critical(self, "Error", f"Failed to record payment: {msg}")
