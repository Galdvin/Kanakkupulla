"""
Financial Planning & Forecasting View:
Simulates cash runway, 12-month forward cash flows, inflation impacts,
and multi-year savings trajectories.
"""
from typing import Optional
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QDoubleSpinBox,
    QLineEdit, QFrame, QScrollArea
)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from analytics.forecasting import ForecastingEngine
from core.events import AppEvents
from ui.table_helper import configure_fintech_table, PLANNING_WIDTHS

PLANNING_SPIN_STYLE = """
QDoubleSpinBox {
    background-color: #1e293b;
    color: #f8fafc;
    border: 1px solid #334155;
    border-radius: 6px;
    padding-left: 10px;
    padding-right: 24px;
    font-size: 12px;
    font-weight: 600;
}
QDoubleSpinBox:focus {
    border: 1px solid #14b8a6;
}
QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #334155;
    border-bottom: 1px solid #334155;
    border-top-right-radius: 5px;
    background-color: #0f172a;
}
QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border-left: 1px solid #334155;
    border-bottom-right-radius: 5px;
    background-color: #0f172a;
}
QDoubleSpinBox::up-button:hover, QDoubleSpinBox::down-button:hover {
    background-color: #334155;
}
QDoubleSpinBox::up-arrow {
    width: 0px; height: 0px;
    border-left: 3.5px solid transparent;
    border-right: 3.5px solid transparent;
    border-bottom: 4.5px solid #cbd5e1;
}
QDoubleSpinBox::down-arrow {
    width: 0px; height: 0px;
    border-left: 3.5px solid transparent;
    border-right: 3.5px solid transparent;
    border-top: 4.5px solid #cbd5e1;
}
"""


