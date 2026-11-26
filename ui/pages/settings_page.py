from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.i18n import LOCALE_EN, LOCALE_RU, tr
from core.install_paths import suggested_install_root
from core.settings import AppSettings
from ui.widgets.community_footer import CommunityFooter
class SettingsPage(QWidget):
    install_root_saved = Signal()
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

        form = QFormLayout()

        self.username_edit = QLineEdit()
        self.lbl_steam_login = QLabel()
        form.addRow(self.lbl_steam_login, self.username_edit)

        path_row = QHBoxLayout()
        self.install_path_edit = QLineEdit()
        path_row.addWidget(self.install_path_edit)
        self.browse_button = QPushButton()
        self.browse_button.clicked.connect(self._browse_install_root)
        path_row.addWidget(self.browse_button)
        self.lbl_install_root = QLabel()
        form.addRow(self.lbl_install_root, path_row)

        game_row = QHBoxLayout()
        self.steam_game_path_edit = QLineEdit()
        game_row.addWidget(self.steam_game_path_edit)
        self.browse_game_button = QPushButton()
        self.browse_game_button.clicked.connect(self._browse_steam_game)
        game_row.addWidget(self.browse_game_button)
        self.lbl_steam_game = QLabel()
        form.addRow(self.lbl_steam_game, game_row)

        self.language_combo = QComboBox()
        self.language_combo.addItem("", LOCALE_RU)
        self.language_combo.addItem("", LOCALE_EN)
        self.language_combo.currentIndexChanged.connect(self._on_language_changed)
        self.lbl_language = QLabel()
        form.addRow(self.lbl_language, self.language_combo)

        layout.addLayout(form)

        self.depot_title = QLabel()
        self.depot_title.setObjectName("StatusMuted")
        layout.addWidget(self.depot_title)

        self.mobile_guard_checkbox = QCheckBox()
        self.mobile_guard_checkbox.toggled.connect(self._on_mobile_guard)
        layout.addWidget(self.mobile_guard_checkbox)

        self.console_window_checkbox = QCheckBox()
        self.console_window_checkbox.toggled.connect(self._on_console_window)
        layout.addWidget(self.console_window_checkbox)

        save_row = QHBoxLayout()
        self.save_button = QPushButton()
        self.save_button.setObjectName("PrimaryButton")
        self.save_button.clicked.connect(self._save_path_and_user)
        save_row.addWidget(self.save_button)
        save_row.addStretch()
        layout.addLayout(save_row)

        self.forget_steam_button = QPushButton()
        self.forget_steam_button.clicked.connect(self._on_forget_steam)
        layout.addWidget(self.forget_steam_button)

        self.reset_ui_button = QPushButton()
        self.reset_ui_button.clicked.connect(self._on_reset_ui)
        layout.addWidget(self.reset_ui_button)

        layout.addStretch()

        self.community_footer = CommunityFooter()
        layout.addWidget(self.community_footer)

        self.retranslate_ui()
        self.reload_from_settings()

    def retranslate_ui(self) -> None:
        self.title_label.setText(tr("settings.title"))
        self.lbl_steam_login.setText(tr("settings.steam_login"))
        self.username_edit.setPlaceholderText(tr("settings.steam_login_ph"))
        self.lbl_install_root.setText(tr("settings.install_root"))
        self.browse_button.setText(tr("settings.browse"))
        self.lbl_steam_game.setText(tr("settings.steam_game_path"))
        self.steam_game_path_edit.setPlaceholderText(tr("settings.steam_game_path_ph"))
        self.browse_game_button.setText(tr("settings.browse_game"))
        self.lbl_language.setText(tr("settings.language"))
        idx = self.language_combo.currentIndex()
        self.language_combo.setItemText(0, tr("settings.lang.ru"))
        self.language_combo.setItemText(1, tr("settings.lang.en"))
        if idx >= 0:
            self.language_combo.setCurrentIndex(idx)
        self.depot_title.setText(tr("settings.depot_section"))
        self.mobile_guard_checkbox.setText(tr("settings.mobile_guard"))
        self.console_window_checkbox.setText(tr("settings.console_window"))
        self.save_button.setText(tr("settings.save"))
        self.forget_steam_button.setText(tr("settings.forget_steam"))
        self.reset_ui_button.setText(tr("settings.reset_ui"))
        self.community_footer.retranslate_ui()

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
        self._loading = False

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