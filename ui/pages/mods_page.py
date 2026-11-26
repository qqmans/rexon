from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from ui.mods_tab import ModsTabWidget


class ModsPage(QWidget):
    def __init__(self, mods_tab: ModsTabWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(mods_tab)
        self.mods_tab = mods_tab