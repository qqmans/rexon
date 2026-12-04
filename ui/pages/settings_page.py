from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from core.depot_bootstrap import depot_install_dir
from core.i18n import LOCALE_EN, LOCALE_RU, tr
from core.install_paths import suggested_install_root
from core.settings import AppSettings


def _field_group(caption: QLabel, field: QWidget) -> QWidget:
    host = QWidget()
    host.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Preferred,
    )
    column = QVBoxLayout(host)
    column.setContentsMargins(0, 0, 0, 8)
    column.setSpacing(4)
    caption.setObjectName("StatusMuted")
    column.addWidget(caption)
    column.addWidget(field)
    return host


def _field_with_button(edit: QLineEdit, button: QPushButton) -> QWidget:
    host = QWidget()
    host.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed,
    )
    row = QHBoxLayout(host)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    edit.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Fixed,
    )
    edit.setMinimumWidth(0)
    button.setSizePolicy(
        QSizePolicy.Policy.Fixed,
        QSizePolicy.Policy.Fixed,
    )
    row.addWidget(edit, stretch=1)
    row.addWidget(button, stretch=0)
    return host


def _steam_status_row(status: QLabel, button: QPushButton) -> QWidget:
    host = QWidget()
    host.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Preferred,
    )
    row = QHBoxLayout(host)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    status.setSizePolicy(
        QSizePolicy.Policy.Expanding,
        QSizePolicy.Policy.Preferred,
    )
    status.setMinimumWidth(0)
    button.setSizePolicy(
        QSizePolicy.Policy.Fixed,
        QSizePolicy.Policy.Fixed,
    )
    row.addWidget(status, stretch=1)
    row.addWidget(button, stretch=0)
    return host


