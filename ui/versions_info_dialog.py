from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout, QWidget

from core.i18n import tr
from core.manifest_probe import STEAMDB_MANIFESTS_URL


class VersionsInfoDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)

        self._body = QLabel()
        self._body.setWordWrap(True)
        self._body.setTextFormat(Qt.TextFormat.RichText)
        self._body.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextBrowserInteraction
        )
        self._body.setOpenExternalLinks(True)
        layout.addWidget(self._body)

        self.close_button = QPushButton()
        self.close_button.clicked.connect(self.accept)
        layout.addWidget(self.close_button, alignment=Qt.AlignmentFlag.AlignRight)

        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("versions_info.title"))
        self._body.setText(
            tr("versions_info.body", steamdb_url=STEAMDB_MANIFESTS_URL)
        )
        self.close_button.setText(tr("versions_info.close"))