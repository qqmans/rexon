from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QLabel, QScrollArea, QVBoxLayout, QWidget

from core.game_detect import LaunchTarget
from ui.widgets.version_card import VersionCard


def _target_key(target: LaunchTarget) -> str:
    return str(target.root.resolve())


class VersionsPage(QWidget):
    selection_changed = Signal(object)
    download_requested = Signal(object)
    delete_requested = Signal(object)
    open_folder_requested = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._cards: dict[str, VersionCard] = {}
        self._selected_key: str | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        self.hint_label.setObjectName("StatusMuted")
        layout.addWidget(self.hint_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self._cards_host = QWidget()
        self._cards_layout = QVBoxLayout(self._cards_host)
        self._cards_layout.setContentsMargins(0, 0, 0, 0)
        self._cards_layout.setSpacing(12)
        self._cards_layout.addStretch()
        scroll.setWidget(self._cards_host)
        layout.addWidget(scroll, stretch=1)

        self.auth_status_label = QLabel()
        self.auth_status_label.setWordWrap(True)
        self.auth_status_label.hide()
        layout.addWidget(self.auth_status_label)

    def set_hint(self, text: str) -> None:
        self.hint_label.setText(text)

    def retranslate_ui(self) -> None:
        for card in self._cards.values():
            card.retranslate_ui()

    def set_targets(self, targets: list[LaunchTarget]) -> None:
        while self._cards_layout.count() > 1:
            item = self._cards_layout.takeAt(0)
            if item is None:
                break
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._cards.clear()
        self._selected_key = None

        for target in targets:
            card = VersionCard(target, parent=self._cards_host)
            key = _target_key(target)
            self._cards[key] = card
            card.clicked.connect(self._on_card_clicked)
            card.download_clicked.connect(self._on_download_clicked)
            card.delete_clicked.connect(self._on_delete_clicked)
            card.open_folder_clicked.connect(self._on_open_folder_clicked)
            self._cards_layout.insertWidget(self._cards_layout.count() - 1, card)

    def select_target(self, target: LaunchTarget | None) -> None:
        key = _target_key(target) if target is not None else None
        self._set_selected_key(key)

    def select_version_name(self, version_name: str, _steam_key: str = "") -> None:
        from core.profiles import STEAM_VERSION_KEY

        for key, card in self._cards.items():
            t = card.target()
            if version_name == STEAM_VERSION_KEY and t.kind == "steam":
                self._set_selected_key(key)
                return
            if t.version is not None and t.version.name == version_name:
                self._set_selected_key(key)
                return

    def _on_card_clicked(self, target: LaunchTarget) -> None:
        self._set_selected_key(_target_key(target))
        self.selection_changed.emit(target)

    def _on_download_clicked(self, target: LaunchTarget) -> None:
        self.download_requested.emit(target)

    def _on_delete_clicked(self, target: LaunchTarget) -> None:
        self.delete_requested.emit(target)

    def _on_open_folder_clicked(self, target: LaunchTarget) -> None:
        self.open_folder_requested.emit(target)

    def _set_selected_key(self, key: str | None) -> None:
        if self._selected_key == key:
            return
        if self._selected_key and self._selected_key in self._cards:
            self._cards[self._selected_key].set_selected(False)
        self._selected_key = key
        if key and key in self._cards:
            self._cards[key].set_selected(True)
            self.selection_changed.emit(self._cards[key].target())

    def selected_target(self) -> LaunchTarget | None:
        if not self._selected_key:
            return None
        card = self._cards.get(self._selected_key)
        return card.target() if card else None

    def target_by_version_name(self, version_name: str) -> LaunchTarget | None:
        from core.profiles import STEAM_VERSION_KEY

        for card in self._cards.values():
            target = card.target()
            if version_name == STEAM_VERSION_KEY and target.kind == "steam":
                return target
            if target.version is not None and target.version.name == version_name:
                return target
        return None

    def all_targets(self) -> list[LaunchTarget]:
        return [card.target() for card in self._cards.values()]

    def update_size(self, root: Path, size_bytes: int) -> None:
        key = str(root.resolve())
        card = self._cards.get(key)
        if card is not None:
            card.apply_size_bytes(size_bytes)

    def set_downloading(self, root: Path | None, progress: int | None) -> None:
        for card in self._cards.values():
            if root is not None and _target_key(card.target()) == str(root.resolve()):
                card.set_download_progress(progress)
                if progress is None:
                    card.set_download_speed(None)
            else:
                card.set_download_progress(None)

    def set_download_speed(self, root: Path, speed_bps: float) -> None:
        key = str(root.resolve())
        for card in self._cards.values():
            if _target_key(card.target()) == key:
                card.set_download_speed(speed_bps)

    def set_downloading_status(self, root: Path | None) -> None:
        for card in self._cards.values():
            if root is None:
                card.refresh_state()
                continue
            if _target_key(card.target()) == str(root.resolve()):
                card.set_downloading_status()
            card.set_download_progress(100 if root and _target_key(card.target()) != str(root.resolve()) else None)

    def refresh_cards(self) -> None:
        for card in self._cards.values():
            card.refresh_state()

    def set_interactive(self, *, downloading: bool) -> None:
        for card in self._cards.values():
            is_depot = card.target().kind == "depot"
            card.download_button.setEnabled(not downloading and is_depot)
            card.delete_button.setEnabled(
                not downloading and is_depot and card.target().installed
            )