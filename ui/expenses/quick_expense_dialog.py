"""
Quick Expense Entry Dialog:
Ultra-fast expense recording with preset amounts, keyboard navigation,
clean 2-column cell display, and instant category + account assignment.
"""
from datetime import date
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QComboBox, QPushButton, QMessageBox, QWidget, QFrame, QCheckBox,
    QScrollArea, QSizePolicy
)
from PySide6.QtCore import Qt
from core.expense_service import ExpenseService
from core.category_service import CategoryService
from core.accounting_service import AccountService
from core.family_service import FamilyService
from core.financial_utils import inr_to_paise
from config.constants import ExpenseKind
from ui.dialog_helper import fit_dialog_to_screen

FIELD_LABEL_STYLE = "font-size: 12px; font-weight: 600; color: #94a3b8; margin-bottom: 2px;"

INPUT_STYLE = """
    QLineEdit, QComboBox {
        background-color: #111827;
        color: #f8fafc;
        border: 1px solid #334155;
        border-radius: 8px;
        padding: 6px 12px;
        font-size: 13px;
        min-height: 22px;
    }
    QLineEdit:focus, QComboBox:focus {
        border: 1px solid #14b8a6;
        background-color: #0b1120;
    }
    QComboBox::drop-down {
        border: none;
        width: 20px;
    }
"""

