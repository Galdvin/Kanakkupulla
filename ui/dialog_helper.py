"""
Shared Dialog Sizing & Scrolling Helpers
Ensures every popup dialog across Kanakkupulla opens at a comfortable size
within the user's available screen geometry (never clipped behind the Windows taskbar)
with scrollable form content and always-visible top headers and bottom action buttons.
"""
from typing import Callable
from PySide6.QtWidgets import QDialog, QWidget, QScrollArea, QFrame, QApplication, QPushButton, QVBoxLayout, QLabel
from PySide6.QtCore import Qt, QTimer


def fit_dialog_to_screen(
    dialog: QDialog,
    pref_w: int,
    pref_h: int,
    min_w: int = 440,
    min_h: int = 380,
) -> None:
    """
    Sizes a QDialog comfortably inside the active screen's availableGeometry
    (leaving margin for OS titlebar and taskbar) and centers it cleanly.
    """
    parent = dialog.parentWidget()
    screen = parent.screen() if parent else QApplication.primaryScreen()
    if screen:
        avail = screen.availableGeometry()
        max_w = max(360, avail.width() - 48)
        max_h = max(360, avail.height() - 68)
        w = min(pref_w, max_w)
        h = min(pref_h, max_h)
        dialog.setMinimumSize(min(min_w, w), min(min_h, h))
        dialog.resize(w, h)
        # Center on parent or available screen
        x = avail.left() + max(0, (avail.width() - w) // 2)
        y = avail.top() + max(12, (avail.height() - h - 32) // 2)
        dialog.move(x, y)
    else:
        dialog.setMinimumSize(min_w, min_h)
        dialog.resize(pref_w, pref_h)


def make_dialog_scroll_area(content_widget: QWidget) -> QScrollArea:
    """Wraps a form container widget in a clean, borderless transparent QScrollArea."""
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.NoFrame)
    scroll.setStyleSheet("QScrollArea { background-color: transparent; border: none; }")
    content_widget.setStyleSheet("background-color: transparent;" if not content_widget.styleSheet() else content_widget.styleSheet())
    scroll.setWidget(content_widget)
    return scroll


def wire_refresh_button(btn: QPushButton, callback: Callable[[], None], default_text: str = "Refresh") -> None:
    """
    Connects a Refresh QPushButton to its view reload callback and provides
    brief visual confirmation when clicked.
    """
    btn.setCursor(Qt.PointingHandCursor)

    def _on_click():
        callback()
        btn.setText("✓ Updated")
        QTimer.singleShot(900, lambda: btn.setText(default_text))

    btn.clicked.connect(_on_click)


def make_kpi_card(title: str, value: str, val_color: str, height: int = 68) -> QFrame:
    """
    Creates a compact, ID-scoped KPI summary card so padding and borders
    never cascade onto child QLabel widgets.
    """
    card = QFrame()
    card.setObjectName("fintechKpiCard")
    card.setFixedHeight(height)
    card.setStyleSheet("""
        QFrame#fintechKpiCard {
            background-color: #111827;
            border: 1px solid #1e293b;
            border-radius: 8px;
        }
        QFrame#fintechKpiCard QLabel {
            border: none;
            padding: 0px;
            background: transparent;
        }
    """)
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 10, 14, 10)
    lay.setSpacing(4)
    t_lbl = QLabel(title)
    t_lbl.setStyleSheet("color: #94a3b8; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.4px;")
    v_lbl = QLabel(value)
    v_lbl.setStyleSheet(f"color: {val_color}; font-size: 19px; font-weight: 800;")
    lay.addWidget(t_lbl)
    lay.addWidget(v_lbl)
    return card
