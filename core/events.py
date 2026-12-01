"""
Application Event Bus for Kanakkupulla
Provides centralized signals for immediate cross-view reactive updates when financial
entities (accounts, categories, family members, transactions) are created, updated, or deleted.
"""
from PySide6.QtCore import QObject, Signal


class ApplicationEventBus(QObject):
    accounts_changed = Signal()
    categories_changed = Signal()
    members_changed = Signal()
    transactions_changed = Signal()
    data_changed = Signal()


# Global Singleton Instance
AppEvents = ApplicationEventBus()