class QuickExpenseDialog(QDialog):
    def __init__(self, expense_kind: str = ExpenseKind.DAILY.value, parent=None):
        super().__init__(parent)
        self.expense_kind = expense_kind
        is_occasional = (self.expense_kind == ExpenseKind.OCCASIONAL.value)
        self.setWindowTitle(f"⚡ Quick Expense Entry - {'Occasional / Other' if is_occasional else 'Daily'}")
        fit_dialog_to_screen(self, 620, 560, min_w=540, min_h=440)
        self.setStyleSheet(INPUT_STYLE)
        self.init_ui()

    def _build_combo_with_other(self, label_text: str, combo: QComboBox, placeholder: str):
        cell = QWidget()
        cell.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        c_lay = QVBoxLayout(cell)
        c_lay.setContentsMargins(0, 0, 0, 0)
        c_lay.setSpacing(6)
        c_lay.setAlignment(Qt.AlignTop)

        lbl = QLabel(label_text)
        lbl.setFixedHeight(18)
        lbl.setStyleSheet(FIELD_LABEL_STYLE)
        combo.setFixedHeight(38)
        combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        combo.setMinimumContentsLength(12)
        c_lay.addWidget(lbl)
        c_lay.addWidget(combo)

        # Custom expandable frame with fixed vertical space so it never crushes or overlaps
        custom_frame = QWidget()
        custom_frame.setFixedHeight(74)
        custom_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        cf_lay = QVBoxLayout(custom_frame)
        cf_lay.setContentsMargins(0, 6, 0, 2)
        cf_lay.setSpacing(6)

        line_edit = QLineEdit()
        line_edit.setPlaceholderText(placeholder)
        line_edit.setFixedHeight(36)
        line_edit.setStyleSheet("""
            QLineEdit {
                background-color: #0f172a;
                color: #f8fafc;
                border: 1px solid #14b8a6;
                border-radius: 6px;
                padding: 4px 10px;
                font-size: 12px;
            }
            QLineEdit:focus {
                border: 1px solid #2dd4bf;
                background-color: #0b1120;
            }
        """)

        master_cb = QCheckBox("Add to Master list (dropdown)")
        master_cb.setChecked(True)
        master_cb.setFixedHeight(22)
        master_cb.setCursor(Qt.PointingHandCursor)
        master_cb.setStyleSheet("""
            QCheckBox {
                color: #2dd4bf;
                font-size: 11px;
                font-weight: 600;
            }
        """)

        def on_cb_toggled(checked):
            if checked:
                master_cb.setText("Add to Master list (dropdown)")
                master_cb.setStyleSheet("QCheckBox { color: #2dd4bf; font-size: 11px; font-weight: 600; }")
            else:
                master_cb.setText("Just an entry (one-off only)")
                master_cb.setStyleSheet("QCheckBox { color: #94a3b8; font-size: 11px; font-weight: 600; }")

        master_cb.toggled.connect(on_cb_toggled)

        cf_lay.addWidget(line_edit)
        cf_lay.addWidget(master_cb)
        custom_frame.setVisible(False)
        c_lay.addWidget(custom_frame)

        def on_combo_changed():
            is_other = (combo.currentData() == "__OTHER__")
            custom_frame.setVisible(is_other)
            if is_other:
                line_edit.setFocus()
                # Gently expand only within available screen bounds; QScrollArea handles the rest
                avail_h = self.screen().availableGeometry().height() if self.screen() else 700
                target_h = min(630, max(440, avail_h - 68))
                if self.height() < target_h:
                    self.resize(self.width(), target_h)

        combo.currentIndexChanged.connect(on_combo_changed)
        return cell, line_edit, master_cb, custom_frame

    def init_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(20, 18, 20, 18)
        outer_layout.setSpacing(12)

        # Header (Pinned top)
        header_wrap = QWidget()
        header_layout = QVBoxLayout(header_wrap)
        header_layout.setContentsMargins(4, 0, 4, 2)
        header_layout.setSpacing(2)

        header_title = QLabel("⚡ Quick Expense Entry")
        header_title.setStyleSheet("font-size: 17px; font-weight: 800; color: #2dd4bf;")
        header_layout.addWidget(header_title)

        header_sub = QLabel("Record everyday out-of-pocket or occasional expenses in seconds")
        header_sub.setStyleSheet("font-size: 12px; color: #64748b; font-weight: 500;")
        header_layout.addWidget(header_sub)
        outer_layout.addWidget(header_wrap)

        # Scrollable form body so expanding custom boxes NEVER crush or overlap rows
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        form_body = QWidget()
        form_body.setStyleSheet("background-color: transparent;")
        root_layout = QVBoxLayout(form_body)
        root_layout.setSpacing(14)
        root_layout.setContentsMargins(4, 4, 6, 4)

        # Row 1: Expense Classification (2 Columns)
        row1 = QHBoxLayout()
        row1.setSpacing(12)

        col_type = QVBoxLayout()
        col_type.setSpacing(4)
        lbl_type = QLabel("Expense Type:")
        lbl_type.setStyleSheet(FIELD_LABEL_STYLE)
        col_type.addWidget(lbl_type)
        self.kind_combo = QComboBox()
        self.kind_combo.setFixedHeight(38)
        self.kind_combo.setCursor(Qt.PointingHandCursor)
        self.kind_combo.addItem("Daily Expense", ExpenseKind.DAILY.value)
        self.kind_combo.addItem("Occasional / Other Expense", ExpenseKind.OCCASIONAL.value)
        if self.expense_kind == ExpenseKind.OCCASIONAL.value:
            self.kind_combo.setCurrentIndex(1)
        else:
            self.kind_combo.setCurrentIndex(0)
        self.kind_combo.currentIndexChanged.connect(self.on_kind_changed)
        col_type.addWidget(self.kind_combo)
        row1.addLayout(col_type, stretch=1)

        col_event = QVBoxLayout()
        col_event.setSpacing(4)
        self.event_lbl = QLabel("Event / Occasion (Optional):")
        self.event_lbl.setStyleSheet(FIELD_LABEL_STYLE)
        col_event.addWidget(self.event_lbl)
        self.event_input = QLineEdit()
        self.event_input.setFixedHeight(38)
        self.event_input.setPlaceholderText("e.g. Goa Trip, Diwali, Wedding")
        col_event.addWidget(self.event_input)
        row1.addLayout(col_event, stretch=1)

        root_layout.addLayout(row1)

        # Row 2: Amount Hero Cell
        amt_wrap = QVBoxLayout()
        amt_wrap.setSpacing(4)
        amt_lbl = QLabel("Amount (₹) *")
        amt_lbl.setStyleSheet(FIELD_LABEL_STYLE)
        amt_wrap.addWidget(amt_lbl)

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("0.00")
        self.amount_input.setFixedHeight(46)
        self.amount_input.setStyleSheet("""
            QLineEdit {
                font-size: 22px;
                font-weight: 700;
                color: #2dd4bf;
                background-color: #111827;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 4px 14px;
            }
            QLineEdit:focus {
                border: 1px solid #14b8a6;
                background-color: #0b1120;
            }
        """)
        amt_wrap.addWidget(self.amount_input)
        root_layout.addLayout(amt_wrap)

        # Row 3: Preset Amount Quick Chips
        chips_layout = QHBoxLayout()
        chips_layout.setSpacing(6)
        presets = [50, 100, 200, 500, 1000, 2000, 5000]
        for p in presets:
            btn = QPushButton(f"₹{p:,}")
            btn.setFixedHeight(30)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet("""
                QPushButton {
                    background-color: #1e293b;
                    color: #94a3b8;
                    border: 1px solid #334155;
                    border-radius: 6px;
                    font-size: 11px;
                    font-weight: 600;
                    padding: 0 4px;
                }
                QPushButton:hover {
                    background-color: #0f766e;
                    color: #ffffff;
                    border-color: #14b8a6;
                }
            """)
            btn.clicked.connect(lambda _, val=p: self.set_amount(val))
            chips_layout.addWidget(btn)
        root_layout.addLayout(chips_layout)

        # Row 4: Title / Merchant Description
        title_wrap = QVBoxLayout()
        title_wrap.setSpacing(4)
        title_lbl = QLabel("Title / Merchant *")
        title_lbl.setStyleSheet(FIELD_LABEL_STYLE)
        title_wrap.addWidget(title_lbl)

        self.title_input = QLineEdit()
        self.title_input.setFixedHeight(38)
        self.title_input.setPlaceholderText("e.g. Tea, Fuel, Vegetables, Snacks, Hotel, Hand Loan")
        title_wrap.addWidget(self.title_input)
        root_layout.addLayout(title_wrap)

        # Row 5: Category & Account (2 Columns)
        row5 = QHBoxLayout()
        row5.setSpacing(12)

        self.cat_combo = QComboBox()
        self.cat_combo.setCursor(Qt.PointingHandCursor)
        self.cat_combo.setFixedHeight(38)
        for cat in CategoryService.get_all_categories():
            self.cat_combo.addItem(cat.name, cat.id)
        self.cat_combo.addItem("➕ Other (Custom Category)...", "__OTHER__")
        col_cat, self.custom_cat_input, self.custom_cat_cb, self.custom_cat_frame = self._build_combo_with_other(
            "Category *", self.cat_combo, "Enter custom category name"
        )
        row5.addWidget(col_cat, stretch=1)

        self.acc_combo = QComboBox()
        self.acc_combo.setCursor(Qt.PointingHandCursor)
        self.acc_combo.setFixedHeight(38)
        for acc in AccountService.get_all_accounts():
            self.acc_combo.addItem(f"{acc.name} ({acc.account_type})", acc.id)
        self.acc_combo.addItem("➕ Other (Custom Account)...", "__OTHER__")
        col_acc, self.custom_acc_input, self.custom_acc_cb, self.custom_acc_frame = self._build_combo_with_other(
            "Paid From Account *", self.acc_combo, "Enter custom account name"
        )
        row5.addWidget(col_acc, stretch=1)

        root_layout.addLayout(row5)

        # Row 6: Paid By & Payment Method (2 Columns)
        row6 = QHBoxLayout()
        row6.setSpacing(12)

        self.payer_combo = QComboBox()
        self.payer_combo.setCursor(Qt.PointingHandCursor)
        self.payer_combo.setFixedHeight(38)
        for m in FamilyService.get_all_members():
            self.payer_combo.addItem(f"{m.name} ({m.relation_type})", m.id)
        self.payer_combo.addItem("➕ Other (Custom Person)...", "__OTHER__")
        col_payer, self.custom_payer_input, self.custom_payer_cb, self.custom_payer_frame = self._build_combo_with_other(
            "Paid By *", self.payer_combo, "Enter custom person name"
        )
        row6.addWidget(col_payer, stretch=1)

        col_pm = QWidget()
        col_pm.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        col_pm_lay = QVBoxLayout(col_pm)
        col_pm_lay.setContentsMargins(0, 0, 0, 0)
        col_pm_lay.setSpacing(6)
        col_pm_lay.setAlignment(Qt.AlignTop)
        pm_lbl = QLabel("Payment Method")
        pm_lbl.setFixedHeight(18)
        pm_lbl.setStyleSheet(FIELD_LABEL_STYLE)
        col_pm_lay.addWidget(pm_lbl)
        self.pm_combo = QComboBox()
        self.pm_combo.setCursor(Qt.PointingHandCursor)
        self.pm_combo.setFixedHeight(38)
        self.pm_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.pm_combo.setMinimumContentsLength(12)
        self.pm_combo.addItems(["Cash", "UPI", "Debit Card", "Credit Card", "Net Banking", "Wallet", "Other"])
        col_pm_lay.addWidget(self.pm_combo)
        row6.addWidget(col_pm, stretch=1)

        root_layout.addLayout(row6)
        root_layout.addStretch(1)

        scroll.setWidget(form_body)
        outer_layout.addWidget(scroll, stretch=1)

        # Save Button (Pinned bottom)
        save_btn = QPushButton("Save Instantly (Enter)")
        save_btn.setFixedHeight(44)
        save_btn.setCursor(Qt.PointingHandCursor)
        save_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0f766e, stop:1 #14b8a6);
                color: #ffffff;
                font-weight: 700;
                font-size: 14px;
                border: 1px solid #2dd4bf;
                border-radius: 8px;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #14b8a6, stop:1 #2dd4bf);
                color: #0f172a;
            }
        """)
        save_btn.clicked.connect(self.save)
        self.amount_input.returnPressed.connect(self.save)
        self.title_input.returnPressed.connect(self.save)
        self.custom_cat_input.returnPressed.connect(self.save)
        self.custom_acc_input.returnPressed.connect(self.save)
        self.custom_payer_input.returnPressed.connect(self.save)
        outer_layout.addWidget(save_btn)

        # Initial state for event input
        self.on_kind_changed(self.kind_combo.currentIndex())

    def on_kind_changed(self, idx: int):
        is_occasional = (idx == 1)
        self.event_input.setEnabled(is_occasional)
        if is_occasional:
            self.event_lbl.setText("Event / Occasion (Optional):")
            self.event_input.setPlaceholderText("e.g. Goa Trip, Diwali, Wedding")
            self.event_input.setStyleSheet("background-color: #111827; color: #f8fafc;")
        else:
            self.event_lbl.setText("Event / Occasion:")
            self.event_input.setPlaceholderText("Regular daily living expense")
            self.event_input.setStyleSheet("background-color: #0f172a; color: #475569;")

    def set_amount(self, val: int):
        self.amount_input.setText(str(val))
        self.title_input.setFocus()

    def save(self):
        title = self.title_input.text().strip()
        if not title:
            title = "Quick Expense"

        try:
            amt_text = self.amount_input.text().strip()
            if not amt_text:
                raise ValueError()
            amt_paise = inr_to_paise(float(amt_text))
            if amt_paise <= 0:
                raise ValueError()
        except ValueError:
            QMessageBox.warning(self, "Validation", "Please enter a valid positive amount")
            return

        # 1. Resolve Category
        cat_id = self.cat_combo.currentData()
        if cat_id == "__OTHER__":
            cat_name = self.custom_cat_input.text().strip()
            if not cat_name:
                QMessageBox.warning(self, "Validation", "Please enter a name for the custom category.")
                self.custom_cat_input.setFocus()
                return
            add_master = self.custom_cat_cb.isChecked()
            ok, err_msg, cat_obj = CategoryService.create_category(name=cat_name, is_active=add_master)
            if not ok or not cat_obj:
                QMessageBox.warning(self, "Error", f"Failed to create category: {err_msg}")
                return
            cat_id = cat_obj.id
            if add_master:
                insert_idx = max(0, self.cat_combo.count() - 1)
                self.cat_combo.insertItem(insert_idx, cat_obj.name, cat_obj.id)
                self.cat_combo.blockSignals(True)
                self.cat_combo.setCurrentIndex(insert_idx)
                self.cat_combo.blockSignals(False)
                self.custom_cat_frame.setVisible(False)
        elif not cat_id:
            QMessageBox.warning(self, "Validation", "Please select an expense category.")
            return

        # 2. Resolve Account
        acc_id = self.acc_combo.currentData()
        if acc_id == "__OTHER__":
            acc_name = self.custom_acc_input.text().strip()
            if not acc_name:
                QMessageBox.warning(self, "Validation", "Please enter a name for the custom payment account.")
                self.custom_acc_input.setFocus()
                return
            add_master = self.custom_acc_cb.isChecked()
            ok, err_msg, acc_obj = AccountService.create_account(
                name=acc_name,
                account_type="Other",
                is_active=add_master
            )
            if not ok or not acc_obj:
                QMessageBox.warning(self, "Error", f"Failed to create account: {err_msg}")
                return
            acc_id = acc_obj.id
            if add_master:
                insert_idx = max(0, self.acc_combo.count() - 1)
                self.acc_combo.insertItem(insert_idx, f"{acc_obj.name} ({acc_obj.account_type})", acc_obj.id)
                self.acc_combo.blockSignals(True)
                self.acc_combo.setCurrentIndex(insert_idx)
                self.acc_combo.blockSignals(False)
                self.custom_acc_frame.setVisible(False)
        elif not acc_id:
            QMessageBox.warning(self, "Validation", "Please select a payment account.")
            return

        # 3. Resolve Paid By
        payer_id = self.payer_combo.currentData()
        if payer_id == "__OTHER__":
            payer_name = self.custom_payer_input.text().strip()
            if not payer_name:
                QMessageBox.warning(self, "Validation", "Please enter a name for the custom payer.")
                self.custom_payer_input.setFocus()
                return
            add_master = self.custom_payer_cb.isChecked()
            ok, err_msg, mem_obj = FamilyService.add_family_member(
                name=payer_name,
                relation_type="Other",
                is_active=add_master
            )
            if not ok or not mem_obj:
                QMessageBox.warning(self, "Error", f"Failed to add person: {err_msg}")
                return
            payer_id = mem_obj.id
            if add_master:
                insert_idx = max(0, self.payer_combo.count() - 1)
                self.payer_combo.insertItem(insert_idx, f"{mem_obj.name} ({mem_obj.relation_type})", mem_obj.id)
                self.payer_combo.blockSignals(True)
                self.payer_combo.setCurrentIndex(insert_idx)
                self.payer_combo.blockSignals(False)
                self.custom_payer_frame.setVisible(False)
        elif not payer_id:
            QMessageBox.warning(self, "Validation", "Please select who paid for this expense.")
            return

        kind = self.kind_combo.currentData() or self.expense_kind
        pm = self.pm_combo.currentText()
        event = self.event_input.text().strip() if (kind == ExpenseKind.OCCASIONAL.value and hasattr(self, "event_input")) else None

        ok, msg, _ = ExpenseService.record_expense(
            title=title,
            amount_paise=amt_paise,
            transaction_date=date.today(),
            account_id=acc_id,
            paid_by_member_id=payer_id,
            expense_for_member_id=payer_id,
            category_id=cat_id,
            payment_method=pm,
            expense_kind=kind,
            event_name=event
        )
        if ok:
            self.accept()
        else:
            QMessageBox.critical(self, "Error", f"Failed to record expense: {msg}")
