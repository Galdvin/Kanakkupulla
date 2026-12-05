"""
Fintech Table Styling & Column Layout Helper
Provides consistent, modern column sizing, row padding, and header clarity across all tables in Kanakkupulla.
"""
import textwrap
from typing import Optional, Dict
from PySide6.QtWidgets import QTableWidget, QHeaderView
from PySide6.QtCore import Qt


def format_cell_tooltip(text: str, width: int = 64) -> str:
    """Wraps long cell text cleanly so hover tooltips show the full content without overflowing horizontally."""
    if not text or text.strip() == "-":
        return ""
    return "\n".join(textwrap.fill(line, width=width) for line in str(text).splitlines())


# Standard Column Width Presets for all application views
EXPENSES_DAILY_WIDTHS = {
    0: 65,   # ID
    1: 130,  # Date (dd-MM-yyyy fits comfortably with zero truncation)
    2: 190,  # Title (Stretch)
    3: 150,  # Category
    4: 140,  # Paid By
    5: 140,  # Expense For
    6: 180,  # Account / Mode
    7: 115,  # Attachments
    8: 140,  # Amount (₹)
}

EXPENSES_OCCASIONAL_WIDTHS = {
    0: 65,   # ID
    1: 130,  # Date
    2: 190,  # Title (Stretch)
    3: 160,  # Event / Occasion
    4: 145,  # Category
    5: 135,  # Paid By
    6: 135,  # Expense For
    7: 175,  # Account / Mode
    8: 115,  # Attachments
    9: 140,  # Amount (₹)
}

INCOME_WIDTHS = {
    0: 65,   # ID
    1: 130,  # Date
    2: 190,  # Source / Title (Stretch)
    3: 140,  # Received By
    4: 170,  # Credited Account
    5: 140,  # Payment Mode
    6: 130,  # Ref No
    7: 140,  # Amount (₹)
}

ACCOUNTS_WIDTHS = {
    0: 65,   # ID
    1: 200,  # Account Name (Stretch)
    2: 150,  # Account Type
    3: 170,  # Institution
    4: 145,  # Opening Balance
    5: 155,  # Current Balance
}

LEDGER_WIDTHS = {
    0: 70,   # Entry ID
    1: 70,   # Txn ID
    2: 110,  # Date
    3: 180,  # Account
    4: 180,  # Description (Stretch)
    5: 130,  # Debit (₹)
    6: 130,  # Credit (₹)
}

PASSBOOK_WIDTHS = {
    0: 70,   # Txn ID
    1: 110,  # Date
    2: 160,  # Account
    3: 180,  # Description (Stretch)
    4: 140,  # Category / Head
    5: 135,  # Debits / Money Out (₹)
    6: 135,  # Credits / Money In (₹)
}

SUBSCRIPTION_WIDTHS = {
    0: 190,  # Subscription (Stretch)
    1: 120,  # Frequency
    2: 130,  # Billed Amount
    3: 130,  # Monthly Cost
    4: 130,  # Annual Cost
    5: 130,  # Next Renewal
    6: 100,  # Status
}

INVESTMENTS_WIDTHS = {
    0: 190,  # Asset Name (Stretch)
    1: 120,  # Type
    2: 120,  # Units / Quantity
    3: 130,  # Avg Buy Price
    4: 130,  # Current Price
    5: 140,  # Invested Amount
    6: 140,  # Current Value
    7: 140,  # Unrealized P&L
}

RECURRING_WIDTHS = {
    0: 190,  # Rule Name (Stretch)
    1: 105,  # Type
    2: 115,  # Frequency
    3: 130,  # Next Due Date
    4: 135,  # Amount (₹)
    5: 145,  # Category
    6: 155,  # Account
    7: 105,  # Status
}

PLANNING_WIDTHS = {
    0: 95,   # Month
    1: 158,  # Projected Income
    2: 158,  # Fixed Obligations
    3: 162,  # Variable Expenses
    4: 136,  # Total Outflow
    5: 125,  # Net Surplus
    6: 164,  # Projected Balance
    7: 122,  # Savings Rate
}

USERS_WIDTHS = {
    0: 65,   # ID
    1: 190,  # Name (Stretch)
    2: 140,  # Username
    3: 120,  # Role
    4: 110,  # Status
    5: 130,  # Date Added
}

BACKUP_WIDTHS = {
    0: 260,  # Filename (Stretch)
    1: 175,  # Created At
    2: 110,  # Size
    3: 120,  # Type
}

BUDGET_CATEGORY_WIDTHS = {
    0: 240,  # Category (Stretch)
    1: 150,  # Allocated (₹)
}

REPORTS_CAT_WIDTHS = {
    0: 165,  # Category (Stretch)
    1: 68,   # Count
    2: 112,  # Total (₹)
    3: 75,   # Share
}

REPORTS_MEMBER_WIDTHS = {
    0: 140,  # Member (Stretch)
    1: 82,   # Role
    2: 102,  # Paid (₹)
    3: 118,  # Benefited (₹)
    4: 102,  # Net (₹)
}


def configure_fintech_table(
    table: QTableWidget,
    stretch_col: Optional[int] = None,
    col_widths: Optional[Dict[int, int]] = None,
    min_col_width: int = 75,
    row_height: int = 38,
    header_height: int = 42,
    alternating_rows: bool = True
) -> None:
    """
    Standardizes table layout and typography across Kanakkupulla:
    - Eliminates cramped, truncated column headers.
    - Enables interactive user dragging so users can resize columns on the fly.
    - Sets minimum column sizes to prevent title merging.
    - Sets generous default column widths.
    - Allows designated columns (e.g., Title/Description) to stretch flexibly.
    - Sets modern 38-42px row heights.
    """
    table.setAlternatingRowColors(alternating_rows)
    table.setShowGrid(True)
    table.setWordWrap(False)
    
    # Configure vertical header (row heights)
    v_header = table.verticalHeader()
    v_header.setVisible(False)
    v_header.setDefaultSectionSize(row_height)
    
    # Configure horizontal header
    h_header = table.horizontalHeader()
    h_header.setHighlightSections(False)
    h_header.setMinimumSectionSize(min_col_width)
    h_header.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    h_header.setFixedHeight(header_height)
    
    col_count = table.columnCount()
    
    # By default, make all columns Interactive so users can drag-resize them
    for col in range(col_count):
        h_header.setSectionResizeMode(col, QHeaderView.Interactive)
    
    # Apply custom column widths if provided
    if col_widths:
        for col, width in col_widths.items():
            if col < col_count:
                table.setColumnWidth(col, width)
                
    # If a stretch column is specified, make it stretch to fill remaining room
    if stretch_col is not None and stretch_col < col_count:
        h_header.setSectionResizeMode(stretch_col, QHeaderView.Stretch)

    # Enable mouse tracking & automatic hover tooltips for truncated/long cells across all tables
    table.setMouseTracking(True)
    table.viewport().setMouseTracking(True)
    if not table.property("_fintech_tooltip_wired"):
        table.setProperty("_fintech_tooltip_wired", True)

        def _on_cell_entered(index):
            item = table.item(index.row(), index.column())
            if item and not item.data(Qt.ToolTipRole):
                txt = item.text().strip()
                if txt and txt != "-":
                    item.setToolTip(format_cell_tooltip(txt))

        table.entered.connect(_on_cell_entered)
