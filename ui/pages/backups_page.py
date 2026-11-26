from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from core.i18n import tr


class BackupsPage(QWidget):
    backup_requested = Signal()
    restore_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.title_label = QLabel()
        font = self.title_label.font()
        font.setBold(True)
        self.title_label.setFont(font)
        layout.addWidget(self.title_label)

        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setObjectName("StatusMuted")
        layout.addWidget(self.hint_label)

        self.backup_button = QPushButton()
        self.backup_button.setObjectName("PrimaryButton")
        self.backup_button.clicked.connect(self.backup_requested.emit)
        layout.addWidget(self.backup_button)

        self.restore_button = QPushButton()
        self.restore_button.clicked.connect(self.restore_requested.emit)
        layout.addWidget(self.restore_button)

        layout.addStretch()
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.title_label.setText(tr("backups.title"))
        self.hint_label.setText(tr("backups.hint"))
        self.backup_button.setText(tr("backups.create"))
        self.restore_button.setText(tr("backups.restore"))