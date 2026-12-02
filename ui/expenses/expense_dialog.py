"""
Quick Expense Entry and Full Expense Management Dialog
"""
from datetime import date
from typing import Optional
from pathlib import Path
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, 
    QComboBox, QPushButton, QDateEdit, QMessageBox, QFrame,
    QScrollArea, QGridLayout, QWidget, QFileDialog, QCheckBox, QSizePolicy
)
from PySide6.QtCore import Qt, QDate
from core.expense_service import ExpenseService
from core.category_service import CategoryService
from core.family_service import FamilyService
from core.accounting_service import AccountService
from core.attachment_service import AttachmentService
from core.financial_utils import inr_to_paise
from config.constants import ExpenseKind
from ui.dialog_helper import fit_dialog_to_screen
from ui.widgets.datepicker import FintechDatePicker


class ExpenseEntryDialog(QDialog):
    def __init__(self, expense_kind: str = ExpenseKind.DAILY.value, expense=None, parent=None):
        super().__init__(parent)
        self.expense_kind = expense_kind
        self.expense = expense
        self.is_edit = expense is not None
        self.selected_attachment_path: Optional[Path] = None
        action_word = "Edit" if self.is_edit else "Add"
        kind_name = "Occasional Expense" if expense_kind == ExpenseKind.OCCASIONAL.value else "Daily Expense"
        self.setWindowTitle(f"{action_word} {kind_name}")
        fit_dialog_to_screen(self, 700, 580, min_w=560, min_h=440)
        self.setStyleSheet("""
            QDialog {
                background-color: #0b1120;
                color: #f8fafc;
                font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
            }
            QLineEdit, QComboBox, QDateEdit {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 6px;
                padding: 0px 12px;
                color: #f8fafc;
                font-size: 13px;
            }
            QLineEdit:focus, QComboBox:focus, QDateEdit:focus {
                border: 1px solid #00d2aa;
                background-color: #162032;
            }
            QComboBox::drop-down {
                border: none;
                width: 24px;
            }
            QComboBox QAbstractItemView {
                background-color: #1e293b;
                color: #f8fafc;
                selection-background-color: #00d2aa;
                selection-color: #0b1120;
                border: 1px solid #334155;
            }
        """)

        self.init_ui()
        if self.is_edit:
            self.populate_existing_data()

    def _build_combo_with_other(self, label_text: str, combo: QComboBox, placeholder: str):
        cell = QWidget()
        cell.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        c_lay = QVBoxLayout(cell)
        c_lay.setContentsMargins(0, 0, 0, 0)
        c_lay.setSpacing(6)
        c_lay.setAlignment(Qt.AlignTop)

        lbl = QLabel(label_text)
        lbl.setFixedHeight(16)
        lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 700; letter-spacing: 0.5px; text-transform: uppercase;")
        combo.setFixedHeight(38)
        c_lay.addWidget(lbl)
        c_lay.addWidget(combo)

        # Custom expandable frame with fixed vertical space so controls never compress or overlap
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
            cell.updateGeometry()

        combo.currentIndexChanged.connect(on_combo_changed)
        return cell, line_edit, master_cb, custom_frame

    def init_ui(self):
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(14)

        # Header Title
        top_bar = QVBoxLayout()
        top_bar.setSpacing(4)
        action_word = "Edit" if self.is_edit else "Add"
        kind_name = "Occasional Expense" if self.expense_kind == ExpenseKind.OCCASIONAL.value else "Daily Expense"
        header_lbl = QLabel(f"{action_word} {kind_name}")
        header_lbl.setStyleSheet("font-size: 18px; font-weight: 700; color: #38bdf8;")
        sub_lbl = QLabel("Record and categorize spending with automatic double-entry ledger reconciliation")
        sub_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        top_bar.addWidget(header_lbl)
        top_bar.addWidget(sub_lbl)
        main_layout.addLayout(top_bar)

        # Scrollable form container so no compression occurs
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.NoFrame)
        scroll_area.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        form_card = QFrame()
        form_card.setObjectName("formCard")
        form_card.setStyleSheet("""
            QFrame#formCard {
                background-color: #111827;
                border-radius: 10px;
                border: 1px solid #1e293b;
            }
        """)
        f_lay = QVBoxLayout(form_card)
        f_lay.setContentsMargins(18, 18, 18, 18)
        f_lay.setSpacing(14)

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(14)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        def make_field_cell(label_text: str, widget: QWidget) -> QWidget:
            cell = QWidget()
            c_lay = QVBoxLayout(cell)
            c_lay.setContentsMargins(0, 0, 0, 0)
            c_lay.setSpacing(6)
            c_lay.setAlignment(Qt.AlignTop)
            lbl = QLabel(label_text)
            lbl.setFixedHeight(16)
            lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 700; letter-spacing: 0.5px; text-transform: uppercase;")
            widget.setFixedHeight(38)
            c_lay.addWidget(lbl)
            c_lay.addWidget(widget)
            return cell

        r = 0

        # Title / Item (Full Width)
        self.title_input = QLineEdit()
        self.title_input.setPlaceholderText("e.g. Petrol, Groceries, Dinner, Clothes")
        grid.addWidget(make_field_cell("Title / Item *", self.title_input), r, 0, 1, 2)
        r += 1

        # Amount & Date
        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("0.00")
        grid.addWidget(make_field_cell("Amount (₹) *", self.amount_input), r, 0)

        self.date_edit = FintechDatePicker()
        grid.addWidget(make_field_cell("Date *", self.date_edit), r, 1)
        r += 1

        # Event / Project (If occasional)
        if self.expense_kind == ExpenseKind.OCCASIONAL.value:
            self.event_input = QLineEdit()
            self.event_input.setPlaceholderText("e.g. Diwali 2026, Home Renovation, Goa Trip")
            grid.addWidget(make_field_cell("Event / Project / Occasion", self.event_input), r, 0, 1, 2)
            r += 1
        else:
            self.event_input = None

        # Category & Subcategory
        self.category_combo = QComboBox()
        self.category_combo.currentIndexChanged.connect(self.on_category_changed)
        cat_cell, self.custom_cat_input, self.custom_cat_cb, self.custom_cat_frame = self._build_combo_with_other(
            "Category *", self.category_combo, "Enter custom category name"
        )
        grid.addWidget(cat_cell, r, 0)

        self.subcategory_combo = QComboBox()
        grid.addWidget(make_field_cell("Subcategory", self.subcategory_combo), r, 1)
        r += 1

        # Paid From Account & Payment Method
        self.account_combo = QComboBox()
        acc_cell, self.custom_acc_input, self.custom_acc_cb, self.custom_acc_frame = self._build_combo_with_other(
            "Paid From Account *", self.account_combo, "Enter custom account name"
        )
        grid.addWidget(acc_cell, r, 0)

        self.pm_combo = QComboBox()
        self.pm_combo.addItems(["Cash", "UPI", "Debit Card", "Credit Card", "Net Banking", "Wallet", "Other"])
        grid.addWidget(make_field_cell("Payment Method *", self.pm_combo), r, 1)
        r += 1

        # Paid By & Expense For (Beneficiary)
        self.paid_by_combo = QComboBox()
        payer_cell, self.custom_payer_input, self.custom_payer_cb, self.custom_payer_frame = self._build_combo_with_other(
            "Paid By (Family Member) *", self.paid_by_combo, "Enter custom person name"
        )
        grid.addWidget(payer_cell, r, 0)

        self.expense_for_combo = QComboBox()
        for_cell, self.custom_for_input, self.custom_for_cb, self.custom_for_frame = self._build_combo_with_other(
            "Expense For (Beneficiary) *", self.expense_for_combo, "Enter custom beneficiary name"
        )
        grid.addWidget(for_cell, r, 1)
        r += 1

        # Merchant & Reference
        self.merch_input = QLineEdit()
        self.merch_input.setPlaceholderText("Optional shop or vendor name")
        grid.addWidget(make_field_cell("Merchant / Shop", self.merch_input), r, 0)

        self.ref_input = QLineEdit()
        self.ref_input.setPlaceholderText("Optional transaction ID / UPI ref")
        grid.addWidget(make_field_cell("Ref / UPI No", self.ref_input), r, 1)
        r += 1

        # Notes / Remarks (Optional)
        self.notes_input = QLineEdit()
        self.notes_input.setPlaceholderText("Optional notes or description")
        grid.addWidget(make_field_cell("Notes / Remarks (Optional)", self.notes_input), r, 0, 1, 2)
        r += 1

        # Bill Image / Attachment Section
        attach_card = QFrame()
        attach_card.setFixedHeight(44)
        attach_card.setStyleSheet("background-color: #0f172a; border: 1px solid #334155; border-radius: 6px;")
        a_lay = QHBoxLayout(attach_card)
        a_lay.setContentsMargins(12, 0, 12, 0)
        self.attach_lbl = QLabel("No bill attached")
        self.attach_lbl.setStyleSheet("color: #94a3b8; font-size: 12px;")
        a_lay.addWidget(self.attach_lbl)
        a_lay.addStretch()
        attach_btn = QPushButton("📎 Attach Bill Photo")
        attach_btn.setFixedHeight(30)
        attach_btn.setStyleSheet("""
            QPushButton {
                background-color: #334155; color: #f8fafc; border-radius: 5px;
                padding: 0 12px; font-size: 12px; font-weight: 600; border: none;
            }
            QPushButton:hover { background-color: #475569; }
        """)
        attach_btn.clicked.connect(self.browse_attachment)
        a_lay.addWidget(attach_btn)
        grid.addWidget(make_field_cell("Receipt / Document Attachment", attach_card), r, 0, 1, 2)

        f_lay.addLayout(grid)
        f_lay.addStretch(1)

        scroll_area.setWidget(form_card)
        main_layout.addWidget(scroll_area, stretch=1)

        # Bottom Pinned Buttons
        btn_box = QHBoxLayout()
        btn_box.setSpacing(12)
        btn_box.setContentsMargins(0, 6, 0, 0)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(40)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #334155; color: #f8fafc; font-weight: 600;
                padding: 0 20px; border-radius: 6px; border: none; font-size: 13px;
            }
            QPushButton:hover { background-color: #475569; }
        """)
        cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("Save Expense" if not self.is_edit else "Update Expense")
        self.save_btn.setFixedHeight(40)
        self.save_btn.setStyleSheet("""
            QPushButton {
                background-color: #00d2aa; color: #0b1120; font-weight: 700;
                padding: 0 24px; border-radius: 6px; border: none; font-size: 13px;
            }
            QPushButton:hover { background-color: #20e3b2; }
        """)
        self.save_btn.clicked.connect(self.save)

        btn_box.addStretch()
        btn_box.addWidget(cancel_btn)
        btn_box.addWidget(self.save_btn)
        main_layout.addLayout(btn_box)

        self.load_dropdown_data()

    def load_dropdown_data(self):
        # 1. Categories
        categories = CategoryService.get_all_categories()
        self.category_combo.clear()
        for cat in categories:
            self.category_combo.addItem(cat.name, cat.id)
        self.category_combo.addItem("➕ Other (Custom Category)...", "__OTHER__")

        # 2. Accounts
        accounts = AccountService.get_all_accounts()
        self.account_combo.clear()
        for acc in accounts:
            self.account_combo.addItem(f"{acc.name} ({acc.account_type})", acc.id)
        if self.is_edit and self.expense and hasattr(self.expense, "account") and self.expense.account:
            if self.account_combo.findData(self.expense.account_id) < 0:
                self.account_combo.insertItem(0, f"{self.expense.account.name} ({self.expense.account.account_type})", self.expense.account_id)
        self.account_combo.addItem("➕ Other (Custom Account)...", "__OTHER__")

        # 3. Family Members
        members = FamilyService.get_all_members()
        self.paid_by_combo.clear()
        self.expense_for_combo.clear()
        for m in members:
            self.paid_by_combo.addItem(f"{m.name} ({m.relation_type})", m.id)
            self.expense_for_combo.addItem(f"{m.name} ({m.relation_type})", m.id)
        if self.is_edit and self.expense and hasattr(self.expense, "paid_by_member") and self.expense.paid_by_member:
            if self.paid_by_combo.findData(self.expense.paid_by_member_id) < 0:
                self.paid_by_combo.insertItem(0, f"{self.expense.paid_by_member.name} ({self.expense.paid_by_member.relation_type})", self.expense.paid_by_member_id)
        if self.is_edit and self.expense and hasattr(self.expense, "expense_for_member") and self.expense.expense_for_member:
            if self.expense_for_combo.findData(self.expense.expense_for_member_id) < 0:
                self.expense_for_combo.insertItem(0, f"{self.expense.expense_for_member.name} ({self.expense.expense_for_member.relation_type})", self.expense.expense_for_member_id)
        self.paid_by_combo.addItem("➕ Other (Custom Person)...", "__OTHER__")
        self.expense_for_combo.addItem("➕ Other (Custom Person)...", "__OTHER__")

        self.on_category_changed()

    def on_category_changed(self):
        cat_id = self.category_combo.currentData()
        self.subcategory_combo.clear()
        if cat_id:
            subcats = CategoryService.get_subcategories(cat_id)
            for sub in subcats:
                self.subcategory_combo.addItem(sub.name, sub.id)

    def browse_attachment(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Attach Bill or Receipt", "", "Documents & Images (*.jpg *.jpeg *.png *.pdf *.bmp)"
        )
        if file_path:
            self.selected_attachment_path = Path(file_path)
            self.attach_lbl.setText(f"Attached: {self.selected_attachment_path.name}")

    def populate_existing_data(self):
        if not self.expense:
            return
        self.title_input.setText(self.expense.title or "")
        self.amount_input.setText(f"{self.expense.amount_paise / 100:.2f}")
        if self.expense.transaction_date:
            d = self.expense.transaction_date
            self.date_edit.setDate(QDate(d.year, d.month, d.day))
        if self.event_input and hasattr(self.expense, "event_name") and self.expense.event_name:
            self.event_input.setText(self.expense.event_name)
        if hasattr(self.expense, "category_id") and self.expense.category_id:
            idx = self.category_combo.findData(self.expense.category_id)
            if idx >= 0:
                self.category_combo.setCurrentIndex(idx)
        if hasattr(self.expense, "account_id") and self.expense.account_id:
            idx = self.account_combo.findData(self.expense.account_id)
            if idx >= 0:
                self.account_combo.setCurrentIndex(idx)
        if hasattr(self.expense, "paid_by_member_id") and self.expense.paid_by_member_id:
            idx = self.paid_by_combo.findData(self.expense.paid_by_member_id)
            if idx >= 0:
                self.paid_by_combo.setCurrentIndex(idx)
        if hasattr(self.expense, "expense_for_member_id") and self.expense.expense_for_member_id:
            idx = self.expense_for_combo.findData(self.expense.expense_for_member_id)
            if idx >= 0:
                self.expense_for_combo.setCurrentIndex(idx)
        if hasattr(self.expense, "payment_method") and self.expense.payment_method:
            idx = self.pm_combo.findText(self.expense.payment_method)
            if idx >= 0:
                self.pm_combo.setCurrentIndex(idx)
        if hasattr(self.expense, "description") and self.expense.description and hasattr(self, "notes_input"):
            self.notes_input.setText(self.expense.description)
        if hasattr(self.expense, "reference_no") and self.expense.reference_no:
            self.ref_input.setText(self.expense.reference_no)

    def save(self):
        title = self.title_input.text().strip()
        amt_text = self.amount_input.text().strip()
        if not title:
            QMessageBox.warning(self, "Validation", "Title is required")
            return

        try:
            amt_paise = inr_to_paise(float(amt_text))
            if amt_paise <= 0:
                raise ValueError()
        except ValueError:
            QMessageBox.warning(self, "Validation", "Please enter a valid positive amount")
            return

        qdate = self.date_edit.date()
        txn_date = date(qdate.year(), qdate.month(), qdate.day())

        # 1. Resolve Category
        cat_id = self.category_combo.currentData()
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
                insert_idx = max(0, self.category_combo.count() - 1)
                self.category_combo.insertItem(insert_idx, cat_obj.name, cat_obj.id)
                self.category_combo.blockSignals(True)
                self.category_combo.setCurrentIndex(insert_idx)
                self.category_combo.blockSignals(False)
                self.custom_cat_frame.setVisible(False)
        elif not cat_id:
            QMessageBox.warning(self, "Validation", "Please select a category.")
            return

        # 2. Resolve Account
        account_id = self.account_combo.currentData()
        if account_id == "__OTHER__":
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
            account_id = acc_obj.id
            if add_master:
                insert_idx = max(0, self.account_combo.count() - 1)
                self.account_combo.insertItem(insert_idx, f"{acc_obj.name} ({acc_obj.account_type})", acc_obj.id)
                self.account_combo.blockSignals(True)
                self.account_combo.setCurrentIndex(insert_idx)
                self.account_combo.blockSignals(False)
                self.custom_acc_frame.setVisible(False)
        elif not account_id:
            QMessageBox.warning(self, "Validation", "Please select a payment account.")
            return

        # 3. Resolve Paid By
        paid_by_id = self.paid_by_combo.currentData()
        if paid_by_id == "__OTHER__":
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
            paid_by_id = mem_obj.id
            if add_master:
                insert_idx = max(0, self.paid_by_combo.count() - 1)
                self.paid_by_combo.insertItem(insert_idx, f"{mem_obj.name} ({mem_obj.relation_type})", mem_obj.id)
                self.paid_by_combo.blockSignals(True)
                self.paid_by_combo.setCurrentIndex(insert_idx)
                self.paid_by_combo.blockSignals(False)
                self.custom_payer_frame.setVisible(False)
        elif not paid_by_id:
            QMessageBox.warning(self, "Validation", "Please select who paid for this expense.")
            return

        # 4. Resolve Expense For (Beneficiary)
        expense_for_id = self.expense_for_combo.currentData()
        if expense_for_id == "__OTHER__":
            ben_name = self.custom_for_input.text().strip()
            if not ben_name:
                expense_for_id = paid_by_id
            else:
                add_master = self.custom_for_cb.isChecked()
                ok, err_msg, mem_obj = FamilyService.add_family_member(
                    name=ben_name,
                    relation_type="Other",
                    is_active=add_master
                )
                if ok and mem_obj:
                    expense_for_id = mem_obj.id
                    if add_master:
                        insert_idx = max(0, self.expense_for_combo.count() - 1)
                        self.expense_for_combo.insertItem(insert_idx, f"{mem_obj.name} ({mem_obj.relation_type})", mem_obj.id)
                        self.expense_for_combo.blockSignals(True)
                        self.expense_for_combo.setCurrentIndex(insert_idx)
                        self.expense_for_combo.blockSignals(False)
                        self.custom_for_frame.setVisible(False)
                else:
                    expense_for_id = paid_by_id
        elif not expense_for_id:
            expense_for_id = paid_by_id

        subcat_id = self.subcategory_combo.currentData()
        pm = self.pm_combo.currentText()
        merch = self.merch_input.text().strip() or None
        ref = self.ref_input.text().strip() or None
        event = self.event_input.text().strip() if self.event_input else None
        notes = self.notes_input.text().strip() or None if hasattr(self, "notes_input") else None

        if self.is_edit:
            ok, msg = ExpenseService.update_expense(
                expense_id=self.expense.id,
                title=title,
                amount_paise=amt_paise,
                transaction_date=txn_date,
                category_id=cat_id,
                account_id=account_id,
                paid_by_member_id=paid_by_id,
                expense_for_member_id=expense_for_id,
                payment_method=pm,
                event_name=event,
                notes=notes
            )
            if ok:
                self.accept()
            else:
                QMessageBox.critical(self, "Error", msg)
            return

        ok, msg, txn = ExpenseService.record_expense(
            title=title,
            amount_paise=amt_paise,
            transaction_date=txn_date,
            account_id=account_id,
            paid_by_member_id=paid_by_id,
            expense_for_member_id=expense_for_id,
            category_id=cat_id,
            subcategory_id=subcat_id,
            payment_method=pm,
            expense_kind=self.expense_kind,
            event_name=event,
            merchant=merch,
            reference_no=ref,
            description=notes
        )

        if ok and txn:
            if self.selected_attachment_path:
                AttachmentService.attach_file_to_transaction(txn.id, self.selected_attachment_path)
            self.accept()
        else:
            QMessageBox.critical(self, "Error", msg)
