from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.config_backup import list_backups
from core.i18n import tr


class ConfigRestoreDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.resize(440, 320)

        layout = QVBoxLayout(self)
        self.pick_label = QLabel()
        layout.addWidget(self.pick_label)

        self.backup_list = QListWidget()
        layout.addWidget(self.backup_list)

        for backup in list_backups():
            files = ", ".join(backup.files)
            item = QListWidgetItem(f"{backup.backup_id}  ·  {files}")
            item.setData(Qt.ItemDataRole.UserRole, backup.backup_id)
            self.backup_list.addItem(item)

        if self.backup_list.count():
            self.backup_list.setCurrentRow(0)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._restore_button = buttons.button(QDialogButtonBox.StandardButton.Ok)
        assert self._restore_button is not None
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        if not self.backup_list.count():
            self.backup_list.addItem(tr("restore.none"))
            self._restore_button.setEnabled(False)

        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("restore.title"))
        self.pick_label.setText(tr("restore.pick"))
        self._restore_button.setText(tr("restore.button"))
        if self.backup_list.count() == 1 and self.selected_backup_id() is None:
            self.backup_list.item(0).setText(tr("restore.none"))

    def selected_backup_id(self) -> str | None:
        item = self.backup_list.currentItem()
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data if isinstance(data, str) else None