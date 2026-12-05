"""
Budget Creation & Edit Dialog
Allows allocating monthly/periodic budgets across categories with live sum preview.
"""
from typing import Dict, Optional
from datetime import date
import calendar
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFrame, QSpinBox, QWidget, QAbstractItemView
)
from PySide6.QtCore import Qt, QDate
from core.category_service import CategoryService
from core.family_service import FamilyService
from core.budget_service import BudgetService
from ui.table_helper import configure_fintech_table, BUDGET_CATEGORY_WIDTHS
from ui.dialog_helper import fit_dialog_to_screen, make_dialog_scroll_area
from ui.widgets.datepicker import FintechDatePicker


class BudgetDialog(QDialog):
    def __init__(self, parent=None, budget_id: Optional[int] = None):
        super().__init__(parent)
        self.budget_id = budget_id
        self.edit_status = BudgetService.get_budget_status(budget_id) if budget_id is not None else None
        is_edit = self.edit_status is not None
        self.setWindowTitle("Edit Budget" if is_edit else "Create New Budget")
        fit_dialog_to_screen(self, 620, 580, min_w=520, min_h=440)
        self.setStyleSheet("""
            QDialog { background-color: #0a0f1d; color: #f8fafc; font-family: 'Segoe UI', system-ui, sans-serif; }
            QLabel { color: #94a3b8; font-size: 13px; font-weight: 600; }
            QLineEdit, QComboBox, QSpinBox {
                background-color: #111827; border: 1px solid #334155;
                border-radius: 8px; padding: 6px 12px; color: #f8fafc; font-size: 13px;
                min-height: 24px;
            }
            QLineEdit:focus, QComboBox:focus { border: 1px solid #14b8a6; background-color: #0d1322; }
        """)

        outer_layout = QVBoxLayout(self)
        outer_layout.setSpacing(12)
        outer_layout.setContentsMargins(20, 18, 20, 18)

        # Header Title (Pinned top)
        header_wrap = QWidget()
        header_layout = QVBoxLayout(header_wrap)
        header_layout.setContentsMargins(4, 0, 4, 2)
        header_layout.setSpacing(2)

        title_lbl = QLabel("✏️ Edit Budget" if is_edit else "🎯 Create New Budget")
        title_lbl.setStyleSheet("font-size: 18px; font-weight: 800; color: #2dd4bf;")
        header_layout.addWidget(title_lbl)

        sub_lbl = QLabel("Define spending caps and optional category breakdown limits")
        sub_lbl.setStyleSheet("font-size: 12px; color: #64748b; font-weight: 500;")
        header_layout.addWidget(sub_lbl)
        outer_layout.addWidget(header_wrap)

        form_body = QWidget()
        layout = QVBoxLayout(form_body)
        layout.setSpacing(12)
        layout.setContentsMargins(4, 4, 6, 4)

        # Name
        layout.addWidget(QLabel("Budget Name *"))
        self.name_input = QLineEdit()
        self.name_input.setFixedHeight(38)
        self.name_input.setPlaceholderText("e.g. December 2026 Budget")
        layout.addWidget(self.name_input)

        # Member & Period Row
        row1 = QHBoxLayout()
        row1.setSpacing(14)

        v1 = QVBoxLayout()
        v1.addWidget(QLabel("Budget Scope"))
        self.member_combo = QComboBox()
        self.member_combo.setFixedHeight(38)
        self.member_combo.addItem("Entire Family (Shared)", None)
        members = FamilyService.get_all_members()
        for m in members:
            self.member_combo.addItem(f"👤 {m.name} ({m.relation_type})", m.id)
        v1.addWidget(self.member_combo)
        row1.addLayout(v1)

        v2 = QVBoxLayout()
        v2.addWidget(QLabel("Period Type"))
        self.period_combo = QComboBox()
        self.period_combo.setFixedHeight(38)
        self.period_combo.addItems(["Monthly", "Quarterly", "Annual", "Custom"])
        v2.addWidget(self.period_combo)
        row1.addLayout(v2)
        layout.addLayout(row1)

        # Dates Row with Interactive Fintech DatePickers
        row2 = QHBoxLayout()
        row2.setSpacing(14)

        v3 = QVBoxLayout()
        v3.addWidget(QLabel("Start Date (Click to pick date)"))
        today = date.today()
        first_of_month = date(today.year, today.month, 1)
        self.start_date_edit = FintechDatePicker(QDate(first_of_month.year, first_of_month.month, first_of_month.day))
        v3.addWidget(self.start_date_edit)
        row2.addLayout(v3)

        v4 = QVBoxLayout()
        v4.addWidget(QLabel("End Date (Click to pick date)"))
        _, last_day = calendar.monthrange(today.year, today.month)
        self.end_date_edit = FintechDatePicker(QDate(today.year, today.month, last_day))
        v4.addWidget(self.end_date_edit)
        row2.addLayout(v4)
        layout.addLayout(row2)

        # Total Amount
        layout.addWidget(QLabel("Total Budget Cap (₹) *"))
        self.total_input = QLineEdit()
        self.total_input.setFixedHeight(40)
        self.total_input.setPlaceholderText("e.g. 50000")
        self.total_input.setStyleSheet("""
            QLineEdit {
                font-size: 16px;
                font-weight: 700;
                color: #2dd4bf;
                background-color: #111827;
                border: 1px solid #334155;
                border-radius: 8px;
                padding: 4px 12px;
            }
            QLineEdit:focus {
                border: 1px solid #14b8a6;
                background-color: #0a0f1d;
            }
        """)
        layout.addWidget(self.total_input)

        # Category Allocations + Live Total Allotted & Hint Badge
        alloc_hdr_row = QHBoxLayout()
        alloc_hdr_row.addWidget(QLabel("Category Allocations (Optional breakdown)"))
        alloc_hdr_row.addStretch()
        self.dialog_allotted_lbl = QLabel("Total Allotted: ₹0.00")
        self.dialog_allotted_lbl.setStyleSheet("color: #cbd5e1; font-size: 12px; font-weight: 700;")
        self.dialog_hint_badge = QLabel("REVENUE SAVER BUDGET")
        self.dialog_hint_badge.setObjectName("dialogAllocHintBadge")
        alloc_hdr_row.addWidget(self.dialog_allotted_lbl)
        alloc_hdr_row.addWidget(self.dialog_hint_badge)
        layout.addLayout(alloc_hdr_row)

        self.category_table = QTableWidget()
        self.category_table.setColumnCount(2)
        self.category_table.setHorizontalHeaderLabels(["Category", "Allocated (₹)"])
        self.category_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.category_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.category_table.setMinimumHeight(210)
        configure_fintech_table(self.category_table, stretch_col=0, col_widths=BUDGET_CATEGORY_WIDTHS)
        self.populate_categories()
        layout.addWidget(self.category_table)

        # Inline Category Add / Edit / Delete Bar
        cat_actions_row = QHBoxLayout()
        cat_actions_row.setSpacing(8)
        cat_hint = QLabel("Manage categories:")
        cat_hint.setStyleSheet("color: #64748b; font-size: 11px; font-weight: 600;")
        cat_actions_row.addWidget(cat_hint)

        add_cat_btn = QPushButton("+ Add Category")
        add_cat_btn.setFixedHeight(28)
        add_cat_btn.setCursor(Qt.PointingHandCursor)
        add_cat_btn.setStyleSheet("QPushButton { background-color: #0f766e; color: #f8fafc; border: none; border-radius: 6px; padding: 0 10px; font-size: 11px; font-weight: 700; } QPushButton:hover { background-color: #0d9488; }")
        add_cat_btn.clicked.connect(self.add_new_category)
        cat_actions_row.addWidget(add_cat_btn)

        edit_cat_btn = QPushButton("✎ Edit Selected")
        edit_cat_btn.setFixedHeight(28)
        edit_cat_btn.setCursor(Qt.PointingHandCursor)
        edit_cat_btn.setStyleSheet("QPushButton { background-color: #0284c7; color: #f8fafc; border: none; border-radius: 6px; padding: 0 10px; font-size: 11px; font-weight: 700; } QPushButton:hover { background-color: #0369a1; }")
        edit_cat_btn.clicked.connect(self.edit_selected_category)
        cat_actions_row.addWidget(edit_cat_btn)

        del_cat_btn = QPushButton("🗑 Delete Selected")
        del_cat_btn.setFixedHeight(28)
        del_cat_btn.setCursor(Qt.PointingHandCursor)
        del_cat_btn.setStyleSheet("QPushButton { background-color: #334155; color: #f8fafc; border: none; border-radius: 6px; padding: 0 10px; font-size: 11px; font-weight: 700; } QPushButton:hover { background-color: #ef4444; }")
        del_cat_btn.clicked.connect(self.delete_selected_category)
        cat_actions_row.addWidget(del_cat_btn)

        cat_actions_row.addStretch()
        layout.addLayout(cat_actions_row)

        outer_layout.addWidget(make_dialog_scroll_area(form_body), stretch=1)

        # Buttons (Pinned bottom)
        btn_layout = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(40)
        cancel_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #94a3b8;
                border: 1px solid #334155;
                padding: 8px 18px;
                border-radius: 8px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #334155;
                color: #f8fafc;
            }
        """)
        cancel_btn.clicked.connect(self.reject)

        save_btn = QPushButton("Save Changes" if is_edit else "Create Budget")
        save_btn.setFixedHeight(40)
        save_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0f766e, stop:1 #14b8a6);
                color: white;
                font-weight: 700;
                padding: 8px 22px;
                border-radius: 8px;
                border: 1px solid #2dd4bf;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #14b8a6, stop:1 #2dd4bf);
                color: #0f172a;
            }
        """)
        save_btn.clicked.connect(self.save)

        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        outer_layout.addLayout(btn_layout)

        if self.edit_status:
            st = self.edit_status
            self.name_input.setText(st["name"])
            m_idx = self.member_combo.findData(st["family_member_id"])
            if m_idx >= 0:
                self.member_combo.setCurrentIndex(m_idx)
            p_idx = self.period_combo.findText(st["period_type"])
            if p_idx >= 0:
                self.period_combo.setCurrentIndex(p_idx)
            sd, ed = st["start_date"], st["end_date"]
            self.start_date_edit.setDate(QDate(sd.year, sd.month, sd.day))
            self.end_date_edit.setDate(QDate(ed.year, ed.month, ed.day))
            cap_rs = st["total_budget_paise"] / 100.0
            self.total_input.setText(str(int(cap_rs)) if cap_rs.is_integer() else f"{cap_rs:.2f}")

            alloc_map = {cb["category_id"]: cb["allocated_paise"] for cb in st.get("category_breakdown", [])}
            for row in range(self.category_table.rowCount()):
                cat_id = self.category_table.item(row, 0).data(Qt.UserRole)
                alloc_paise = alloc_map.get(cat_id, 0)
                if alloc_paise > 0:
                    alloc_rs = alloc_paise / 100.0
                    val_str = str(int(alloc_rs)) if alloc_rs.is_integer() else f"{alloc_rs:.2f}"
                    self.category_table.item(row, 1).setText(val_str)
        else:
            # Initial default budget name
            month_name = first_of_month.strftime("%B")
            self.name_input.setText(f"{month_name} {today.year} Budget")

        # Wire period synchronization & live allotted calculation
        self.period_combo.currentTextChanged.connect(self.on_period_type_changed)
        self.start_date_edit.dateChanged.connect(self.on_start_date_changed)
        self.total_input.textChanged.connect(self.update_allotted_summary)
        self.category_table.itemChanged.connect(self.update_allotted_summary)
        self.update_allotted_summary()

    def update_allotted_summary(self):
        try:
            cap_rs = float(self.total_input.text().strip() or "0")
        except ValueError:
            cap_rs = 0.0
        cap_paise = max(0, int(round(cap_rs * 100)))

        allotted_paise = 0
        for row in range(self.category_table.rowCount()):
            amt_item = self.category_table.item(row, 1)
            if not amt_item:
                continue
            try:
                val = float(amt_item.text().strip() or "0")
                if val > 0:
                    allotted_paise += int(round(val * 100))
            except ValueError:
                pass

        hint_lbl, h_bg, h_fg = BudgetService.get_allocation_hint(allotted_paise, cap_paise)
        self.dialog_allotted_lbl.setText(f"Total Allotted: ₹{allotted_paise / 100:,.2f}")
        self.dialog_allotted_lbl.setStyleSheet(f"color: {h_fg}; font-size: 12px; font-weight: 700;")
        self.dialog_hint_badge.setText(hint_lbl.upper())
        self.dialog_hint_badge.setStyleSheet(
            f"QLabel#dialogAllocHintBadge {{ background-color: {h_bg}; color: {h_fg}; "
            "padding: 2px 8px; border-radius: 5px; font-size: 11px; font-weight: 700; }"
        )

    def on_period_type_changed(self, period: str):
        today = date.today()
        if period == "Monthly":
            first_of_month = date(today.year, today.month, 1)
            _, last_day = calendar.monthrange(today.year, today.month)
            self.start_date_edit.setDate(QDate(first_of_month.year, first_of_month.month, first_of_month.day))
            self.end_date_edit.setDate(QDate(today.year, today.month, last_day))
            month_name = first_of_month.strftime("%B")
            curr = self.name_input.text().strip()
            if not curr or "Budget" in curr:
                self.name_input.setText(f"{month_name} {today.year} Budget")
        elif period == "Quarterly":
            q = (today.month - 1) // 3 + 1
            start_month = (q - 1) * 3 + 1
            end_month = start_month + 2
            _, last_day = calendar.monthrange(today.year, end_month)
            self.start_date_edit.setDate(QDate(today.year, start_month, 1))
            self.end_date_edit.setDate(QDate(today.year, end_month, last_day))
            curr = self.name_input.text().strip()
            if not curr or "Budget" in curr:
                self.name_input.setText(f"Q{q} {today.year} Budget")
        elif period == "Annual":
            self.start_date_edit.setDate(QDate(today.year, 1, 1))
            self.end_date_edit.setDate(QDate(today.year, 12, 31))
            curr = self.name_input.text().strip()
            if not curr or "Budget" in curr:
                self.name_input.setText(f"{today.year} Annual Budget")

    def on_start_date_changed(self, qdate: QDate):
        if self.period_combo.currentText() == "Monthly":
            _, last_day = calendar.monthrange(qdate.year(), qdate.month())
            self.end_date_edit.setDate(QDate(qdate.year(), qdate.month(), last_day))
            d = date(qdate.year(), qdate.month(), 1)
            month_name = d.strftime("%b")
            curr = self.name_input.text().strip()
            if not curr or "Budget" in curr:
                self.name_input.setText(f"{month_name} {qdate.year()} Budget")

    def populate_categories(self, preserve_allocations: Optional[Dict[int, str]] = None, select_cat_id: Optional[int] = None):
        categories = CategoryService.get_categories_by_type("Expense")
        if not categories:
            categories = CategoryService.get_all_categories()
        self.category_table.blockSignals(True)
        self.category_table.setRowCount(len(categories))
        selected_row = -1
        for row, cat in enumerate(categories):
            name_item = QTableWidgetItem(cat.name)
            name_item.setData(Qt.UserRole, cat.id)
            name_item.setFlags(name_item.flags() ^ Qt.ItemIsEditable)
            self.category_table.setItem(row, 0, name_item)

            amt_str = (preserve_allocations or {}).get(cat.id, "0")
            amt_item = QTableWidgetItem(amt_str)
            amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.category_table.setItem(row, 1, amt_item)
            if select_cat_id is not None and cat.id == select_cat_id:
                selected_row = row
        self.category_table.blockSignals(False)
        if selected_row >= 0:
            self.category_table.selectRow(selected_row)
            self.category_table.scrollToItem(self.category_table.item(selected_row, 0))
        if hasattr(self, "dialog_allotted_lbl"):
            self.update_allotted_summary()

    def _snapshot_allocations_text(self) -> Dict[int, str]:
        snap: Dict[int, str] = {}
        for row in range(self.category_table.rowCount()):
            name_it = self.category_table.item(row, 0)
            amt_it = self.category_table.item(row, 1)
            if name_it and amt_it:
                snap[name_it.data(Qt.UserRole)] = amt_it.text()
        return snap

    def _prompt_category_name(self, title: str, label: str, initial: str = "") -> Optional[str]:
        prompt = QDialog(self)
        prompt.setWindowTitle(title)
        prompt.setFixedWidth(360)
        prompt.setStyleSheet(self.styleSheet())
        lay = QVBoxLayout(prompt)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(QLabel(label))
        inp = QLineEdit(initial)
        inp.setFixedHeight(36)
        inp.setPlaceholderText("e.g. Pet Care, Gifts, Subscriptions")
        inp.selectAll()
        lay.addWidget(inp)
        btns = QHBoxLayout()
        btns.addStretch()
        cancel_b = QPushButton("Cancel")
        cancel_b.setStyleSheet("QPushButton { background-color: #1e293b; color: #cbd5e1; border: 1px solid #334155; border-radius: 6px; padding: 6px 14px; }")
        cancel_b.clicked.connect(prompt.reject)
        ok_b = QPushButton("Save")
        ok_b.setStyleSheet("QPushButton { background-color: #0d9488; color: white; border: none; border-radius: 6px; padding: 6px 16px; font-weight: 700; }")
        ok_b.clicked.connect(prompt.accept)
        inp.returnPressed.connect(prompt.accept)
        btns.addWidget(cancel_b)
        btns.addWidget(ok_b)
        lay.addLayout(btns)
        if prompt.exec() == QDialog.Accepted:
            return inp.text().strip()
        return None

    def add_new_category(self):
        new_name = self._prompt_category_name("Add Category", "New Category Name:")
        if new_name is None:
            return
        if not new_name:
            QMessageBox.warning(self, "Validation Error", "Category name cannot be empty.")
            return
        snap = self._snapshot_allocations_text()
        ok, msg, cat = CategoryService.create_category(name=new_name, category_type="Expense")
        if ok and cat:
            self.populate_categories(preserve_allocations=snap, select_cat_id=cat.id)
        else:
            QMessageBox.warning(self, "Error", msg)

    def edit_selected_category(self):
        row = self.category_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select Category", "Please select a category row in the table first.")
            return
        name_item = self.category_table.item(row, 0)
        cat_id = name_item.data(Qt.UserRole)
        curr_name = name_item.text()
        new_name = self._prompt_category_name("Edit Category", "Category Name:", curr_name)
        if new_name is None or new_name == curr_name:
            return
        if not new_name:
            QMessageBox.warning(self, "Validation Error", "Category name cannot be empty.")
            return
        snap = self._snapshot_allocations_text()
        ok, msg, _ = CategoryService.update_category(cat_id, new_name)
        if ok:
            self.populate_categories(preserve_allocations=snap, select_cat_id=cat_id)
        else:
            QMessageBox.warning(self, "Error", msg)

    def delete_selected_category(self):
        row = self.category_table.currentRow()
        if row < 0:
            QMessageBox.information(self, "Select Category", "Please select a category row in the table first.")
            return
        name_item = self.category_table.item(row, 0)
        cat_id = name_item.data(Qt.UserRole)
        cat_name = name_item.text()
        reply = QMessageBox.question(
            self, "Delete Category",
            f"Delete category '{cat_name}'? Existing historical transactions will remain intact.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return
        snap = self._snapshot_allocations_text()
        snap.pop(cat_id, None)
        ok, msg = CategoryService.delete_category(cat_id)
        if ok:
            self.populate_categories(preserve_allocations=snap)
        else:
            QMessageBox.warning(self, "Error", msg)

    def save(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Budget name cannot be empty.")
            return

        try:
            total_rupees = float(self.total_input.text().strip() or "0")
            if total_rupees <= 0:
                raise ValueError()
            total_paise = int(round(total_rupees * 100))
        except ValueError:
            QMessageBox.warning(self, "Validation Error", "Please enter a valid positive budget amount.")
            return

        period_type = self.period_combo.currentText()
        member_id = self.member_combo.currentData()
        s_qdate = self.start_date_edit.date()
        e_qdate = self.end_date_edit.date()
        start_d = date(s_qdate.year(), s_qdate.month(), s_qdate.day())
        end_d = date(e_qdate.year(), e_qdate.month(), e_qdate.day())

        allocations: Dict[int, int] = {}
        for row in range(self.category_table.rowCount()):
            cat_id = self.category_table.item(row, 0).data(Qt.UserRole)
            amt_text = self.category_table.item(row, 1).text().strip()
            try:
                amt_val = float(amt_text)
                if amt_val > 0:
                    allocations[cat_id] = int(round(amt_val * 100))
            except ValueError:
                pass

        if self.budget_id is not None:
            success, msg, _ = BudgetService.update_budget(
                budget_id=self.budget_id,
                name=name,
                period_type=period_type,
                start_date=start_d,
                end_date=end_d,
                total_budget_paise=total_paise,
                category_allocations=allocations,
                family_member_id=member_id
            )
            action_verb = "update"
        else:
            success, msg, _ = BudgetService.create_budget(
                name=name,
                period_type=period_type,
                start_date=start_d,
                end_date=end_d,
                total_budget_paise=total_paise,
                category_allocations=allocations,
                family_member_id=member_id
            )
            action_verb = "create"

        if success:
            self.accept()
        else:
            QMessageBox.critical(self, "Error", f"Failed to {action_verb} budget: {msg}")


class ManageCategoriesDialog(QDialog):
    """Standalone Category Manager dialog for adding, editing, and deleting categories."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Manage Categories")
        fit_dialog_to_screen(self, 540, 500, min_w=460, min_h=380)
        self.setStyleSheet("""
            QDialog { background-color: #0a0f1d; color: #f8fafc; font-family: 'Segoe UI', system-ui, sans-serif; }
            QLabel { color: #94a3b8; font-size: 13px; font-weight: 600; }
            QLineEdit, QComboBox {
                background-color: #111827; border: 1px solid #334155;
                border-radius: 8px; padding: 6px 12px; color: #f8fafc; font-size: 13px;
                min-height: 24px;
            }
            QLineEdit:focus, QComboBox:focus { border: 1px solid #14b8a6; }
        """)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 18)
        outer.setSpacing(12)

        hdr = QLabel("🏷 Manage Categories")
        hdr.setStyleSheet("font-size: 18px; font-weight: 800; color: #2dd4bf;")
        sub = QLabel("Add, rename, or remove categories used across Budgets, Expenses, and Rules")
        sub.setStyleSheet("font-size: 12px; color: #64748b; font-weight: 500;")
        outer.addWidget(hdr)
        outer.addWidget(sub)

        # Quick Add Bar
        add_row = QHBoxLayout()
        add_row.setSpacing(8)
        self.new_cat_input = QLineEdit()
        self.new_cat_input.setFixedHeight(36)
        self.new_cat_input.setPlaceholderText("New category name (e.g. Pet Care)")
        self.type_combo = QComboBox()
        self.type_combo.setFixedHeight(36)
        self.type_combo.addItems(["Expense", "Income"])
        add_btn = QPushButton("+ Add")
        add_btn.setFixedHeight(36)
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.setStyleSheet("QPushButton { background-color: #0d9488; color: white; border: none; border-radius: 8px; padding: 0 16px; font-weight: 700; } QPushButton:hover { background-color: #14b8a6; color: #0f172a; }")
        add_btn.clicked.connect(self.add_category)
        self.new_cat_input.returnPressed.connect(self.add_category)
        add_row.addWidget(self.new_cat_input, stretch=1)
        add_row.addWidget(self.type_combo)
        add_row.addWidget(add_btn)
        outer.addLayout(add_row)

        # Category Table
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Category Name", "Type", "Actions"])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setStyleSheet("QTableWidget::item { padding: 4px 10px; }")
        configure_fintech_table(self.table, stretch_col=0, col_widths={0: 250, 1: 100, 2: 120}, row_height=42)
        outer.addWidget(self.table, stretch=1)

        close_row = QHBoxLayout()
        close_row.addStretch()
        close_btn = QPushButton("Done")
        close_btn.setFixedHeight(36)
        close_btn.setStyleSheet("QPushButton { background-color: #1e293b; color: #f8fafc; border: 1px solid #334155; border-radius: 8px; padding: 0 20px; font-weight: 600; }")
        close_btn.clicked.connect(self.accept)
        close_row.addWidget(close_btn)
        outer.addLayout(close_row)

        self.load_categories()

    def load_categories(self):
        cats = CategoryService.get_all_categories(active_only=True)
        self.table.setRowCount(len(cats))
        for row, cat in enumerate(cats):
            self.table.setItem(row, 0, QTableWidgetItem(cat.name))
            t_item = QTableWidgetItem(cat.category_type or "Expense")
            t_item.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 1, t_item)

            act_w = QWidget()
            a_lay = QHBoxLayout(act_w)
            a_lay.setContentsMargins(0, 0, 0, 0)
            a_lay.setSpacing(6)
            a_lay.setAlignment(Qt.AlignCenter)

            e_btn = QPushButton("Edit")
            e_btn.setFixedHeight(26)
            e_btn.setMinimumWidth(52)
            e_btn.setCursor(Qt.PointingHandCursor)
            e_btn.setStyleSheet("QPushButton { background-color: #0284c7; color: white; border: none; border-radius: 4px; padding: 0 8px; font-size: 11px; font-weight: 700; } QPushButton:hover { background-color: #0369a1; }")
            e_btn.clicked.connect(lambda _, c_id=cat.id, c_name=cat.name: self.edit_category(c_id, c_name))
            a_lay.addWidget(e_btn)

            d_btn = QPushButton("✕")
            d_btn.setFixedSize(26, 26)
            d_btn.setCursor(Qt.PointingHandCursor)
            d_btn.setStyleSheet("QPushButton { background-color: #334155; color: #cbd5e1; border: none; border-radius: 4px; padding: 0px; font-weight: bold; font-size: 12px; } QPushButton:hover { background-color: #ef4444; color: white; }")
            d_btn.clicked.connect(lambda _, c_id=cat.id, c_name=cat.name: self.delete_category(c_id, c_name))
            a_lay.addWidget(d_btn)

            self.table.setCellWidget(row, 2, act_w)

    def add_category(self):
        name = self.new_cat_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Validation Error", "Please enter a category name.")
            return
        cat_type = self.type_combo.currentText()
        ok, msg, _ = CategoryService.create_category(name=name, category_type=cat_type)
        if ok:
            self.new_cat_input.clear()
            self.load_categories()
        else:
            QMessageBox.warning(self, "Error", msg)

    def edit_category(self, cat_id: int, curr_name: str):
        dlg = QDialog(self)
        dlg.setWindowTitle("Edit Category")
        dlg.setFixedWidth(340)
        dlg.setStyleSheet(self.styleSheet())
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(18, 16, 18, 16)
        lay.setSpacing(10)
        lay.addWidget(QLabel("Category Name:"))
        inp = QLineEdit(curr_name)
        inp.setFixedHeight(36)
        inp.selectAll()
        lay.addWidget(inp)
        row = QHBoxLayout()
        row.addStretch()
        cb = QPushButton("Cancel")
        cb.clicked.connect(dlg.reject)
        sb = QPushButton("Save")
        sb.setStyleSheet("QPushButton { background-color: #0d9488; color: white; border: none; border-radius: 6px; padding: 6px 14px; font-weight: 700; }")
        sb.clicked.connect(dlg.accept)
        inp.returnPressed.connect(dlg.accept)
        row.addWidget(cb)
        row.addWidget(sb)
        lay.addLayout(row)
        if dlg.exec() == QDialog.Accepted:
            new_name = inp.text().strip()
            if not new_name:
                QMessageBox.warning(self, "Validation Error", "Category name cannot be empty.")
                return
            ok, msg, _ = CategoryService.update_category(cat_id, new_name)
            if ok:
                self.load_categories()
            else:
                QMessageBox.warning(self, "Error", msg)

    def delete_category(self, cat_id: int, cat_name: str):
        reply = QMessageBox.question(
            self, "Delete Category",
            f"Delete category '{cat_name}'? Historical transactions will remain intact.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            ok, msg = CategoryService.delete_category(cat_id)
            if ok:
                self.load_categories()
            else:
                QMessageBox.warning(self, "Error", msg)
