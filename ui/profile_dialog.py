from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.i18n import tr
from core.mod_paks import ModPak, VersionModPaths, discover_all_mod_paks, open_in_file_manager
from core.profiles import STEAM_VERSION_KEY, Profile
from core.render_api import RENDER_API_CHOICES
from core.versions import GameVersion


class ProfileDialog(QDialog):
    def __init__(
        self,
        versions: list[GameVersion],
        resolve_mod_paths: Callable[[str], VersionModPaths | None],
        profile: Profile | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._profile_id = profile.id if profile else None
        self._resolve_mod_paths = resolve_mod_paths
        self._stored_enabled = list(profile.enabled_mods) if profile else []
        self._mod_paths: VersionModPaths | None = None
        self._is_edit = profile is not None
        self.resize(520, 520)

        layout = QFormLayout(self)

        self.name_edit = QLineEdit()
        self.name_edit.setText(profile.name if profile else "")
        self._lbl_name = QLabel()
        layout.addRow(self._lbl_name, self.name_edit)

        self.version_combo = QComboBox()
        self._steam_combo_index = 0
        self.version_combo.addItem("", STEAM_VERSION_KEY)
        for version in versions:
            self.version_combo.addItem(
                f"{version.name}  ·  {version.date}",
                version.name,
            )
        if profile:
            index = self.version_combo.findData(profile.version_name)
            if index >= 0:
                self.version_combo.setCurrentIndex(index)
        self.version_combo.currentIndexChanged.connect(self._reload_mod_list)
        self._lbl_version = QLabel()
        layout.addRow(self._lbl_version, self.version_combo)

        self.render_combo = QComboBox()
        for label, value in RENDER_API_CHOICES:
            self.render_combo.addItem(label, value)
        if profile:
            index = self.render_combo.findData(profile.render_api)
            if index >= 0:
                self.render_combo.setCurrentIndex(index)
        self._lbl_render = QLabel()
        layout.addRow(self._lbl_render, self.render_combo)

        self.launch_args_edit = QLineEdit()
        self.launch_args_edit.setText(profile.launch_args if profile else "")
        self._lbl_args = QLabel()
        layout.addRow(self._lbl_args, self.launch_args_edit)

        mods_box = QVBoxLayout()
        header = QHBoxLayout()
        self.mods_hint = QLabel()
        self.mods_hint.setWordWrap(True)
        header.addWidget(self.mods_hint, stretch=1)
        self.mods_open_button = QPushButton()
        self.mods_open_button.clicked.connect(self._open_mods_folder)
        header.addWidget(self.mods_open_button)
        self.refresh_button = QPushButton()
        self.refresh_button.clicked.connect(self._reload_mod_list)
        header.addWidget(self.refresh_button)
        mods_box.addLayout(header)

        self.mods_filter = QLineEdit()
        self.mods_filter.textChanged.connect(self._apply_mod_filter)
        mods_box.addWidget(self.mods_filter)

        actions = QHBoxLayout()
        self.all_on_button = QPushButton()
        self.all_on_button.clicked.connect(lambda: self._set_all_mods(Qt.CheckState.Checked))
        actions.addWidget(self.all_on_button)
        self.all_off_button = QPushButton()
        self.all_off_button.clicked.connect(lambda: self._set_all_mods(Qt.CheckState.Unchecked))
        actions.addWidget(self.all_off_button)
        actions.addStretch()
        mods_box.addLayout(actions)

        self.mods_list = QListWidget()
        self.mods_list.itemChanged.connect(self._on_mod_item_changed)
        mods_box.addWidget(self.mods_list)
        self._lbl_mods = QLabel()
        layout.addRow(self._lbl_mods, mods_box)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

        self.retranslate_ui()
        self._reload_mod_list()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(
            tr("dialog.profile_edit") if self._is_edit else tr("dialog.profile_new")
        )
        self._lbl_name.setText(tr("dialog.name"))
        self.name_edit.setPlaceholderText(tr("dialog.name_ph"))
        self._lbl_version.setText(tr("dialog.version"))
        self.version_combo.setItemText(self._steam_combo_index, tr("game.steam_main_title"))
        self._lbl_render.setText(tr("dialog.render"))
        self._lbl_args.setText(tr("dialog.args"))
        self.launch_args_edit.setPlaceholderText(tr("dialog.args_ph"))
        self.mods_open_button.setText(tr("dialog.mods_folder"))
        self.refresh_button.setText(tr("mods.refresh"))
        self.mods_filter.setPlaceholderText(tr("dialog.mods_filter_ph"))
        self.all_on_button.setText(tr("dialog.all_on"))
        self.all_off_button.setText(tr("dialog.all_off"))
        self._lbl_mods.setText(tr("dialog.mods_section"))

    def _version_name(self) -> str:
        data = self.version_combo.currentData()
        return data if isinstance(data, str) else STEAM_VERSION_KEY

    def _reload_mod_list(self) -> None:
        paths = self._resolve_mod_paths(self._version_name())
        self._mod_paths = paths
        self.mods_list.blockSignals(True)
        self.mods_list.clear()

        if paths is None:
            self.mods_hint.setText(tr("dialog.mods_missing_target"))
            self.mods_open_button.setEnabled(False)
            self.mods_list.blockSignals(False)
            return

        paths.mods_dir.mkdir(parents=True, exist_ok=True)
        paths.disabled_dir.mkdir(parents=True, exist_ok=True)
        mods = discover_all_mod_paks(paths)
        self.mods_hint.setText(
            tr(
                "dialog.mods_paths",
                mods=paths.mods_dir,
                disabled=paths.disabled_dir,
                count=len(mods),
            )
        )
        self.mods_open_button.setEnabled(True)
        stored = set(self._stored_enabled)
        use_stored = bool(stored)

        for mod in mods:
            item = QListWidgetItem(mod.name)
            item.setData(Qt.ItemDataRole.UserRole, mod.id)
            item.setFlags(
                item.flags()
                | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEnabled
            )
            if use_stored:
                checked = mod.id in stored
            else:
                checked = mod.enabled
            item.setCheckState(
                Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            )
            self.mods_list.addItem(item)

        self.mods_list.blockSignals(False)
        self._apply_mod_filter()

    def _open_mods_folder(self) -> None:
        paths = self._mod_paths or self._resolve_mod_paths(self._version_name())
        if paths is None:
            return
        open_in_file_manager(paths.mods_dir)

    def _on_mod_item_changed(self, item: QListWidgetItem) -> None:
        mod_id = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(mod_id, str):
            return
        if item.checkState() == Qt.CheckState.Checked:
            if mod_id not in self._stored_enabled:
                self._stored_enabled.append(mod_id)
        elif mod_id in self._stored_enabled:
            self._stored_enabled.remove(mod_id)

    def _set_all_mods(self, state: Qt.CheckState) -> None:
        self.mods_list.blockSignals(True)
        for index in range(self.mods_list.count()):
            item = self.mods_list.item(index)
            if item is None or item.isHidden():
                continue
            item.setCheckState(state)
        self.mods_list.blockSignals(False)
        self._stored_enabled = self._checked_mod_ids()

    def _apply_mod_filter(self) -> None:
        needle = self.mods_filter.text().strip().casefold()
        for index in range(self.mods_list.count()):
            item = self.mods_list.item(index)
            if item is None:
                continue
            hay = item.text().casefold()
            item.setHidden(bool(needle) and needle not in hay)

    def _checked_mod_ids(self) -> list[str]:
        ids: list[str] = []
        for index in range(self.mods_list.count()):
            item = self.mods_list.item(index)
            if item is None:
                continue
            if item.checkState() != Qt.CheckState.Checked:
                continue
            mod_id = item.data(Qt.ItemDataRole.UserRole)
            if isinstance(mod_id, str):
                ids.append(mod_id)
        ids.sort()
        return ids

    def _on_accept(self) -> None:
        if not self.name_edit.text().strip():
            return
        self._stored_enabled = self._checked_mod_ids()
        self.accept()

    def profile_id(self) -> int | None:
        return self._profile_id

    def values(self) -> dict:
        return {
            "name": self.name_edit.text().strip(),
            "version_name": self.version_combo.currentData(),
            "render_api": self.render_combo.currentData(),
            "launch_args": self.launch_args_edit.text().strip(),
            "enabled_mods": self._checked_mod_ids(),
        }