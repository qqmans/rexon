from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDate, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.i18n import tr
from core.installs import format_bytes
from core.manifest_probe import (
    STEAMDB_MANIFESTS_URL,
    ManifestStats,
    UserVersionAddRequest,
    is_duplicate_manifest_id,
    normalize_manifest_id,
    save_user_added_version,
    validate_version_name,
)
from ui.depot_bootstrap_dialog import ensure_depot_downloader_ui
from ui.workers.manifest_probe_worker import ManifestProbeThread

_PROBE_THREAD_WAIT_MS = 5_000


class AddVersionDialog(QDialog):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        project_root: Path,
        db_path: Path,
        username: str,
    ) -> None:
        super().__init__(parent)
        self._project_root = project_root
        self._db_path = db_path
        self._username = username.strip()
        self._probe_thread: ManifestProbeThread | None = None
        self._checked_manifest_id: str | None = None
        self._probe_stats: ManifestStats | None = None

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.manifest_edit = QLineEdit()
        self.manifest_edit.setPlaceholderText(tr("add_version.manifest_ph"))
        self._lbl_manifest = QLabel()
        form.addRow(self._lbl_manifest, self.manifest_edit)

        self.name_edit = QLineEdit()
        self._lbl_name = QLabel()
        form.addRow(self._lbl_name, self.name_edit)

        self.use_date_checkbox = QCheckBox()
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat("yyyy-MM-dd")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setEnabled(False)
        self.use_date_checkbox.toggled.connect(self.date_edit.setEnabled)
        self._lbl_release_date = QLabel()
        date_row = QVBoxLayout()
        date_row.addWidget(self.use_date_checkbox)
        date_row.addWidget(self.date_edit)
        form.addRow(self._lbl_release_date, date_row)

        layout.addLayout(form)

        self.steamdb_link = QLabel()
        self.steamdb_link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        self.steamdb_link.setOpenExternalLinks(True)
        self.steamdb_link.linkActivated.connect(self._open_steamdb)
        layout.addWidget(self.steamdb_link)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.status_label.hide()
        layout.addWidget(self.status_label)

        buttons = QDialogButtonBox()
        self.check_button = QPushButton()
        self.check_button.clicked.connect(self._on_check_clicked)
        buttons.addButton(self.check_button, QDialogButtonBox.ButtonRole.ActionRole)

        self.save_button = QPushButton()
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self._on_save_clicked)
        buttons.addButton(self.save_button, QDialogButtonBox.ButtonRole.AcceptRole)

        self.cancel_button = QPushButton()
        self.cancel_button.clicked.connect(self.reject)
        buttons.addButton(self.cancel_button, QDialogButtonBox.ButtonRole.RejectRole)
        layout.addWidget(buttons)

        self.manifest_edit.textChanged.connect(self._on_fields_changed)
        self.name_edit.textChanged.connect(self._on_fields_changed)
        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("add_version.dialog_title"))
        self._lbl_manifest.setText(tr("add_version.manifest_id"))
        self._lbl_name.setText(tr("add_version.name"))
        self._lbl_release_date.setText(tr("add_version.release_date"))
        self.use_date_checkbox.setText(tr("add_version.use_release_date"))
        self.steamdb_link.setText(
            f'<a href="{STEAMDB_MANIFESTS_URL}">{tr("add_version.steamdb_link")}</a>'
        )
        self.check_button.setText(tr("add_version.check"))
        self.save_button.setText(tr("add_version.save"))
        self.cancel_button.setText(tr("add_version.cancel"))
        self._refresh_status_text()

    def _open_steamdb(self, _url: str = "") -> None:
        QDesktopServices.openUrl(QUrl(STEAMDB_MANIFESTS_URL))

    def _on_fields_changed(self) -> None:
        manifest = normalize_manifest_id(self.manifest_edit.text())
        if manifest != self._checked_manifest_id:
            self._probe_stats = None
            self._checked_manifest_id = None
            self.save_button.setEnabled(False)
            self.status_label.hide()

    def _versions_json_path(self) -> Path:
        from core.versions import versions_file_path

        return versions_file_path(self._project_root)

    def _validate_form(self, *, for_save: bool) -> tuple[str, str, str] | None:
        manifest = normalize_manifest_id(self.manifest_edit.text())
        if manifest is None:
            QMessageBox.warning(self, tr("app.title"), tr("add_version.invalid_manifest_id"))
            return None
        name = validate_version_name(self.name_edit.text())
        if name is None:
            key = (
                "add_version.name_required"
                if not self.name_edit.text().strip()
                else "add_version.invalid_version_name"
            )
            QMessageBox.warning(self, tr("app.title"), tr(key))
            return None
        if not self._username:
            QMessageBox.warning(self, tr("app.title"), tr("add_version.username_required"))
            return None
        if for_save and self._probe_stats is None:
            QMessageBox.warning(self, tr("app.title"), tr("add_version.check_required"))
            return None
        if for_save and manifest != self._checked_manifest_id:
            QMessageBox.warning(self, tr("app.title"), tr("add_version.check_required"))
            return None
        release_date = ""
        if self.use_date_checkbox.isChecked():
            release_date = self.date_edit.date().toString("yyyy-MM-dd")
        return manifest, name, release_date

    def _on_check_clicked(self) -> None:
        parsed = self._validate_form(for_save=False)
        if parsed is None:
            return
        manifest, _name, _date = parsed
        versions_json = self._versions_json_path()
        if is_duplicate_manifest_id(
            manifest,
            versions_json=versions_json,
            db_path=self._db_path,
        ):
            QMessageBox.warning(self, tr("app.title"), tr("add_version.duplicate"))
            return
        if self._probe_thread is not None:
            return

        depot_exe = ensure_depot_downloader_ui(self)
        if depot_exe is None:
            return

        self.check_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.status_label.show()
        self.status_label.setText(tr("add_version.checking"))
        self.status_label.setObjectName("StatusMuted")

        thread = ManifestProbeThread(self)
        thread.configure(
            exe=depot_exe,
            username=self._username,
            manifest_id=manifest,
        )
        thread.finished.connect(self._on_probe_finished)
        self._probe_thread = thread
        thread.start()

    def _on_probe_finished(self, result: object) -> None:
        from core.manifest_probe import ManifestCheckResult

        self._finish_probe_thread()
        self.check_button.setEnabled(True)
        if not isinstance(result, ManifestCheckResult):
            self.status_label.setText(tr("add_version.check_failed_output"))
            return
        if not result.ok or result.stats is None:
            key = result.message_key or "add_version.check_failed_output"
            args = result.message_args or {}
            self.status_label.setText(tr(key, **args))
            self._probe_stats = None
            self._checked_manifest_id = None
            self.save_button.setEnabled(False)
            return

        manifest = normalize_manifest_id(self.manifest_edit.text())
        self._checked_manifest_id = manifest
        self._probe_stats = result.stats
        self.status_label.setObjectName("StatusOk")
        self._refresh_status_text()
        self.save_button.setEnabled(True)

    def _refresh_status_text(self) -> None:
        if self._probe_stats is None:
            return
        self.status_label.setText(
            tr(
                "add_version.check_ok",
                count=self._probe_stats.file_count,
                size=format_bytes(self._probe_stats.size_bytes),
            )
        )

    def _finish_probe_thread(self) -> None:
        thread = self._probe_thread
        if thread is None:
            return
        self._probe_thread = None
        if thread.isRunning():
            thread.cancel()
            thread.wait(_PROBE_THREAD_WAIT_MS)

    def _on_save_clicked(self) -> None:
        parsed = self._validate_form(for_save=True)
        if parsed is None:
            return
        manifest, name, release_date = parsed
        versions_json = self._versions_json_path()
        if is_duplicate_manifest_id(
            manifest,
            versions_json=versions_json,
            db_path=self._db_path,
        ):
            QMessageBox.warning(self, tr("app.title"), tr("add_version.duplicate"))
            return
        stats = self._probe_stats
        if stats is None:
            return
        save_user_added_version(
            UserVersionAddRequest(
                manifest_id=manifest,
                name=name,
                release_date=release_date,
                size_bytes=stats.size_bytes,
                file_count=stats.file_count,
            ),
            db_path=self._db_path,
        )
        QMessageBox.information(self, tr("app.title"), tr("add_version.saved_ok"))
        self.accept()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._finish_probe_thread()
        super().closeEvent(event)

    def reject(self) -> None:
        self._finish_probe_thread()
        super().reject()