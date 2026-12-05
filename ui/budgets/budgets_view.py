"""
Budgets View:
Visual budget planning cards with multi-tier alert thresholds (Normal, Caution, Warning, Exceeded),
family member filters, and category breakdown.
"""
from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QScrollArea, QFrame, QProgressBar, QMessageBox, QGridLayout
)
from PySide6.QtCore import Qt
from core.budget_service import BudgetService, BudgetAlertLevel
from core.events import AppEvents
from core.family_service import FamilyService
from ui.budgets.budget_dialog import BudgetDialog, ManageCategoriesDialog
from ui.dialog_helper import make_kpi_card

class BudgetsView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(20, 18, 20, 18)
        self.layout.setSpacing(12)

        # Header bar
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_lbl = QLabel("Budgets & Spending Limits")
        title_lbl.setStyleSheet("font-size: 22px; font-weight: 700; color: #f8fafc;")
        sub_lbl = QLabel("Plan monthly caps, monitor category burn rates, and prevent family overspending.")
        sub_lbl.setStyleSheet("font-size: 13px; color: #94a3b8;")
        title_box.addWidget(title_lbl)
        title_box.addWidget(sub_lbl)
        header_layout.addLayout(title_box)
        header_layout.addStretch()

        # Member Filter
        self.member_combo = QComboBox()
        self.member_combo.addItem("All Budgets (Family & Members)", None)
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

        # Manage Categories Button
        cat_btn = QPushButton("🏷 Manage Categories")
        cat_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b; color: #f8fafc; font-weight: 600;
                padding: 8px 14px; border-radius: 8px; border: 1px solid #334155; font-size: 13px;
            }
            QPushButton:hover { background-color: #334155; }
        """)
        cat_btn.clicked.connect(self.open_manage_categories)
        header_layout.addWidget(cat_btn)

        # Add Budget Button
        add_btn = QPushButton("+ Create New Budget")
        add_btn.setCursor(Qt.PointingHandCursor)
        add_btn.setFixedHeight(36)
        add_btn.setStyleSheet("""
            QPushButton {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #0f766e, stop:1 #14b8a6);
                color: white; font-weight: 700;
                padding: 6px 16px; border-radius: 8px; font-size: 13px;
                border: 1px solid #2dd4bf;
            }
            QPushButton:hover {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #14b8a6, stop:1 #2dd4bf);
                color: #0f172a;
            }
        """)
        add_btn.clicked.connect(self.open_add_dialog)
        header_layout.addWidget(add_btn)

        self.layout.addLayout(header_layout)

        # KPI Summary Cards
        self.kpi_layout = QHBoxLayout()
        self.kpi_layout.setSpacing(12)
        self.layout.addLayout(self.kpi_layout)

        # Overall Allocation Hint Banner
        self.overall_hint_row = QHBoxLayout()
        self.overall_hint_row.setSpacing(8)
        self.overall_hint_label = QLabel("Allocation Summary:")
        self.overall_hint_label.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 600;")
        self.overall_hint_badge = QLabel("")
        self.overall_hint_badge.setObjectName("overallAllocHintBadge")
        self.overall_hint_detail = QLabel("")
        self.overall_hint_detail.setStyleSheet("color: #64748b; font-size: 12px;")
        self.overall_hint_row.addWidget(self.overall_hint_label)
        self.overall_hint_row.addWidget(self.overall_hint_badge)
        self.overall_hint_row.addWidget(self.overall_hint_detail)
        self.overall_hint_row.addStretch()
        self.layout.addLayout(self.overall_hint_row)

        # Scroll Area for Budget Cards
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        
        self.cards_container = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setSpacing(14)
        self.cards_layout.setAlignment(Qt.AlignTop)
        self.scroll_area.setWidget(self.cards_container)
        self.layout.addWidget(self.scroll_area)

        self.load_data()
        AppEvents.transactions_changed.connect(self.load_data)
        AppEvents.members_changed.connect(self.refresh)
        AppEvents.data_changed.connect(self.load_data)

    def refresh(self):
        curr = self.member_combo.currentData()
        self.member_combo.blockSignals(True)
        self.member_combo.clear()
        self.member_combo.addItem("All Budgets (Family & Members)", None)
        for m in FamilyService.get_all_members():
            self.member_combo.addItem(f"👤 {m.name}", m.id)
        idx = self.member_combo.findData(curr)
        if idx >= 0:
            self.member_combo.setCurrentIndex(idx)
        self.member_combo.blockSignals(False)
        self.load_data()

    def open_add_dialog(self):
        dlg = BudgetDialog(self)
        if dlg.exec():
            self.load_data()

    def open_edit_dialog(self, budget_id: int):
        dlg = BudgetDialog(self, budget_id=budget_id)
        if dlg.exec():
            self.load_data()

    def open_manage_categories(self):
        dlg = ManageCategoriesDialog(self)
        dlg.exec()
        self.load_data()

    def load_data(self):
        # Clear existing KPIs
        while self.kpi_layout.count():
            item = self.kpi_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        # Clear existing cards
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        selected_member_id = self.member_combo.currentData()
        budgets = BudgetService.get_all_budgets(selected_member_id)
        statuses = [st for b in budgets if (st := BudgetService.get_budget_status(b.id))]

        # Calculate KPIs
        total_budgeted_paise = sum(st["total_budget_paise"] for st in statuses)
        total_allotted_paise = sum(st["total_allotted_paise"] for st in statuses)
        total_spent_paise = sum(st["total_spent_paise"] for st in statuses)

        rem_paise = total_budgeted_paise - total_spent_paise
        overall_util = (total_spent_paise / total_budgeted_paise * 100) if total_budgeted_paise > 0 else 0
        hint_label, hint_bg, hint_fg = BudgetService.get_allocation_hint(total_allotted_paise, total_budgeted_paise)

        self._add_kpi_card("Total Budget Cap", f"₹{total_budgeted_paise / 100:,.2f}", "#38bdf8")
        self._add_kpi_card("Total Allotted", f"₹{total_allotted_paise / 100:,.2f}", hint_fg)
        self._add_kpi_card("Total Spent", f"₹{total_spent_paise / 100:,.2f}", "#f43f5e")
        self._add_kpi_card("Remaining Buffer", f"₹{max(0, rem_paise) / 100:,.2f}", "#10b981")
        self._add_kpi_card("Overall Burn Rate", f"{overall_util:.1f}%", "#f59e0b" if overall_util > 75 else "#06b6d4")

        has_budgets = bool(statuses)
        self.overall_hint_label.setVisible(has_budgets)
        self.overall_hint_badge.setVisible(has_budgets)
        self.overall_hint_detail.setVisible(has_budgets)
        if has_budgets:
            self.overall_hint_badge.setText(hint_label.upper())
            self.overall_hint_badge.setStyleSheet(
                f"QLabel#overallAllocHintBadge {{ background-color: {hint_bg}; color: {hint_fg}; "
                "padding: 3px 10px; border-radius: 6px; font-size: 11px; font-weight: 700; }"
            )
            diff_paise = total_allotted_paise - total_budgeted_paise
            if diff_paise > 0:
                detail_txt = f"Category allocations exceed Budget Cap by ₹{diff_paise / 100:,.2f}"
            elif diff_paise == 0:
                detail_txt = "Category allocations match Budget Cap 100%"
            else:
                detail_txt = f"Unallocated reserve buffer of ₹{abs(diff_paise) / 100:,.2f} under Budget Cap"
            self.overall_hint_detail.setText(detail_txt)

        if not statuses:
            empty_lbl = QLabel("No active budgets found. Click '+ Create New Budget' to define your spending targets.")
            empty_lbl.setStyleSheet("color: #64748b; font-size: 14px; padding: 40px; font-weight: 500;")
            empty_lbl.setAlignment(Qt.AlignCenter)
            self.cards_layout.addWidget(empty_lbl)
            return

        for st in statuses:
            self._add_budget_card(st)

    def _add_kpi_card(self, title: str, value: str, val_color: str):
        self.kpi_layout.addWidget(make_kpi_card(title, value, val_color))

    def _add_budget_card(self, st: dict):
        card = QFrame()
        card.setObjectName("budgetCard")
        card.setStyleSheet("""
            QFrame#budgetCard {
                background-color: #111827;
                border: 1px solid #1e293b;
                border-radius: 10px;
            }
            QFrame#budgetCard QLabel {
                border: none;
                padding: 0px;
                background: transparent;
            }
        """)
        lay = QVBoxLayout(card)
        lay.setContentsMargins(16, 12, 16, 14)
        lay.setSpacing(8)

        # Header row: Name, Scope, Alert Badge, Delete
        top_row = QHBoxLayout()
        top_row.setSpacing(10)
        name_lbl = QLabel(st["name"])
        name_lbl.setStyleSheet("font-size: 16px; font-weight: 700; color: #f8fafc;")
        top_row.addWidget(name_lbl)

        scope_badge = QLabel(f"👤 {st['member_name']}")
        scope_badge.setObjectName("scopeBadge")
        scope_badge.setStyleSheet("QLabel#scopeBadge { background-color: #0f172a; color: #38bdf8; border: 1px solid #1e293b; padding: 3px 10px; border-radius: 10px; font-size: 11px; font-weight: 600; }")
        top_row.addWidget(scope_badge)

        top_row.addStretch()

        # Allocation Hint Badge (Higher Budget / Perfect Budget / Revenue Saver Budget)
        allotted_paise = st.get("total_allotted_paise", 0)
        hint_lbl_txt, h_bg, h_fg = BudgetService.get_allocation_hint(allotted_paise, st["total_budget_paise"])
        hint_badge = QLabel(hint_lbl_txt.upper())
        hint_badge.setObjectName("allocHintBadge")
        hint_badge.setStyleSheet(f"QLabel#allocHintBadge {{ background-color: {h_bg}; color: {h_fg}; padding: 3px 10px; border-radius: 6px; font-size: 11px; font-weight: 700; }}")
        top_row.addWidget(hint_badge)

        # Alert Badge
        alert_colors = {
            BudgetAlertLevel.NORMAL: ("#065f46", "#34d399"),
            BudgetAlertLevel.CAUTION: ("#78350f", "#fbbf24"),
            BudgetAlertLevel.WARNING: ("#7c2d12", "#fb923c"),
            BudgetAlertLevel.EXCEEDED: ("#881337", "#f43f5e")
        }
        bg_col, txt_col = alert_colors.get(st["alert_level"], ("#334155", "#94a3b8"))
        alert_badge = QLabel(st["alert_level"].upper())
        alert_badge.setObjectName("alertBadge")
        alert_badge.setStyleSheet(f"QLabel#alertBadge {{ background-color: {bg_col}; color: {txt_col}; padding: 3px 10px; border-radius: 6px; font-size: 11px; font-weight: 700; }}")
        top_row.addWidget(alert_badge)

        edit_btn = QPushButton("Edit")
        edit_btn.setFixedHeight(26)
        edit_btn.setCursor(Qt.PointingHandCursor)
        edit_btn.setStyleSheet("QPushButton { background-color: #0284c7; color: white; border: none; border-radius: 6px; padding: 0px 10px; margin: 0px; font-size: 11px; font-weight: 700; } QPushButton:hover { background-color: #0369a1; }")
        edit_btn.clicked.connect(lambda _, b_id=st["budget_id"]: self.open_edit_dialog(b_id))
        top_row.addWidget(edit_btn)

        del_btn = QPushButton("✕")
        del_btn.setFixedSize(26, 26)
        del_btn.setCursor(Qt.PointingHandCursor)
        del_btn.setStyleSheet("QPushButton { background-color: #1e293b; color: #94a3b8; border: 1px solid #334155; border-radius: 6px; padding: 0px; margin: 0px; font-size: 12px; font-weight: 700; } QPushButton:hover { background-color: #ef4444; color: white; border-color: #ef4444; }")
        del_btn.clicked.connect(lambda _, b_id=st["budget_id"]: self.delete_budget(b_id))
        top_row.addWidget(del_btn)
        lay.addLayout(top_row)

        # Sub-info row: Dates & Period
        dates_lbl = QLabel(f"Period: {st['period_type']}  •  {st['start_date'].strftime('%d-%m-%Y')} to {st['end_date'].strftime('%d-%m-%Y')}")
        dates_lbl.setStyleSheet("color: #64748b; font-size: 12px;")
        lay.addWidget(dates_lbl)

        # Amount Details Row
        amt_row = QHBoxLayout()
        amt_row.setSpacing(14)
        spent_str = f"Spent: ₹{st['total_spent_paise'] / 100:,.2f}"
        cap_str = f"Cap: ₹{st['total_budget_paise'] / 100:,.2f}"
        allot_str = f"Allotted: ₹{allotted_paise / 100:,.2f}"
        rem_str = f"Remaining: ₹{st['remaining_paise'] / 100:,.2f}" if st['remaining_paise'] >= 0 else f"Over by: ₹{abs(st['remaining_paise']) / 100:,.2f}"

        s_lbl = QLabel(spent_str)
        s_lbl.setStyleSheet("font-weight: 700; color: #f8fafc; font-size: 13px;")
        c_lbl = QLabel(cap_str)
        c_lbl.setStyleSheet("color: #94a3b8; font-size: 13px;")
        a_lbl = QLabel(allot_str)
        a_lbl.setStyleSheet(f"font-weight: 700; color: {h_fg}; font-size: 13px;")
        r_lbl = QLabel(rem_str)
        r_lbl.setStyleSheet("font-weight: 700; color: #34d399; font-size: 13px;" if st['remaining_paise'] >= 0 else "font-weight: 700; color: #f43f5e; font-size: 13px;")
        pct_lbl = QLabel(f"({st['utilization_pct']}%)")
        pct_lbl.setStyleSheet("color: #94a3b8; font-size: 12px; font-weight: 600;")

        amt_row.addWidget(s_lbl)
        amt_row.addWidget(c_lbl)
        amt_row.addWidget(a_lbl)
        amt_row.addStretch()
        amt_row.addWidget(r_lbl)
        amt_row.addWidget(pct_lbl)
        lay.addLayout(amt_row)

        # Progress Bar
        bar = QProgressBar()
        bar.setRange(0, 100)
        bar.setValue(min(100, int(st["utilization_pct"])))
        bar.setTextVisible(False)
        bar.setFixedHeight(8)

        bar_color = "#10b981"
        if st["alert_level"] == BudgetAlertLevel.CAUTION:
            bar_color = "#f59e0b"
        elif st["alert_level"] == BudgetAlertLevel.WARNING:
            bar_color = "#f97316"
        elif st["alert_level"] == BudgetAlertLevel.EXCEEDED:
            bar_color = "#ef4444"

        bar.setStyleSheet(f"""
            QProgressBar {{
                background-color: #090d16; border: none; border-radius: 4px;
            }}
            QProgressBar::chunk {{
                background-color: {bar_color}; border-radius: 4px;
            }}
        """)
        lay.addWidget(bar)

        # Category Breakdown (if any allocated)
        if st.get("category_breakdown"):
            cat_box = QFrame()
            cat_box.setObjectName("catAllocBox")
            cat_box.setStyleSheet("""
                QFrame#catAllocBox {
                    background-color: #0b1120;
                    border: 1px solid #1e293b;
                    border-radius: 8px;
                }
                QFrame#catAllocBox QLabel {
                    border: none;
                    padding: 0px;
                    background: transparent;
                }
            """)
            cat_lay = QVBoxLayout(cat_box)
            cat_lay.setContentsMargins(12, 8, 12, 8)
            cat_lay.setSpacing(4)

            title_cat = QLabel("Category Allocations:")
            title_cat.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 700;")
            cat_lay.addWidget(title_cat)

            for cb in st["category_breakdown"]:
                crow = QHBoxLayout()
                cn = QLabel(cb["category_name"])
                cn.setStyleSheet("color: #cbd5e1; font-size: 12px;")
                cv = QLabel(f"₹{cb['spent_paise'] / 100:,.0f} / ₹{cb['allocated_paise'] / 100:,.0f} ({cb['utilization_pct']}%)")
                cv.setStyleSheet(f"font-size: 12px; font-weight: 600; color: {'#fb7185' if cb['spent_paise'] > cb['allocated_paise'] else '#94a3b8'};")
                crow.addWidget(cn)
                crow.addStretch()
                crow.addWidget(cv)
                cat_lay.addLayout(crow)

            lay.addWidget(cat_box)

        self.cards_layout.addWidget(card)

    def delete_budget(self, budget_id: int):
        reply = QMessageBox.question(
            self, "Confirm Delete",
            "Are you sure you want to delete this budget? Past transactions will remain intact.",
            QMessageBox.Yes | QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            success, msg = BudgetService.delete_budget(budget_id)
            if success:
                self.load_data()
            else:
                QMessageBox.critical(self, "Error", msg)
