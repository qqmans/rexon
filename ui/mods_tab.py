from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Qt, QThread, Signal, Slot
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.game_detect import LaunchTarget
from core.i18n import tr
from core.mod_installer import ModInstallResult, install_from_file
from core.mod_paks import VersionModPaths, discover_all_mod_paks, open_in_file_manager
from core.profiles import Profile


class _ModInstallWorker(QObject):
    finished = Signal(object)

    def __init__(
        self,
        path: Path,
        version_dir: Path,
        overwrite_names: frozenset[str],
    ) -> None:
        super().__init__()
        self._path = path
        self._version_dir = version_dir
        self._overwrite_names = overwrite_names

    @Slot()
    def run(self) -> None:
        result = install_from_file(
            self._path,
            self._version_dir,
            overwrite_names=self._overwrite_names,
        )
        self.finished.emit(result)


class ModsTabWidget(QWidget):
    def _install_filter(self) -> str:
        return tr("mods.file_filter")

    def __init__(
        self,
        *,
        selected_target: Callable[[], LaunchTarget | None],
        active_profile: Callable[[], Profile | None],
        resolve_mod_paths: Callable[[LaunchTarget], VersionModPaths],
        target_version_name: Callable[[LaunchTarget], str | None],
        save_profile_mods: Callable[[int, list[str]], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._selected_target = selected_target
        self._active_profile = active_profile
        self._resolve_mod_paths = resolve_mod_paths
        self._target_version_name = target_version_name
        self._save_profile_mods = save_profile_mods

        self._thread: QThread | None = None
        self._worker: _ModInstallWorker | None = None
        self._pending_path: Path | None = None
        self._pending_overwrite: frozenset[str] = frozenset()
        self._mod_paths: VersionModPaths | None = None
        self._enabled_ids: list[str] = []

        self.setAcceptDrops(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.drop_zone = QLabel()
        self.drop_zone.setObjectName("DropZone")
        self.drop_zone.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.drop_zone.setAcceptDrops(True)
        self.drop_zone.setMinimumHeight(72)
        layout.addWidget(self.drop_zone)

        header = QHBoxLayout()
        self.version_label = QLabel()
        self.version_label.setWordWrap(True)
        header.addWidget(self.version_label, stretch=1)

        self.install_button = QPushButton()
        self.install_button.clicked.connect(self._pick_install_file)
        header.addWidget(self.install_button)
        layout.addLayout(header)

        actions = QHBoxLayout()
        self.refresh_button = QPushButton()
        self.refresh_button.clicked.connect(self.refresh)
        actions.addWidget(self.refresh_button)
        self.open_folder_button = QPushButton()
        self.open_folder_button.clicked.connect(self._open_mods_folder)
        actions.addWidget(self.open_folder_button)
        actions.addStretch()
        layout.addLayout(actions)

        self.mods_hint = QLabel()
        self.mods_hint.setWordWrap(True)
        layout.addWidget(self.mods_hint)

        self.mods_list = QListWidget()
        self.mods_list.itemChanged.connect(self._on_mod_item_changed)
        layout.addWidget(self.mods_list, stretch=1)
        self.drop_zone.installEventFilter(self)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.drop_zone.setText(tr("mods.drop_hint"))
        self.install_button.setText(tr("mods.install_file"))
        self.refresh_button.setText(tr("mods.refresh"))
        self.open_folder_button.setText(tr("mods.open_folder"))
        target = self._selected_target()
        if target is None:
            self.version_label.setText(tr("mods.pick_version"))
        else:
            self.version_label.setText(tr("mods.version_named", title=target.title))

    def eventFilter(self, watched, event) -> bool:  # noqa: N802
        if watched is self.drop_zone:
            if event.type() == QEvent.Type.DragEnter:
                self.dragEnterEvent(event)
                return True
            if event.type() == QEvent.Type.DragLeave:
                self.dragLeaveEvent(event)
                return True
            if event.type() == QEvent.Type.Drop:
                self.dropEvent(event)
                return True
        return super().eventFilter(watched, event)

    def refresh(self) -> None:
        target = self._selected_target()
        if target is None or (target.kind == "steam" and not target.installed):
            self.version_label.setText(tr("mods.no_selection"))
            self._mod_paths = None
            self.mods_hint.clear()
            self.mods_list.clear()
            self.install_button.setEnabled(False)
            self.open_folder_button.setEnabled(False)
            return

        self.version_label.setText(tr("mods.version_named", title=target.title))
        paths = self._resolve_mod_paths(target)
        self._mod_paths = paths
        paths.mods_dir.mkdir(parents=True, exist_ok=True)
        paths.disabled_dir.mkdir(parents=True, exist_ok=True)
        self.install_button.setEnabled(True)
        self.open_folder_button.setEnabled(True)

        profile = self._active_profile()
        version_key = self._target_version_name(target)
        use_profile = (
            profile is not None
            and version_key is not None
            and profile.version_name == version_key
        )
        self._enabled_ids = list(profile.enabled_mods) if use_profile else []

        self.mods_list.blockSignals(True)
        self.mods_list.clear()
        mods = discover_all_mod_paks(paths)
        self.mods_hint.setText(
            f"{paths.mods_dir} · {len(mods)} .pak"
        )

        for mod in mods:
            item = QListWidgetItem(mod.name)
            item.setData(Qt.ItemDataRole.UserRole, mod.id)
            item.setFlags(
                item.flags()
                | Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEnabled
            )
            if use_profile:
                checked = mod.id in self._enabled_ids
            else:
                checked = mod.enabled
            item.setCheckState(
                Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
            )
            self.mods_list.addItem(item)

        self.mods_list.blockSignals(False)

    def _open_mods_folder(self) -> None:
        if self._mod_paths is None:
            return
        open_in_file_manager(self._mod_paths.mods_dir)

    def _on_mod_item_changed(self, item: QListWidgetItem) -> None:
        mod_id = item.data(Qt.ItemDataRole.UserRole)
        if not isinstance(mod_id, str):
            return
        if item.checkState() == Qt.CheckState.Checked:
            if mod_id not in self._enabled_ids:
                self._enabled_ids.append(mod_id)
        elif mod_id in self._enabled_ids:
            self._enabled_ids.remove(mod_id)

        profile = self._active_profile()
        target = self._selected_target()
        if profile is None or target is None:
            return
        version_key = self._target_version_name(target)
        if version_key is None or profile.version_name != version_key:
            return
        self._save_profile_mods(profile.id, sorted(self._enabled_ids))

    def _pick_install_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            tr("mods.install_dialog_title"),
            "",
            self._install_filter(),
        )
        if not path:
            return
        self._begin_install(Path(path))

    def _begin_install(
        self,
        path: Path,
        *,
        overwrite_names: frozenset[str] | None = None,
    ) -> None:
        target = self._selected_target()
        if target is None:
            QMessageBox.information(
                self,
                tr("mods.title"),
                tr("mods.pick_version_first"),
            )
            return
        if self._thread is not None:
            QMessageBox.information(self, tr("mods.title"), tr("mods.install_busy"))
            return

        self._pending_path = path
        self._pending_overwrite = overwrite_names or frozenset()
        self.install_button.setEnabled(False)
        self.setCursor(Qt.CursorShape.WaitCursor)

        self._thread = QThread(self)
        self._worker = _ModInstallWorker(path, target.root, self._pending_overwrite)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.finished.connect(self._on_install_finished)
        self._worker.finished.connect(self._thread.quit)
        self._thread.finished.connect(self._cleanup_install_thread)
        self._thread.start()

    def shutdown(self, timeout_ms: int = 30_000) -> None:
        if self._thread is None:
            return
        if self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(timeout_ms)

    def _cleanup_install_thread(self) -> None:
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        if self._thread is not None:
            self._thread.deleteLater()
            self._thread = None
        self.unsetCursor()
        self.install_button.setEnabled(self._selected_target() is not None)

    def _on_install_finished(self, result: object) -> None:
        if not isinstance(result, ModInstallResult):
            QMessageBox.warning(self, tr("mods.title"), tr("mods.install_fail"))
            return

        path = self._pending_path
        if result.error:
            QMessageBox.warning(self, tr("mods.title"), result.error)
            return

        if result.conflicts:
            names = "\n".join(f"  {name}" for name in result.conflicts)
            answer = QMessageBox.question(
                self,
                tr("mods.overwrite_title"),
                tr("mods.overwrite_body", names=names),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes or path is None:
                return
            self._begin_install(
                path,
                overwrite_names=frozenset(result.conflicts),
            )
            return

        if result.installed:
            self._enable_new_mods(result.installed)
            self.refresh()
            names = ", ".join(result.installed)
            QMessageBox.information(
                self,
                tr("mods.title"),
                tr("mods.installed", names=names),
            )
        else:
            QMessageBox.information(self, tr("mods.title"), tr("mods.nothing_installed"))

    def _enable_new_mods(self, installed_names: tuple[str, ...]) -> None:
        profile = self._active_profile()
        target = self._selected_target()
        if profile is None or target is None:
            return
        version_key = self._target_version_name(target)
        if version_key is None or profile.version_name != version_key:
            return

        enabled = list(profile.enabled_mods)
        for name in installed_names:
            if not name.casefold().endswith(".pak"):
                continue
            mod_id = name
            if mod_id not in enabled:
                enabled.append(mod_id)
        enabled.sort()
        self._enabled_ids = enabled
        self._save_profile_mods(profile.id, enabled)

    def _accept_file_drop(self, event: QDragEnterEvent | QDropEvent) -> bool:
        if not event.mimeData().hasUrls():
            return False
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.suffix.casefold() in {".zip", ".7z", ".rar", ".pak"} and path.is_file():
                return True
        return False

    def _handle_drop(self, event: QDropEvent) -> None:
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.suffix.casefold() not in {".zip", ".7z", ".rar", ".pak"}:
                continue
            if path.is_file():
                self._begin_install(path)
                event.acceptProposedAction()
                return

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if self._accept_file_drop(event):
            self.drop_zone.setProperty("dragActive", True)
            self.drop_zone.style().unpolish(self.drop_zone)
            self.drop_zone.style().polish(self.drop_zone)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self.drop_zone.setProperty("dragActive", False)
        self.drop_zone.style().unpolish(self.drop_zone)
        self.drop_zone.style().polish(self.drop_zone)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self.drop_zone.setProperty("dragActive", False)
        self.drop_zone.style().unpolish(self.drop_zone)
        self.drop_zone.style().polish(self.drop_zone)
        self._handle_drop(event)