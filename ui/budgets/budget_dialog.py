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
    QHeaderView, QMessageBox, QFrame, QSpinBox, QWidget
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

        # Category Allocations
        layout.addWidget(QLabel("Category Allocations (Optional breakdown)"))
        self.category_table = QTableWidget()
        self.category_table.setColumnCount(2)
        self.category_table.setHorizontalHeaderLabels(["Category", "Allocated (₹)"])
        self.category_table.setMinimumHeight(210)
        configure_fintech_table(self.category_table, stretch_col=0, col_widths=BUDGET_CATEGORY_WIDTHS)
        self.populate_categories()
        layout.addWidget(self.category_table)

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

        # Wire period synchronization
        self.period_combo.currentTextChanged.connect(self.on_period_type_changed)
        self.start_date_edit.dateChanged.connect(self.on_start_date_changed)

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

    def populate_categories(self):
        categories = CategoryService.get_categories_by_type("Expense")
        if not categories:
            categories = CategoryService.get_all_categories()
        self.category_table.setRowCount(len(categories))
        for row, cat in enumerate(categories):
            name_item = QTableWidgetItem(cat.name)
            name_item.setData(Qt.UserRole, cat.id)
            name_item.setFlags(name_item.flags() ^ Qt.ItemIsEditable)
            self.category_table.setItem(row, 0, name_item)

            amt_item = QTableWidgetItem("0")
            amt_item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.category_table.setItem(row, 1, amt_item)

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
