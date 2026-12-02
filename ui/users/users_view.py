"""
User Management View & Dialog
Permits viewing, adding, and editing family members / application users with roles.
"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, 
    QTableWidget, QTableWidgetItem, QHeaderView, QDialog, 
    QLineEdit, QComboBox, QMessageBox, QFrame
)
from PySide6.QtCore import Qt
from core.user_service import UserService
from core.authentication import AuthService
from config.constants import UserRole
from core.financial_utils import format_date
from ui.dialog_helper import fit_dialog_to_screen, make_dialog_scroll_area, wire_refresh_button
from ui.table_helper import configure_fintech_table, USERS_WIDTHS

class UserEditDialog(QDialog):
    def __init__(self, user=None, parent=None):
        super().__init__(parent)
        self.user = user
        self.is_edit = user is not None
        self.setWindowTitle("Edit User" if self.is_edit else "Add New Member / User")
        fit_dialog_to_screen(self, 440, 520 if self.is_edit else 450, min_w=400, min_h=380)
        self.init_ui()

    def init_ui(self):
        outer_layout = QVBoxLayout(self)
        outer_layout.setSpacing(10)
        outer_layout.setContentsMargins(20, 18, 20, 18)

        form_body = QWidget()
        layout = QVBoxLayout(form_body)
        layout.setSpacing(10)
        layout.setContentsMargins(4, 2, 6, 4)

        # Full Name
        layout.addWidget(QLabel("Full Name / Display Name:"))
        self.name_input = QLineEdit()
        self.name_input.setFixedHeight(38)
        self.name_input.setPlaceholderText("e.g. Arun Kumar, Child 1, Father")
        if self.is_edit:
            self.name_input.setText(self.user.full_name)
        layout.addWidget(self.name_input)

        # Username
        layout.addWidget(QLabel("Username:"))
        self.user_input = QLineEdit()
        self.user_input.setFixedHeight(38)
        self.user_input.setPlaceholderText("Unique login name")
        if self.is_edit:
            self.user_input.setText(self.user.username)
            self.user_input.setEnabled(False) # Username cannot be changed
        layout.addWidget(self.user_input)

        # Password
        layout.addWidget(QLabel("Password" + (" (leave blank to keep unchanged):" if self.is_edit else ":")))
        self.pwd_input = QLineEdit()
        self.pwd_input.setFixedHeight(38)
        self.pwd_input.setEchoMode(QLineEdit.Password)
        self.pwd_input.setPlaceholderText("At least 6 characters")
        layout.addWidget(self.pwd_input)

        # Role
        layout.addWidget(QLabel("Role:"))
        self.role_combo = QComboBox()
        self.role_combo.setFixedHeight(38)
        self.role_combo.addItems([UserRole.STANDARD.value, UserRole.ADMIN.value, UserRole.VIEWER.value])
        if self.is_edit and self.user.role:
            r_idx = self.role_combo.findText(self.user.role, Qt.MatchFixedString)
            if r_idx >= 0:
                self.role_combo.setCurrentIndex(r_idx)
            else:
                self.role_combo.addItem(self.user.role)
                self.role_combo.setCurrentIndex(self.role_combo.count() - 1)
        layout.addWidget(self.role_combo)

        # Status
        if self.is_edit:
            layout.addWidget(QLabel("Status:"))
            self.status_combo = QComboBox()
            self.status_combo.setFixedHeight(38)
            self.status_combo.addItems(["active", "disabled"])
            if self.user.status:
                s_idx = self.status_combo.findText(self.user.status, Qt.MatchFixedString)
                if s_idx >= 0:
                    self.status_combo.setCurrentIndex(s_idx)
            layout.addWidget(self.status_combo)

        layout.addStretch(1)

        outer_layout.addWidget(make_dialog_scroll_area(form_body), stretch=1)

        # Action Buttons (Pinned bottom)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(10)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.setFixedHeight(42)
        cancel_btn.clicked.connect(self.reject)

        self.save_btn = QPushButton("Save User")
        self.save_btn.setFixedHeight(42)
        self.save_btn.setCursor(Qt.PointingHandCursor)
        self.save_btn.setProperty("class", "PrimaryBtn")
        self.save_btn.clicked.connect(self.save)

        btn_row.addWidget(cancel_btn, 1)
        btn_row.addWidget(self.save_btn, 2)
        outer_layout.addLayout(btn_row)

    def save(self):
        name = self.name_input.text().strip()
        username = self.user_input.text().strip()
        password = self.pwd_input.text().strip()
        role = self.role_combo.currentText()

        if not name:
            QMessageBox.warning(self, "Validation", "Full name is required.")
            return

        if not self.is_edit:
            if not username or not password:
                QMessageBox.warning(self, "Validation", "Username and password are required.")
                return
            success, msg, _ = UserService.create_user(username, name, password, role)
            if success:
                self.accept()
            else:
                QMessageBox.critical(self, "Error", msg)
        else:
            status = self.status_combo.currentText()
            pwd_to_update = password if password else None
            success, msg = UserService.update_user(self.user.id, name, role, status, pwd_to_update)
            if success:
                self.accept()
            else:
                QMessageBox.critical(self, "Error", msg)


class UsersView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.load_users()

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        # Header bar
        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title = QLabel("Family & User Management")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #38bdf8;")
        sub = QLabel("Manage users, family members, roles, and transaction permissions")
        sub.setStyleSheet("color: #94a3b8; font-size: 13px;")
        title_box.addWidget(title)
        title_box.addWidget(sub)
        header.addLayout(title_box)
        header.addStretch()

        self.add_btn = QPushButton("+ Add Member / User")
        self.add_btn.setProperty("class", "PrimaryBtn")
        self.add_btn.clicked.connect(self.open_add_dialog)
        header.addWidget(self.add_btn)

        layout.addLayout(header)

        # Users Table
        self.table = QTableWidget()
        self.table.setColumnCount(6)
        self.table.setHorizontalHeaderLabels(["ID", "Name", "Username", "Role", "Status", "Date Added"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.doubleClicked.connect(self.open_edit_dialog)
        configure_fintech_table(self.table, stretch_col=1, col_widths=USERS_WIDTHS)
        layout.addWidget(self.table)

        # Bottom Actions
        actions_bar = QHBoxLayout()
        self.edit_btn = QPushButton("Edit Selected User")
        self.edit_btn.clicked.connect(self.open_edit_dialog)
        actions_bar.addWidget(self.edit_btn)

        self.del_btn = QPushButton("Delete Selected User")
        self.del_btn.setStyleSheet("color: #ef4444; border: 1px solid #ef4444; padding: 6px 14px; border-radius: 6px;")
        self.del_btn.clicked.connect(self.delete_selected)
        actions_bar.addWidget(self.del_btn)
        actions_bar.addStretch()

        refresh_btn = QPushButton("Refresh")
        wire_refresh_button(refresh_btn, self.refresh)
        actions_bar.addWidget(refresh_btn)

        layout.addLayout(actions_bar)

    def refresh(self):
        self.load_users()

    def load_users(self):
        users = UserService.get_all_users()
        self.table.setRowCount(len(users))
        for row, u in enumerate(users):
            id_item = QTableWidgetItem(str(u.id))
            id_item.setData(Qt.UserRole, u)
            self.table.setItem(row, 0, id_item)
            self.table.setItem(row, 1, QTableWidgetItem(u.full_name))
            self.table.setItem(row, 2, QTableWidgetItem(u.username))
            self.table.setItem(row, 3, QTableWidgetItem(u.role.capitalize()))
            self.table.setItem(row, 4, QTableWidgetItem(u.status.capitalize()))
            self.table.setItem(row, 5, QTableWidgetItem(format_date(u.created_at.date())))

    def open_add_dialog(self):
        dlg = UserEditDialog(parent=self)
        if dlg.exec():
            self.load_users()

    def open_edit_dialog(self):
        curr_row = self.table.currentRow()
        if curr_row < 0:
            QMessageBox.information(self, "Selection", "Please select a user to edit.")
            return
        user_item = self.table.item(curr_row, 0)
        user = user_item.data(Qt.UserRole)
        dlg = UserEditDialog(user=user, parent=self)
        if dlg.exec():
            self.load_users()

    def delete_selected(self):
        curr_row = self.table.currentRow()
        if curr_row < 0:
            QMessageBox.information(self, "Selection", "Please select a user to delete.")
            return
        user_item = self.table.item(curr_row, 0)
        user = user_item.data(Qt.UserRole)
        if user.id == 1:
            QMessageBox.warning(self, "Forbidden", "Cannot delete or deactivate the primary administrator.")
            return
        confirm = QMessageBox.question(
            self,
            "Confirm Delete",
            f"Are you sure you want to deactivate/delete user '{user.full_name}'?",
            QMessageBox.Yes | QMessageBox.No
        )
        if confirm == QMessageBox.Yes:
            ok, msg = UserService.delete_user(user.id)
            if ok:
                QMessageBox.information(self, "Success", "User deactivated successfully.")
                self.load_users()
            else:
                QMessageBox.critical(self, "Error", msg)
