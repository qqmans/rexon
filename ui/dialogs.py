from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from core.i18n import tr


class CredentialsDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QFormLayout(self)

        self.username_edit = QLineEdit()
        self._lbl_login = QLabel()
        layout.addRow(self._lbl_login, self.username_edit)

        self.password_edit = QLineEdit()
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self._lbl_password = QLabel()
        layout.addRow(self._lbl_password, self.password_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("dialog.steam_login_title"))
        self._lbl_login.setText(tr("dialog.login"))
        self.username_edit.setPlaceholderText(tr("dialog.login_ph"))
        self._lbl_password.setText(tr("dialog.password"))
        self.password_edit.setPlaceholderText(tr("dialog.password_ph"))

    def username(self) -> str:
        return self.username_edit.text().strip()

    def password(self) -> str:
        return self.password_edit.text()


class InstallRootDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, *, initial_path: str = "") -> None:
        super().__init__(parent)
        layout = QFormLayout(self)

        self._body = QLabel()
        self._body.setWordWrap(True)
        layout.addRow(self._body)

        path_row = QHBoxLayout()
        self.path_edit = QLineEdit()
        self.path_edit.setText(initial_path)
        path_row.addWidget(self.path_edit)
        self.browse_button = QPushButton()
        self.browse_button.clicked.connect(self._browse)
        path_row.addWidget(self.browse_button)
        self._lbl_path = QLabel()
        layout.addRow(self._lbl_path, path_row)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("dialog.install_root_title"))
        self._body.setText(tr("dialog.install_root_body"))
        self._lbl_path.setText(tr("settings.install_root"))
        self.browse_button.setText(tr("settings.browse"))

    def _browse(self) -> None:
        start = self.path_edit.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(
            self,
            tr("settings.browse_dialog"),
            start,
        )
        if chosen:
            self.path_edit.setText(chosen)

    def path(self) -> str:
        return self.path_edit.text().strip()


class SteamGuardDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QFormLayout(self)

        self.code_edit = QLineEdit()
        self.code_edit.setMaxLength(8)
        self._lbl_code = QLabel()
        layout.addRow(self._lbl_code, self.code_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("dialog.steam_guard_title"))
        self._lbl_code.setText(tr("dialog.code"))

    def code(self) -> str:
        return self.code_edit.text().strip()