class FinancialPlanningView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        # Page-level smooth scroll area so entire planning view scrolls uninterruptedly if needed
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")

        container = QWidget()
        container.setStyleSheet("background-color: transparent;")
        self.layout = QVBoxLayout(container)
        self.layout.setContentsMargins(20, 16, 20, 16)
        self.layout.setSpacing(10)

        # 1. Compact Header Bar
        header_layout = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(2)
        title_lbl = QLabel("Financial Planning & Projections Engine")
        title_lbl.setStyleSheet("font-size: 19px; font-weight: 700; color: #f8fafc;")
        sub_lbl = QLabel("Cash runway buffer, inflation stress-testing, and 12-month forward cash flow simulation")
        sub_lbl.setStyleSheet("font-size: 12px; color: #94a3b8;")
        title_box.addWidget(title_lbl)
        title_box.addWidget(sub_lbl)
        header_layout.addLayout(title_box)
        header_layout.addStretch()
        self.layout.addLayout(header_layout)

        # 2. Compact Cash Runway Banner (ID-scoped so inner labels never get border boxes)
        self.runway_banner = QFrame()
        self.runway_banner.setObjectName("runwayBanner")
        self.runway_banner.setFixedHeight(68)
        self.runway_banner.setStyleSheet("""
            QFrame#runwayBanner {
                background-color: #111827;
                border: 1px solid #1e293b;
                border-radius: 8px;
            }
            QFrame#runwayBanner QLabel {
                border: none;
                padding: 0px;
                background: transparent;
            }
        """)
        self.runway_layout = QHBoxLayout(self.runway_banner)
        self.runway_layout.setContentsMargins(16, 8, 16, 8)
        self.runway_layout.setSpacing(16)
        self.layout.addWidget(self.runway_banner)

        # 3. Compact Assumptions Controls Bar (ID-scoped)
        assumptions_frame = QFrame()
        assumptions_frame.setObjectName("assumptionsBar")
        assumptions_frame.setStyleSheet("""
            QFrame#assumptionsBar {
                background-color: #0f172a;
                border-radius: 8px;
                border: 1px solid #1e293b;
            }
            QFrame#assumptionsBar QLabel {
                border: none;
                padding: 0px;
                background: transparent;
                color: #94a3b8;
                font-size: 12px;
                font-weight: 600;
            }
        """)
        assump_lay = QHBoxLayout(assumptions_frame)
        assump_lay.setContentsMargins(12, 8, 12, 8)
        assump_lay.setSpacing(8)

        # Inflation input
        assump_lay.addWidget(QLabel("Inflation (%):"))
        self.inflation_spin = QDoubleSpinBox()
        self.inflation_spin.setRange(0.0, 30.0)
        self.inflation_spin.setValue(6.0)
        self.inflation_spin.setSingleStep(0.5)
        self.inflation_spin.setFixedHeight(32)
        self.inflation_spin.setMinimumWidth(78)
        self.inflation_spin.setStyleSheet(PLANNING_SPIN_STYLE)
        assump_lay.addWidget(self.inflation_spin)

        # Income Growth input
        assump_lay.addWidget(QLabel("Growth (%):"))
        self.growth_spin = QDoubleSpinBox()
        self.growth_spin.setRange(0.0, 40.0)
        self.growth_spin.setValue(8.0)
        self.growth_spin.setSingleStep(0.5)
        self.growth_spin.setFixedHeight(32)
        self.growth_spin.setMinimumWidth(78)
        self.growth_spin.setStyleSheet(PLANNING_SPIN_STYLE)
        assump_lay.addWidget(self.growth_spin)

        # Custom Baseline Income
        assump_lay.addWidget(QLabel("Monthly Income (₹):"))
        self.income_input = QLineEdit()
        self.income_input.setPlaceholderText("Auto from history")
        self.income_input.setFixedHeight(32)
        self.income_input.setFixedWidth(125)
        self.income_input.setStyleSheet("""
            QLineEdit {
                background-color: #1e293b;
                color: #f8fafc;
                padding: 0 10px;
                border-radius: 6px;
                border: 1px solid #334155;
                font-size: 12px;
            }
            QLineEdit:focus { border: 1px solid #14b8a6; }
        """)
        assump_lay.addWidget(self.income_input)

        assump_lay.addStretch()

        recalc_btn = QPushButton("🔄 Run Simulation")
        recalc_btn.setFixedHeight(32)
        recalc_btn.setCursor(Qt.PointingHandCursor)
        recalc_btn.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: white;
                font-weight: 700;
                font-size: 12px;
                padding: 0 12px;
                border-radius: 6px;
                border: none;
            }
            QPushButton:hover { background-color: #0369a1; }
        """)
        recalc_btn.clicked.connect(self.load_data)
        assump_lay.addWidget(recalc_btn)

        reset_btn = QPushButton("↺ Reset")
        reset_btn.setFixedHeight(32)
        reset_btn.setCursor(Qt.PointingHandCursor)
        reset_btn.setToolTip("Reset simulation inputs to defaults and reload from database")
        reset_btn.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #cbd5e1;
                font-weight: 600;
                font-size: 12px;
                padding: 0 12px;
                border-radius: 6px;
                border: 1px solid #334155;
            }
            QPushButton:hover { background-color: #334155; color: #ffffff; }
        """)
        reset_btn.clicked.connect(self.reset_simulation)
        assump_lay.addWidget(reset_btn)

        self.layout.addWidget(assumptions_frame)

        # 4. 12-Month Projections Table (Large, primary focus, crisp untruncated headers)
        table_header_row = QHBoxLayout()
        table_title = QLabel("12-Month Forward Cash Flow Trajectory")
        table_title.setStyleSheet("font-size: 14px; font-weight: 700; color: #38bdf8;")
        table_header_row.addWidget(table_title)
        table_header_row.addStretch()
        hint_lbl = QLabel("Tip: All 12 months projected using active EMIs, recurring bills & baseline spending")
        hint_lbl.setStyleSheet("font-size: 11px; color: #64748b;")
        table_header_row.addWidget(hint_lbl)
        self.layout.addLayout(table_header_row)

        self.table = QTableWidget()
        self.table.setColumnCount(8)
        self.table.setHorizontalHeaderLabels([
            "Month", "Projected Income", "Fixed Obligations", "Variable Expenses",
            "Total Outflow", "Net Surplus", "Projected Balance", "Savings Rate"
        ])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setMinimumHeight(530)
        configure_fintech_table(self.table, stretch_col=None, col_widths=PLANNING_WIDTHS, row_height=38, header_height=42)
        self.table.horizontalHeader().setStretchLastSection(False)
        self.layout.addWidget(self.table, stretch=1)

        self.scroll.setWidget(container)
        outer_layout.addWidget(self.scroll)

        self.load_data()
        AppEvents.accounts_changed.connect(self.load_data)
        AppEvents.transactions_changed.connect(self.load_data)
        AppEvents.data_changed.connect(self.load_data)

    def refresh(self):
        self.load_data()

    def reset_simulation(self):
        self.inflation_spin.setValue(6.0)
        self.growth_spin.setValue(8.0)
        self.income_input.clear()
        self.load_data()

    def load_data(self):
        # 1. Update Compact Runway Banner
        runway_info = ForecastingEngine.get_cash_runway()
        while self.runway_layout.count():
            item = self.runway_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
            elif item.layout():
                sub_lay = item.layout()
                while sub_lay.count():
                    sub_it = sub_lay.takeAt(0)
                    if sub_it.widget():
                        sub_it.widget().deleteLater()

        # Left: Runway title + metric + inline badge
        v_left = QVBoxLayout()
        v_left.setSpacing(2)
        runway_title = QLabel("CASH BUFFER RUNWAY")
        runway_title.setStyleSheet("color: #94a3b8; font-size: 10px; font-weight: 700; letter-spacing: 0.5px;")
        v_left.addWidget(runway_title)

        val_row = QHBoxLayout()
        val_row.setSpacing(10)
        runway_val = QLabel(f"{runway_info['runway_months']} Months")
        runway_val.setStyleSheet(f"color: {runway_info['health_color']}; font-size: 20px; font-weight: 800;")
        status_lbl = QLabel(f"● {runway_info['health_status']}")
        status_lbl.setStyleSheet(
            f"color: {runway_info['health_color']}; font-weight: 700; font-size: 11px; "
            f"background-color: rgba(255,255,255,0.05); border-radius: 5px; padding: 2px 8px;"
        )
        val_row.addWidget(runway_val)
        val_row.addWidget(status_lbl)
        val_row.addStretch()
        v_left.addLayout(val_row)
        self.runway_layout.addLayout(v_left)

        self.runway_layout.addStretch()

        # Right: Reserves & Burn rate cleanly stacked in 2 compact rows
        v_right = QVBoxLayout()
        v_right.setSpacing(3)
        top_metrics = QHBoxLayout()
        top_metrics.setSpacing(18)

        l_lbl = QLabel(f"Liquid Reserves: ₹{runway_info['total_liquid_paise'] / 100:,.2f}")
        l_lbl.setStyleSheet("color: #38bdf8; font-size: 13px; font-weight: 700;")
        b_lbl = QLabel(f"Monthly Burn: ₹{runway_info['total_monthly_burn_paise'] / 100:,.2f}")
        b_lbl.setStyleSheet("color: #fb7185; font-size: 13px; font-weight: 700;")
        top_metrics.addWidget(l_lbl)
        top_metrics.addWidget(b_lbl)
        top_metrics.setAlignment(Qt.AlignRight)

        sub_burn = (
            f"EMIs: ₹{runway_info['monthly_emi_paise']/100:,.0f}  •  "
            f"Recurring: ₹{runway_info['monthly_recurring_paise']/100:,.0f}  •  "
            f"Living: ₹{runway_info['monthly_variable_paise']/100:,.0f}"
        )
        sb_lbl = QLabel(sub_burn)
        sb_lbl.setAlignment(Qt.AlignRight)
        sb_lbl.setStyleSheet("color: #94a3b8; font-size: 11px;")

        v_right.addLayout(top_metrics)
        v_right.addWidget(sb_lbl)
        self.runway_layout.addLayout(v_right)

        # 2. 12-Month Projections Simulation
        inf = self.inflation_spin.value()
        gr = self.growth_spin.value()

        custom_inc_paise = None
        if self.income_input.text().strip():
            try:
                custom_inc_paise = int(round(float(self.income_input.text().strip()) * 100))
            except ValueError:
                pass

        proj_data = ForecastingEngine.project_12_month_cashflow(
            annual_inflation_pct=inf,
            expected_income_growth_pct=gr,
            custom_monthly_income_paise=custom_inc_paise
        )

        projections = proj_data["monthly_projections"]
        self.table.setRowCount(len(projections))

        for row, p in enumerate(projections):
            # Month Label
            m_it = QTableWidgetItem(p["month_label"])
            m_it.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            self.table.setItem(row, 0, m_it)

            # Income
            inc_it = QTableWidgetItem(f"₹{p['projected_income_paise'] / 100:,.0f}")
            inc_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 1, inc_it)

            # Fixed Obligations
            fix_it = QTableWidgetItem(f"₹{p['fixed_obligations_paise'] / 100:,.0f}")
            fix_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 2, fix_it)

            # Variable Expenses
            var_it = QTableWidgetItem(f"₹{p['variable_expenses_paise'] / 100:,.0f}")
            var_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.table.setItem(row, 3, var_it)

            # Total Outflow
            out_it = QTableWidgetItem(f"₹{p['total_expenses_paise'] / 100:,.0f}")
            out_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            out_it.setForeground(QColor("#fb7185"))
            self.table.setItem(row, 4, out_it)

            # Net Surplus
            net_val = p["net_savings_paise"]
            net_it = QTableWidgetItem(f"{'+' if net_val >= 0 else ''}₹{net_val / 100:,.0f}")
            net_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            net_it.setForeground(QColor("#10b981") if net_val >= 0 else QColor("#fb7185"))
            self.table.setItem(row, 5, net_it)

            # Cumulative Bank Balance
            bal_it = QTableWidgetItem(f"₹{p['cumulative_balance_paise'] / 100:,.0f}")
            bal_it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            bal_it.setForeground(QColor("#38bdf8"))
            self.table.setItem(row, 6, bal_it)

            # Savings Rate %
            rate_it = QTableWidgetItem(f"{p['savings_rate_pct']}%")
            rate_it.setTextAlignment(Qt.AlignCenter)
            self.table.setItem(row, 7, rate_it)