class SettingsPage(QWidget):
    install_root_saved = Signal()
    show_hidden_versions_changed = Signal()
    discord_presence_changed = Signal(bool)
    steam_refresh_requested = Signal()
    language_changed = Signal(str)
    ui_reset_requested = Signal()
    steam_login_forgotten = Signal(object)

    def __init__(
        self,
        settings: AppSettings,
        project_root: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._settings = settings
        self._project_root = project_root
        self._loading = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        self.title_label = QLabel()
        font = self.title_label.font()
        font.setPointSize(font.pointSize() + 2)
        font.setBold(True)
        self.title_label.setFont(font)
        layout.addWidget(self.title_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(12)

        self.steam_section_label = QLabel()
        section_font = self.steam_section_label.font()
        section_font.setBold(True)
        self.steam_section_label.setFont(section_font)
        content_layout.addWidget(self.steam_section_label)

        self.steam_status_label = QLabel()
        self.steam_status_label.setWordWrap(True)
        self.steam_refresh_button = QPushButton()
        self.steam_refresh_button.clicked.connect(self.steam_refresh_requested.emit)
        content_layout.addWidget(
            _steam_status_row(self.steam_status_label, self.steam_refresh_button)
        )

        self.lbl_steam_login = QLabel()
        self.username_edit = QLineEdit()
        content_layout.addWidget(_field_group(self.lbl_steam_login, self.username_edit))

        self.lbl_install_root = QLabel()
        self.install_path_edit = QLineEdit()
        self.browse_button = QPushButton()
        self.browse_button.clicked.connect(self._browse_install_root)
        content_layout.addWidget(
            _field_group(
                self.lbl_install_root,
                _field_with_button(self.install_path_edit, self.browse_button),
            )
        )

        self.lbl_steam_game = QLabel()
        self.steam_game_path_edit = QLineEdit()
        self.browse_game_button = QPushButton()
        self.browse_game_button.clicked.connect(self._browse_steam_game)
        content_layout.addWidget(
            _field_group(
                self.lbl_steam_game,
                _field_with_button(self.steam_game_path_edit, self.browse_game_button),
            )
        )

        self.lbl_language = QLabel()
        self.language_combo = QComboBox()
        self.language_combo.addItem("", LOCALE_RU)
        self.language_combo.addItem("", LOCALE_EN)
        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        content_layout.addWidget(
            _field_group(self.lbl_language, self.language_combo)
        )

        self.show_hidden_checkbox = QCheckBox()
        self.show_hidden_checkbox.toggled.connect(self._on_show_hidden_versions)
        content_layout.addWidget(self.show_hidden_checkbox)

        self.depot_title = QLabel()
        self.depot_title.setObjectName("StatusMuted")
        content_layout.addWidget(self.depot_title)

        self.lbl_depot_path = QLabel()
        self.depot_path_edit = QLineEdit()
        self.depot_path_edit.setReadOnly(True)
        self.depot_redownload_button = QPushButton()
        self.depot_redownload_button.clicked.connect(self._on_depot_redownload)
        content_layout.addWidget(
            _field_group(
                self.lbl_depot_path,
                _field_with_button(self.depot_path_edit, self.depot_redownload_button),
            )
        )

        self.mobile_guard_checkbox = QCheckBox()
        self.mobile_guard_checkbox.toggled.connect(self._on_mobile_guard)
        content_layout.addWidget(self.mobile_guard_checkbox)

        self.console_window_checkbox = QCheckBox()
        self.console_window_checkbox.toggled.connect(self._on_console_window)
        content_layout.addWidget(self.console_window_checkbox)

        self.discord_presence_checkbox = QCheckBox()
        self.discord_presence_checkbox.toggled.connect(self._on_discord_presence)
        content_layout.addWidget(self.discord_presence_checkbox)

        self.check_updates_checkbox = QCheckBox()
        self.check_updates_checkbox.toggled.connect(self._on_check_updates_startup)
        content_layout.addWidget(self.check_updates_checkbox)

        save_row = QHBoxLayout()
        self.save_button = QPushButton()
        self.save_button.setObjectName("PrimaryButton")
        self.save_button.clicked.connect(self._save_path_and_user)
        save_row.addWidget(self.save_button)
        save_row.addStretch()
        content_layout.addLayout(save_row)

        self.forget_steam_button = QPushButton()
        self.forget_steam_button.clicked.connect(self._on_forget_steam)
        content_layout.addWidget(self.forget_steam_button)

        self.reset_ui_button = QPushButton()
        self.reset_ui_button.clicked.connect(self._on_reset_ui)
        content_layout.addWidget(self.reset_ui_button)

        content_layout.addStretch()

        scroll.setWidget(content)
        layout.addWidget(scroll, stretch=1)

        self.retranslate_ui()
        self.reload_from_settings()

    def retranslate_ui(self) -> None:
        self.title_label.setText(tr("settings.title"))
        self.steam_section_label.setText(tr("settings.steam_status_section"))
        self.steam_refresh_button.setText(tr("main.refresh_detection"))
        self.lbl_steam_login.setText(tr("settings.steam_login"))
        self.username_edit.setPlaceholderText(tr("settings.steam_login_ph"))
        self.lbl_install_root.setText(tr("settings.install_root"))
        self.lbl_steam_game.setText(tr("settings.steam_game_path"))
        self.lbl_language.setText(tr("settings.language"))
        self.show_hidden_checkbox.setText(tr("settings.show_hidden_versions"))
        self.browse_button.setText(tr("settings.browse"))
        self.steam_game_path_edit.setPlaceholderText(tr("settings.steam_game_path_ph"))
        self.browse_game_button.setText(tr("settings.browse_game"))
        idx = self.language_combo.currentIndex()
        self.language_combo.setItemText(0, tr("settings.lang.ru"))
        self.language_combo.setItemText(1, tr("settings.lang.en"))
        if idx >= 0:
            self.language_combo.setCurrentIndex(idx)
        self.depot_title.setText(tr("settings.depot_section"))
        self.lbl_depot_path.setText(tr("settings.depot_path"))
        self.depot_redownload_button.setText(tr("settings.depot_redownload"))
        self.mobile_guard_checkbox.setText(tr("settings.mobile_guard"))
        self.console_window_checkbox.setText(tr("settings.console_window"))
        self.discord_presence_checkbox.setText(tr("settings.discord_presence"))
        self.check_updates_checkbox.setText(tr("settings.check_updates_startup"))
        self.save_button.setText(tr("settings.save"))
        self.forget_steam_button.setText(tr("settings.forget_steam"))
        self.reset_ui_button.setText(tr("settings.reset_ui"))
    def reload_from_settings(self) -> None:
        self._loading = True
        self.username_edit.setText(self._settings.steam_username())
        self.install_path_edit.setText(str(self._settings.install_root()))
        self.steam_game_path_edit.setText(self._settings.steam_game_path())
        lang_index = self.language_combo.findData(self._settings.language())
        if lang_index >= 0:
            self.language_combo.setCurrentIndex(lang_index)
        self.mobile_guard_checkbox.setChecked(self._settings.mobile_steam_guard())
        self.console_window_checkbox.setChecked(self._settings.download_console_window())
        self.discord_presence_checkbox.setChecked(self._settings.discord_rich_presence())
        self.check_updates_checkbox.setChecked(self._settings.check_updates_on_startup())
        self.show_hidden_checkbox.setChecked(self._settings.show_hidden_versions())
        self._refresh_depot_path()
        self._loading = False

    def _refresh_depot_path(self) -> None:
        self.depot_path_edit.setText(str(depot_install_dir()))

    def _on_depot_redownload(self) -> None:
        from ui.depot_bootstrap_dialog import ensure_depot_downloader_ui

        ensure_depot_downloader_ui(self, force=True)
        self._refresh_depot_path()

    def set_steam_status(self, text: str, *, has_exe: bool) -> None:
        self.steam_status_label.setText(text)
        name = "StatusOk" if has_exe else "StatusMuted"
        self.steam_status_label.setObjectName(name)
        self.steam_status_label.style().unpolish(self.steam_status_label)
        self.steam_status_label.style().polish(self.steam_status_label)

    def set_download_options_enabled(self, enabled: bool) -> None:
        self.mobile_guard_checkbox.setEnabled(enabled)
        self.console_window_checkbox.setEnabled(enabled)
        self.forget_steam_button.setEnabled(enabled)

    def _browse_install_root(self) -> None:
        start = self.install_path_edit.text().strip() or str(suggested_install_root())
        chosen = QFileDialog.getExistingDirectory(self, tr("settings.browse_dialog"), start)
        if chosen:
            self.install_path_edit.setText(chosen)

    def _browse_steam_game(self) -> None:
        start = self.steam_game_path_edit.text().strip() or str(suggested_install_root())
        folder = QFileDialog.getExistingDirectory(
            self, tr("settings.browse_steam_dialog"), start
        )
        if folder:
            self.steam_game_path_edit.setText(folder)
            return
        exe, _ = QFileDialog.getOpenFileName(
            self,
            tr("settings.browse_steam_exe"),
            start,
            tr("settings.exe_filter"),
        )
        if exe:
            self.steam_game_path_edit.setText(exe)

    def _save_path_and_user(self) -> None:
        path_text = self.install_path_edit.text().strip()
        if not path_text:
            return
        self._settings.set_install_root(Path(path_text))
        self._settings.set_steam_username(self.username_edit.text())
        self._settings.set_steam_game_path(self.steam_game_path_edit.text())
        self.install_root_saved.emit()

    def _on_language_changed(self, _index: int) -> None:
        if self._loading:
            return
        locale = self.language_combo.currentData()
        if not isinstance(locale, str):
            return
        if locale == self._settings.language():
            return
        self._settings.set_language(locale)
        self.language_changed.emit(locale)

    def _on_mobile_guard(self, checked: bool) -> None:
        if self._loading:
            return
        self._settings.set_mobile_steam_guard(checked)

    def _on_console_window(self, checked: bool) -> None:
        if self._loading:
            return
        self._settings.set_download_console_window(checked)

    def _on_discord_presence(self, checked: bool) -> None:
        if self._loading:
            return
        self._settings.set_discord_rich_presence(checked)
        self.discord_presence_changed.emit(checked)

    def _on_check_updates_startup(self, checked: bool) -> None:
        if self._loading:
            return
        self._settings.set_check_updates_on_startup(checked)

    def _on_show_hidden_versions(self, checked: bool) -> None:
        if self._loading:
            return
        self._settings.set_show_hidden_versions(checked)
        self.show_hidden_versions_changed.emit()

    def _on_forget_steam(self) -> None:
        answer = QMessageBox.question(
            self,
            tr("settings.forget_steam"),
            tr("settings.forget_steam_confirm"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        removed = self._settings.forget_steam_login(self._project_root)
        self.username_edit.clear()
        self.steam_login_forgotten.emit(removed)
        if not removed:
            QMessageBox.information(
                self,
                tr("settings.title"),
                tr("settings.forget_steam_not_found"),
            )
            return
        QMessageBox.information(
            self,
            tr("settings.title"),
            tr("settings.forget_steam_done"),
        )

    def _on_reset_ui(self) -> None:
        self.ui_reset_requested.emit()