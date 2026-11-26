from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.i18n import tr
from core.profiles import Profile


class ProfilesPage(QWidget):
    create_requested = Signal()
    edit_requested = Signal()
    delete_requested = Signal()
    selection_changed = Signal(object)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._profiles: list[Profile] = []
        self._active_id: int | None = None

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

        self.profile_list = QListWidget()
        self.profile_list.currentItemChanged.connect(self._on_item_changed)
        layout.addWidget(self.profile_list, stretch=1)

        row = QHBoxLayout()
        self.create_button = QPushButton()
        self.create_button.clicked.connect(self.create_requested.emit)
        row.addWidget(self.create_button)

        self.edit_button = QPushButton()
        self.edit_button.clicked.connect(self.edit_requested.emit)
        row.addWidget(self.edit_button)

        self.delete_button = QPushButton()
        self.delete_button.clicked.connect(self.delete_requested.emit)
        row.addWidget(self.delete_button)
        row.addStretch()
        layout.addLayout(row)

        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.title_label.setText(tr("profiles.title"))
        self.hint_label.setText(tr("profiles.hint"))
        self.create_button.setText(tr("profiles.create"))
        self.edit_button.setText(tr("profiles.edit"))
        self.delete_button.setText(tr("profiles.delete"))
        if self._profiles or self._active_id is not None:
            self.set_profiles(self._profiles, self._active_id)

    def set_profiles(self, profiles: list[Profile], active_id: int | None) -> None:
        self._profiles = list(profiles)
        self._active_id = active_id
        self.profile_list.blockSignals(True)
        self.profile_list.clear()
        none_item = QListWidgetItem(tr("profiles.none_item"))
        none_item.setData(Qt.ItemDataRole.UserRole, None)
        self.profile_list.addItem(none_item)
        select_row = 0 if active_id is None else -1
        for index, profile in enumerate(profiles):
            item = QListWidgetItem(profile.name)
            item.setData(Qt.ItemDataRole.UserRole, profile.id)
            item.setToolTip(
                tr(
                    "profiles.item_tooltip",
                    version=profile.version_name,
                    render=profile.render_api,
                    mods=len(profile.enabled_mods),
                )
            )
            self.profile_list.addItem(item)
            if profile.id == active_id:
                select_row = index + 1
        if select_row >= 0:
            self.profile_list.setCurrentRow(select_row)
        elif self.profile_list.count():
            self.profile_list.setCurrentRow(0)
        self.profile_list.blockSignals(False)
        self._update_buttons()

    def selected_profile_id(self) -> int | None:
        item = self.profile_list.currentItem()
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        return data if isinstance(data, int) else None

    def _on_item_changed(self, current: QListWidgetItem | None, _prev) -> None:
        self._update_buttons()
        if current is None:
            self.selection_changed.emit(None)
            return
        profile_id = current.data(Qt.ItemDataRole.UserRole)
        self.selection_changed.emit(profile_id if isinstance(profile_id, int) else None)

    def _update_buttons(self) -> None:
        has = self.selected_profile_id() is not None
        self.edit_button.setEnabled(has)
        self.delete_button.setEnabled(has)