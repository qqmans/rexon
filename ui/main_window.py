from __future__ import annotations

import sqlite3
import time
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QSize, QThread, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QGuiApplication, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QStyle,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from core.config_backup import MAX_BACKUPS, create_backup, prune_backups, restore_backup
from core.depot_prompts import line_indicates_steam_auth_wait
from core.i18n import set_locale, tr
from core.downloader import DepotDownloaderService, DownloadState, DownloadTransferStats
from core.game_detect import (
    LaunchTarget,
    build_launch_targets,
    resolve_paks_dir,
    resolve_version_mod_paths,
    summarize_game_presence,
)
from core.game_process import is_ready_or_not_running
from core.installs import (
    format_speed,
    disk_free_bytes,
    disk_usage_summary,
    format_bytes,
    version_directory,
)
from core.discord_presence import (
    DiscordPresenceLogBridge,
    attach_discord_log_bridge,
    configure_presence,
    notify_game_launched,
)
from core.launch_flow import LaunchFlowResult
from core.update_check import UpdateCheckResult
from core.mod_paks import VersionModPaths, open_in_file_manager
from core.profiles import STEAM_VERSION_KEY, Profile
from core.render_api import DEFAULT_RENDER_API
from core.settings import LOW_FREE_SPACE_BYTES, AppSettings
from core.ui_state import (
    DEFAULT_WINDOW_HEIGHT,
    DEFAULT_WINDOW_WIDTH,
    WindowGeometry,
    fit_window_geometry,
)
from core.steam_license import SteamInstallInfo, detect_steam_game
from core.version_catalog import load_catalog_versions
from core.version_removal import (
    RemovalBlockReason,
    RemoveScope,
    remove_version_from_catalog,
    removal_blocked,
)
from core.versions import GameVersion, versions_file_path
from ui.config_restore_dialog import ConfigRestoreDialog
from core.install_paths import install_root_volume_available, suggested_install_root
from ui.add_version_dialog import AddVersionDialog
from ui.depot_bootstrap_dialog import ensure_depot_downloader_ui
from ui.versions_info_dialog import VersionsInfoDialog
from ui.dialogs import (
    CredentialsDialog,
    InstallRootDialog,
    RemoveVersionDialog,
    SteamGuardDialog,
)
from core.version_store import user_manifest_ids
from ui.mods_tab import ModsTabWidget
from ui.pages.backups_page import BackupsPage
from ui.pages.mods_page import ModsPage
from ui.pages.profiles_page import ProfilesPage
from ui.pages.settings_page import SettingsPage
from ui.pages.versions_page import VersionsPage
from ui.profile_dialog import ProfileDialog
from ui.branding import logo_mark_path
from ui.widgets.community_footer import CommunityFooter
from ui.theme import COLOR_PANEL, icon_path
from ui.workers.fs_workers import DirectorySizeService
from ui.workers.launch_worker import LaunchFlowWorker
from ui.workers.update_check_worker import UpdateCheckThread


_SIDEBAR_WIDTH = 200
_SIDEBAR_ITEM_HEIGHT = 44
_SIDEBAR_ICON_SIZE = 22


class _DownloadBottomWait(Enum):
    NONE = auto()
    STEAM_APP = auto()
    MANIFEST = auto()


class MainWindow(QMainWindow):
    def __init__(
        self,
        project_root: Path,
        parent: QWidget | None = None,
        *,
        settings: AppSettings | None = None,
        app: QApplication | None = None,
    ) -> None:
        super().__init__(parent)
        self._project_root = project_root
        self._app = app
        self._settings = settings or AppSettings()
        self._applying_profile = False
        self._versions: list[GameVersion] = []
        self._builtin_versions: list[GameVersion] = []
        self.startup_cancelled = False
        self._shutting_down = False
        self._shutdown_done = False
        self._steam_install = SteamInstallInfo(message=tr("main.game_detecting"))
        self._downloading_root: Path | None = None
        self._last_launch_root: Path | None = None
        self._launch_thread: QThread | None = None
        self._launch_worker: LaunchFlowWorker | None = None
        self._update_thread: UpdateCheckThread | None = None
        self._update_html_url = ""
        self._update_latest_tag = ""
        self._play_launching = False
        self._presence_launch_version: str | None = None
        self._restoring_ui = False
        configure_presence(enabled=self._settings.discord_rich_presence())
        self._discord_presence_log = DiscordPresenceLogBridge(self)
        self._discord_presence_log.message.connect(self._append_log)
        attach_discord_log_bridge(self._discord_presence_log)
        self._download_bottom_wait = _DownloadBottomWait.NONE
        self._download_wait_since: float | None = None
        self._download_integrated_ui = True

        self._geometry_save_timer = QTimer(self)
        self._geometry_save_timer.setSingleShot(True)
        self._geometry_save_timer.setInterval(500)
        self._geometry_save_timer.timeout.connect(self._save_window_geometry)

        self._size_service = DirectorySizeService()
        self._size_service.size_ready.connect(self._on_dir_size_ready)

        self.setWindowTitle(tr("app.title"))
        self.setMinimumSize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)
        self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)

        central = QWidget()
        central.setObjectName("AppRoot")
        central.setAutoFillBackground(False)
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.sidebar = QListWidget()
        self.sidebar.setObjectName("Sidebar")
        self.sidebar.setFrameShape(QFrame.Shape.NoFrame)
        self.sidebar.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar.setUniformItemSizes(True)
        self.sidebar.setSpacing(0)
        self.sidebar.setIconSize(QSize(_SIDEBAR_ICON_SIZE, _SIDEBAR_ICON_SIZE))
        viewport = self.sidebar.viewport()
        panel = QPalette(viewport.palette())
        panel.setColor(QPalette.ColorRole.Window, QColor(COLOR_PANEL))
        viewport.setPalette(panel)
        viewport.setAutoFillBackground(True)
        self._nav_items = [
            ("versions", "nav.versions"),
            ("mods", "nav.mods"),
            ("profiles", "nav.profiles"),
            ("backups", "nav.backups"),
        ]
        for key, label_key in self._nav_items:
            item = QListWidgetItem(QIcon(str(icon_path(key))), tr(label_key))
            item.setData(Qt.ItemDataRole.UserRole, key)
            self.sidebar.addItem(item)
        self._settings_nav_item = QListWidgetItem(
            QIcon(str(icon_path("settings"))),
            tr("nav.settings"),
        )
        self._settings_nav_item.setData(Qt.ItemDataRole.UserRole, "settings")
        self.sidebar.addItem(self._settings_nav_item)
        self._sync_sidebar_layout()
        self.sidebar.currentRowChanged.connect(self._on_nav_changed)

        self.community_footer = CommunityFooter(compact=True)
        sidebar_column = QWidget()
        sidebar_column.setFixedWidth(_SIDEBAR_WIDTH)
        sidebar_layout = QVBoxLayout(sidebar_column)
        sidebar_layout.setContentsMargins(0, 0, 0, 0)
        sidebar_layout.setSpacing(0)
        sidebar_layout.addWidget(self.sidebar, stretch=1)
        sidebar_layout.addWidget(self.community_footer)
        root.addWidget(sidebar_column)

        main_col = QVBoxLayout()
        main_col.setContentsMargins(0, 0, 0, 0)
        main_col.setSpacing(0)

        top_bar = QWidget()
        top_bar.setObjectName("TopStatusBar")
        top_layout = QHBoxLayout(top_bar)
        top_layout.setContentsMargins(16, 8, 16, 8)
        self.brand_logo = QLabel()
        self.brand_logo.setObjectName("TopBarLogo")
        self.brand_logo.setFixedSize(32, 32)
        self.brand_logo.setScaledContents(True)
        mark = logo_mark_path()
        if mark is not None:
            pix = QPixmap(str(mark))
            if not pix.isNull():
                self.brand_logo.setPixmap(
                    pix.scaled(
                        32,
                        32,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
        top_layout.addWidget(self.brand_logo)

        self.update_banner = QWidget()
        self.update_banner.setObjectName("UpdateBanner")
        update_row = QHBoxLayout(self.update_banner)
        update_row.setContentsMargins(8, 0, 8, 0)
        update_row.setSpacing(8)
        self.update_banner_label = QLabel()
        self.update_banner_label.setObjectName("StatusOk")
        self.update_open_button = QPushButton()
        self.update_open_button.clicked.connect(self._open_update_download_page)
        update_row.addWidget(self.update_banner_label)
        update_row.addWidget(self.update_open_button)
        self.update_banner.hide()
        top_layout.addWidget(self.update_banner)

        top_layout.addStretch()

        self.disk_status = QLabel()
        self.disk_status.setObjectName("StatusMuted")
        top_layout.addWidget(self.disk_status)

        self.profile_status = QLabel()
        top_layout.addWidget(self.profile_status)
        main_col.addWidget(top_bar)

        self.stack = QStackedWidget()
        self.versions_page = VersionsPage()
        self.mods_tab = ModsTabWidget(
            selected_target=self._selected_target,
            active_profile=self._active_profile,
            resolve_mod_paths=resolve_version_mod_paths,
            target_version_name=self._target_version_name,
            save_profile_mods=self._save_profile_enabled_mods,
        )
        self.mods_page = ModsPage(self.mods_tab)
        self.profiles_page = ProfilesPage()
        self.backups_page = BackupsPage()
        self.settings_page = SettingsPage(self._settings, self._project_root)

        self.stack.addWidget(self.versions_page)
        self.stack.addWidget(self.mods_page)
        self.stack.addWidget(self.profiles_page)
        self.stack.addWidget(self.backups_page)
        self.stack.addWidget(self.settings_page)
        main_col.addWidget(self.stack, stretch=1)

        log_wrap = QWidget()
        log_layout = QVBoxLayout(log_wrap)
        log_layout.setContentsMargins(16, 0, 16, 0)
        self.log_panel = QTextEdit()
        self.log_panel.setObjectName("LogPanel")
        self.log_panel.setReadOnly(True)
        self.log_panel.hide()
        log_layout.addWidget(self.log_panel)
        main_col.addWidget(log_wrap)

        bottom = QWidget()
        bottom.setObjectName("BottomBar")
        bottom_layout = QHBoxLayout(bottom)
        bottom_layout.setContentsMargins(16, 8, 16, 8)

        self.lbl_version_combo = QLabel()
        bottom_layout.addWidget(self.lbl_version_combo)
        self.version_combo = QComboBox()
        self.version_combo.setMinimumWidth(220)
        self.version_combo.currentIndexChanged.connect(self._on_version_combo_changed)
        bottom_layout.addWidget(self.version_combo)

        self.lbl_render_combo = QLabel()
        bottom_layout.addWidget(self.lbl_render_combo)
        self.render_api_combo = QComboBox()
        self.render_api_combo.addItem("", "dx12")
        self.render_api_combo.addItem("", "dx11")
        index = self.render_api_combo.findData(self._settings.render_api())
        if index >= 0:
            self.render_api_combo.setCurrentIndex(index)
        self.render_api_combo.currentIndexChanged.connect(self._on_render_api_changed)
        bottom_layout.addWidget(self.render_api_combo)

        self.download_status_label = QLabel()
        self.download_status_label.setObjectName("StatusMuted")
        self.download_status_label.setMinimumWidth(280)
        self.download_status_label.hide()
        bottom_layout.addWidget(self.download_status_label)

        self._download_wait_timer = QTimer(self)
        self._download_wait_timer.setInterval(1000)
        self._download_wait_timer.timeout.connect(self._tick_download_wait_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setFixedWidth(160)
        bottom_layout.addWidget(self.progress)

        self.download_speed_label = QLabel()
        self.download_speed_label.setObjectName("StatusMuted")
        self.download_speed_label.setFixedWidth(100)
        self.download_speed_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        bottom_layout.addWidget(self.download_speed_label)

        self.cancel_button = QPushButton()
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self._on_cancel_clicked)
        bottom_layout.addWidget(self.cancel_button)

        self.log_toggle = QPushButton()
        self.log_toggle.setCheckable(True)
        self.log_toggle.toggled.connect(self._on_log_toggled)
        bottom_layout.addWidget(self.log_toggle)

        self.info_button = QPushButton()
        info_icon = self.style().standardIcon(
            QStyle.StandardPixmap.SP_MessageBoxInformation
        )
        if not info_icon.isNull():
            self.info_button.setIcon(info_icon)
        self.info_button.clicked.connect(self._on_versions_info_clicked)
        bottom_layout.addWidget(self.info_button)

        bottom_layout.addStretch()

        self.play_button = QPushButton()
        self.play_button.setObjectName("PlayButton")
        self.play_button.clicked.connect(self._on_launch_clicked)
        self.play_button.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )
        bottom_layout.addWidget(self.play_button)
        main_col.addWidget(bottom)

        root.addLayout(main_col, stretch=1)

        self.downloader = DepotDownloaderService(project_root, self)
        self.downloader.log_line.connect(self._on_downloader_log_line)
        self.downloader.progress.connect(self._on_download_progress)
        self.downloader.transfer_stats.connect(self._on_download_transfer_stats)
        self.downloader.password_required.connect(self._on_password_required)
        self.downloader.steam_guard_required.connect(self._on_steam_guard_required)
        self.downloader.steam_mobile_confirm.connect(self._on_steam_mobile_confirm)
        self.downloader.auth_submitted.connect(self._on_download_auth_submitted)
        self.downloader.error.connect(self._show_error)
        self.downloader.state_changed.connect(self._on_download_state)

        self.versions_page.selection_changed.connect(self._on_version_selection_changed)
        self.versions_page.download_requested.connect(self._on_download_clicked)
        self.versions_page.delete_requested.connect(self._on_remove_requested)
        self.versions_page.restore_requested.connect(self._on_restore_version_requested)
        self.versions_page.open_folder_requested.connect(self._on_open_version_folder)
        self.versions_page.add_version_requested.connect(self._on_add_version_requested)

        self.profiles_page.create_requested.connect(self._on_profile_create)
        self.profiles_page.edit_requested.connect(self._on_profile_edit)
        self.profiles_page.delete_requested.connect(self._on_profile_delete)
        self.profiles_page.selection_changed.connect(self._on_profile_page_selection)

        self.backups_page.backup_requested.connect(self._on_config_backup)
        self.backups_page.restore_requested.connect(self._on_config_restore)

        self.settings_page.install_root_saved.connect(self._on_settings_saved)
        self.settings_page.show_hidden_versions_changed.connect(self._reload_versions)
        self.settings_page.steam_refresh_requested.connect(self._refresh_game_detection)
        self.settings_page.language_changed.connect(self._on_language_changed)
        self.settings_page.ui_reset_requested.connect(self._on_ui_reset_requested)
        self.settings_page.steam_login_forgotten.connect(self._on_steam_login_forgotten)
        self.settings_page.discord_presence_changed.connect(
            lambda enabled: configure_presence(enabled=enabled)
        )

        self._ensure_install_root_configured()
        if self.startup_cancelled:
            self.finalize_shutdown(save_ui=False)
            return

        self.retranslate_ui()
        self._restoring_ui = True
        self._seed_persisted_folder_sizes()
        self._restore_window_geometry()
        self._restore_sidebar_page()
        self._restore_log_panel()
        self._refresh_disk_info()
        self._refresh_game_detection()
        self._reload_profiles_ui()
        self._restoring_ui = False
        self._maybe_check_updates_on_startup()

    def _on_language_changed(self, locale: str) -> None:
        set_locale(locale)
        self.retranslate_ui()

    def _ensure_install_root_configured(self) -> None:
        while True:
            if self._settings.has_install_root():
                path = self._settings.install_root()
                if install_root_volume_available(path):
                    return
                QMessageBox.warning(
                    self,
                    tr("app.title"),
                    tr("main.install_root_drive_missing"),
                )
                initial = str(path)
            else:
                initial = str(suggested_install_root())

            dialog = InstallRootDialog(self, initial_path=initial)
            dialog.retranslate_ui()
            if dialog.exec() != QDialog.DialogCode.Accepted:
                self.startup_cancelled = True
                return
            chosen = dialog.path()
            if not chosen:
                continue
            root = Path(chosen)
            if not install_root_volume_available(root):
                QMessageBox.warning(
                    self,
                    tr("app.title"),
                    tr("main.install_root_drive_missing"),
                )
                continue
            self._settings.set_install_root(root)
            self.settings_page.reload_from_settings()
            return

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("app.title"))
        for row, (_key, label_key) in enumerate(self._nav_items):
            item = self.sidebar.item(row)
            if item is not None:
                item.setText(tr(label_key))
        if self._settings_nav_item is not None:
            self._settings_nav_item.setText(tr("nav.settings"))
        self._sync_sidebar_layout()

        self._refresh_download_speed_label()
        self.lbl_version_combo.setText(tr("main.version_label"))
        self.lbl_render_combo.setText(tr("main.render_label"))
        self.render_api_combo.setItemText(0, tr("main.render_dx12"))
        self.render_api_combo.setItemText(1, tr("main.render_dx11"))
        self.cancel_button.setText(tr("main.cancel"))
        self.log_toggle.setText(
            tr("main.log_hide") if self.log_panel.isVisible() else tr("main.log_show")
        )
        self.info_button.setText(tr("versions_info.button"))
        self.play_button.setText(
            tr("main.launching") if self._play_launching else tr("main.play")
        )

        self.community_footer.retranslate_ui()
        self.settings_page.retranslate_ui()
        self.versions_page.retranslate_ui()
        self.backups_page.retranslate_ui()
        self.profiles_page.retranslate_ui()
        self.mods_tab.retranslate_ui()
        self._refresh_game_detection()
        self._update_profile_status()
        self._refresh_disk_info()
        self._tick_download_wait_label()
        self._refresh_update_banner_text()

    def _refresh_update_banner_text(self) -> None:
        if not self.update_banner.isVisible() or not self._update_latest_tag:
            return
        self.update_banner_label.setText(
            tr("update.available", version=self._update_latest_tag)
        )
        self.update_open_button.setText(tr("update.open_download"))

    def _open_update_download_page(self) -> None:
        if self._update_html_url:
            QDesktopServices.openUrl(QUrl(self._update_html_url))

    def _maybe_check_updates_on_startup(self) -> None:
        if self.startup_cancelled or self._shutting_down:
            return
        if not self._settings.check_updates_on_startup():
            return
        if self._update_thread is not None and self._update_thread.isRunning():
            return
        thread = UpdateCheckThread(self)
        thread.completed.connect(self._on_update_check_completed)
        thread.finished.connect(self._clear_update_thread)
        self._update_thread = thread
        thread.start()

    def finalize_shutdown(self, *, save_ui: bool = True) -> None:
        if self._shutdown_done:
            return
        self._shutdown_done = True
        self._shutting_down = True
        configure_presence(enabled=False)
        attach_discord_log_bridge(None)
        if self.downloader.is_running():
            self.downloader.shutdown(10_000)
        if self._launch_thread is not None and self._launch_thread.isRunning():
            self._launch_thread.quit()
            self._launch_thread.wait(10_000)
        self.mods_tab.shutdown(30_000)
        self._stop_update_thread(wait_ms=6_000)
        if save_ui:
            self._save_ui_state()

    def _stop_update_thread(self, *, wait_ms: int = 6_000) -> None:
        thread = self._update_thread
        if thread is None:
            return
        self._update_thread = None
        if not thread.isRunning():
            return
        thread.request_cancel()
        thread.wait(wait_ms)

    def _clear_update_thread(self) -> None:
        self._update_thread = None

    def _on_update_check_completed(self, result: object) -> None:
        if not isinstance(result, UpdateCheckResult):
            self._append_log(tr("update.check_failed"))
            return
        if result.status == "available":
            self._update_latest_tag = result.tag_name
            self._update_html_url = result.html_url
            self._refresh_update_banner_text()
            self.update_banner.show()
            return
        if result.status == "current":
            self._append_log(tr("update.check_up_to_date"))
            return
        self._append_log(tr("update.check_failed"))

    def _sync_sidebar_layout(self) -> None:
        hint = QSize(_SIDEBAR_WIDTH - 16, _SIDEBAR_ITEM_HEIGHT)
        for index in range(self.sidebar.count()):
            item = self.sidebar.item(index)
            if item is not None:
                item.setSizeHint(hint)
                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
                )

    def _refresh_download_speed_label(self) -> None:
        if self.downloader.is_running():
            return
        self.download_speed_label.setText(tr("main.download_speed_idle"))

    def _seed_persisted_folder_sizes(self) -> None:
        for path_key, (size, _ts) in self._settings.ui_folder_sizes().items():
            path = Path(path_key)
            if not path.is_dir():
                continue
            self._size_service.seed(path, size)

    def _restore_window_geometry(self) -> None:
        saved = self._settings.ui_window_geometry()
        if saved is None:
            self._center_default_window()
            return
        fitted = fit_window_geometry(
            saved,
            min_width=self.minimumWidth(),
            min_height=self.minimumHeight(),
        )
        if fitted.maximized:
            self.showNormal()
        self.setGeometry(fitted.x, fitted.y, fitted.width, fitted.height)
        if fitted.maximized:
            self.showMaximized()

    def _center_default_window(self) -> None:
        self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return
        area = screen.availableGeometry()
        x = area.x() + max(0, (area.width() - DEFAULT_WINDOW_WIDTH) // 2)
        y = area.y() + max(0, (area.height() - DEFAULT_WINDOW_HEIGHT) // 2)
        self.move(x, y)

    def _restore_sidebar_page(self) -> None:
        page = self._settings.ui_sidebar_page()
        for row in range(self.sidebar.count()):
            item = self.sidebar.item(row)
            if item is None:
                continue
            key = item.data(Qt.ItemDataRole.UserRole)
            if key == page:
                self.sidebar.setCurrentRow(row)
                return
        self.sidebar.setCurrentRow(0)

    def _restore_log_panel(self) -> None:
        visible = self._settings.ui_log_visible()
        self.log_toggle.blockSignals(True)
        self.log_toggle.setChecked(visible)
        self.log_toggle.blockSignals(False)
        self.log_panel.setVisible(visible)

    def _save_window_geometry(self) -> None:
        if self._restoring_ui:
            return
        maximized = self.isMaximized()
        rect = self.normalGeometry() if maximized else self.geometry()
        geometry = WindowGeometry(
            rect.x(),
            rect.y(),
            rect.width(),
            rect.height(),
            maximized,
        )
        self._settings.set_ui_window_geometry(geometry)

    def _save_sidebar_page(self) -> None:
        if self._restoring_ui:
            return
        row = self.sidebar.currentRow()
        if row < 0:
            return
        item = self.sidebar.item(row)
        if item is None:
            return
        key = item.data(Qt.ItemDataRole.UserRole)
        if isinstance(key, str):
            self._settings.set_ui_sidebar_page(key)

    def _save_log_visible(self) -> None:
        if self._restoring_ui:
            return
        self._settings.set_ui_log_visible(self.log_panel.isVisible())

    def _save_selected_version(self) -> None:
        if self._restoring_ui or self._applying_profile:
            return
        target = self._selected_target()
        if target is None:
            return
        name = self._target_version_name(target)
        if name:
            self._settings.set_ui_selected_version(name)

    def _apply_saved_version_selection(self) -> bool:
        name = self._settings.ui_selected_version()
        if not name:
            return False
        self.versions_page.select_version_name(name, STEAM_VERSION_KEY)
        return self.versions_page.selected_target() is not None

    def _save_ui_state(self) -> None:
        self._save_window_geometry()
        self._save_sidebar_page()
        self._save_log_visible()
        self._save_selected_version()

    def _on_ui_reset_requested(self) -> None:
        self._settings.reset_ui_settings()
        self._settings.set_render_api(DEFAULT_RENDER_API)
        self._restoring_ui = True
        self._size_service.clear_cache()
        self.showNormal()
        self._center_default_window()
        self.sidebar.setCurrentRow(0)
        self.log_toggle.blockSignals(True)
        self.log_toggle.setChecked(False)
        self.log_toggle.blockSignals(False)
        self.log_panel.hide()
        index = self.render_api_combo.findData(DEFAULT_RENDER_API)
        if index >= 0:
            self.render_api_combo.setCurrentIndex(index)
        self.log_toggle.setText(tr("main.log_show"))
        self._refresh_game_detection()
        self._restoring_ui = False

    def closeEvent(self, event) -> None:  # noqa: N802
        if self.downloader.is_running():
            answer = QMessageBox.question(
                self,
                tr("main.close_download_title"),
                tr("main.close_download_question"),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self._shutting_down = True
        self.finalize_shutdown(save_ui=True)
        super().closeEvent(event)

    def moveEvent(self, event) -> None:  # noqa: N802
        super().moveEvent(event)
        self._geometry_save_timer.start()

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._geometry_save_timer.start()

    def changeEvent(self, event) -> None:  # noqa: N802
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and not self._restoring_ui:
            self._geometry_save_timer.start()

    def _on_nav_changed(self, row: int) -> None:
        if row < 0 or row >= self.sidebar.count():
            return
        key = self.sidebar.item(row).data(Qt.ItemDataRole.UserRole)
        mapping = {
            "versions": 0,
            "mods": 1,
            "profiles": 2,
            "backups": 3,
            "settings": 4,
        }
        if isinstance(key, str) and key in mapping:
            self.stack.setCurrentIndex(mapping[key])
        self._save_sidebar_page()

    def _on_log_toggled(self, visible: bool) -> None:
        self.log_panel.setVisible(visible)
        self.log_toggle.setText(
            tr("main.log_hide") if visible else tr("main.log_show")
        )
        self._save_log_visible()

    def _on_dir_size_ready(self, key: str, size: object) -> None:
        if not isinstance(size, int):
            return
        self.versions_page.update_size(Path(key), size)
        self._settings.remember_ui_folder_size(key, size)
        combo_index = self.version_combo.currentIndex()
        if combo_index < 0:
            return
        target = self.version_combo.currentData()
        if isinstance(target, LaunchTarget) and str(target.root.resolve()) == key:
            pass

    def _reload_profiles_ui(self) -> None:
        profiles = self._settings.profiles()
        active = self._settings.active_profile_id()
        self.profiles_page.set_profiles(profiles, active)
        self._update_profile_status()

    def _update_profile_status(self) -> None:
        profile = self._active_profile()
        if profile is None:
            self.profile_status.setText(tr("main.profile_no_active"))
        else:
            self.profile_status.setText(tr("main.profile_named", name=profile.name))

    def _on_profile_page_selection(self, profile_id: int | None) -> None:
        self._settings.set_active_profile_id(profile_id)
        self._update_profile_status()
        profile = self._active_profile()
        if profile is not None:
            self._apply_profile(profile)
        self.mods_tab.refresh()

    def _active_profile(self) -> Profile | None:
        profile_id = self._settings.active_profile_id()
        if profile_id is None:
            return None
        return self._settings.profile(profile_id)

    def _save_profile_enabled_mods(self, profile_id: int, enabled_mods: list[str]) -> None:
        self._settings.save_profile(profile_id, enabled_mods=enabled_mods)

    @staticmethod
    def _target_version_name(target: LaunchTarget) -> str | None:
        if target.kind == "steam":
            return STEAM_VERSION_KEY
        if target.version is not None:
            return target.version.name
        return None

    def _apply_profile(self, profile: Profile) -> None:
        self._applying_profile = True
        self.versions_page.select_version_name(profile.version_name, STEAM_VERSION_KEY)
        self._sync_version_combo_to_selection()
        index = self.render_api_combo.findData(profile.render_api)
        if index >= 0:
            self.render_api_combo.setCurrentIndex(index)
        self._applying_profile = False
        self._save_selected_version()

    def _selected_target(self) -> LaunchTarget | None:
        return self.versions_page.selected_target()

    @staticmethod
    def _target_root_key(target: LaunchTarget | None) -> str | None:
        if target is None:
            return None
        return str(target.root.resolve())

    def _current_target(self) -> LaunchTarget | None:
        data = self.version_combo.currentData()
        if isinstance(data, LaunchTarget):
            return data
        return self._selected_target()

    def _launch_target(self) -> LaunchTarget | None:
        return self._current_target()

    def _sync_version_combo_to_selection(self) -> None:
        target = self.versions_page.selected_target()
        key = self._target_root_key(target)
        if key is None:
            return
        for i in range(self.version_combo.count()):
            data = self.version_combo.itemData(i)
            if isinstance(data, LaunchTarget) and self._target_root_key(data) == key:
                self.version_combo.blockSignals(True)
                self.version_combo.setCurrentIndex(i)
                self.version_combo.blockSignals(False)
                return

    def _restore_version_selection(
        self,
        targets: list[LaunchTarget],
        *,
        prev_root: str | None,
        prev_version: str | None,
    ) -> bool:
        if prev_root:
            for target in targets:
                if self._target_root_key(target) == prev_root:
                    self.versions_page.select_target(target)
                    return True
        if prev_version:
            self.versions_page.select_version_name(prev_version, STEAM_VERSION_KEY)
            if self.versions_page.selected_target() is not None:
                return True
        return False

    def _rebuild_version_combo(self, targets: list[LaunchTarget]) -> None:
        self.version_combo.blockSignals(True)
        self.version_combo.clear()
        for target in targets:
            if target.kind == "steam":
                label = tr("main.combo_steam")
            else:
                version = target.version
                label = version.name if version else target.title
            self.version_combo.addItem(label, target)
        self.version_combo.blockSignals(False)
        self._sync_version_combo_to_selection()

    def _on_version_combo_changed(self, _index: int) -> None:
        target = self.version_combo.currentData()
        if isinstance(target, LaunchTarget):
            self.versions_page.select_target(target)
            self._update_action_buttons()
            self.mods_tab.refresh()

    def _on_version_selection_changed(self, _target: LaunchTarget) -> None:
        self._sync_version_combo_to_selection()
        self._update_action_buttons()
        self.mods_tab.refresh()
        self._save_selected_version()

    def _install_root(self) -> Path:
        return self._settings.install_root()

    def _refresh_disk_info(self) -> None:
        root = self._install_root()
        self.disk_status.setText(
            tr("disk.status", root=root, summary=disk_usage_summary(root))
        )

    def _refresh_game_detection(self) -> None:
        self._steam_install = detect_steam_game(self._settings.steam_game_path())
        self._reload_versions()
        targets = build_launch_targets(
            self._steam_install, self._install_root(), self._versions
        )
        summary = summarize_game_presence(self._steam_install, targets)
        has_exe = any(t.executable for t in targets)
        self.settings_page.set_steam_status(summary, has_exe=has_exe)
        self._update_action_buttons()

    def _reload_versions(self) -> None:
        path = versions_file_path(self._project_root)
        try:
            show_hidden = self._settings.show_hidden_versions()
            visible, builtin, hidden = load_catalog_versions(
                path,
                db_path=self._settings.db_path(),
                show_hidden=show_hidden,
            )
            self._versions = visible
            self._builtin_versions = builtin
        except (OSError, ValueError) as exc:
            self._show_error(str(exc))
            self._versions = []
            self._builtin_versions = []
            return

        targets = build_launch_targets(
            self._steam_install, self._install_root(), self._versions
        )
        prev = self.versions_page.selected_target()
        prev_root = self._target_root_key(prev)
        prev_version = self._target_version_name(prev) if prev is not None else None
        hidden_ids = hidden if show_hidden else set()
        user_ids = user_manifest_ids(self._settings.db_path())
        self.versions_page.set_targets(
            targets,
            hidden_manifest_ids=hidden_ids,
            user_manifest_ids=user_ids,
        )
        self._rebuild_version_combo(targets)

        if targets:
            if not self._restore_version_selection(
                targets,
                prev_root=prev_root,
                prev_version=prev_version,
            ):
                profile = self._active_profile()
                if profile is not None:
                    self.versions_page.select_version_name(
                        profile.version_name, STEAM_VERSION_KEY
                    )
                elif not self._apply_saved_version_selection():
                    self.versions_page.select_target(targets[0])
            self._sync_version_combo_to_selection()

        for target in targets:
            if target.installed and target.root.is_dir():
                self._size_service.request(target.root)

        self._update_action_buttons()
        self.mods_tab.refresh()

    def _update_action_buttons(self) -> None:
        target = self._current_target()
        downloading = self.downloader.is_running()
        launching = self._launch_thread is not None
        if target is None:
            can_launch = False
        elif target.kind == "steam":
            can_launch = target.executable is not None
        else:
            can_launch = target.executable is not None
        self.play_button.setEnabled(not downloading and can_launch and not launching)
        self.settings_page.set_download_options_enabled(not downloading)
        self.versions_page.set_interactive(downloading=downloading)

    def _selected_render_api(self) -> str:
        api = self.render_api_combo.currentData()
        return api if isinstance(api, str) else self._settings.render_api()

    def _on_render_api_changed(self) -> None:
        if self._applying_profile:
            return
        api = self.render_api_combo.currentData()
        if not isinstance(api, str):
            return
        profile = self._active_profile()
        if profile is not None:
            self._settings.save_profile(profile.id, render_api=api)
            return
        self._settings.set_render_api(api)

    def _launch_options_from_profile(self) -> tuple[str, str, set[str]]:
        profile = self._active_profile()
        if profile is None:
            return self._selected_render_api(), "", set()
        launch_args = profile.launch_args
        legacy_cli = [m for m in profile.enabled_mods if m.startswith("-")]
        if legacy_cli:
            launch_args = (launch_args + " " + " ".join(legacy_cli)).strip()
        pak_ids = {m for m in profile.enabled_mods if m and not m.startswith("-")}
        return profile.render_api, launch_args, pak_ids

    def _resolve_mod_paths_for_target(self, target: LaunchTarget) -> VersionModPaths:
        return resolve_version_mod_paths(target)

    def _resolve_mod_paths_for_version_name(self, version_name: str) -> VersionModPaths | None:
        target = self.versions_page.target_by_version_name(version_name)
        if target is not None:
            return resolve_version_mod_paths(target)
        for version in self._versions:
            if version.name != version_name:
                continue
            root = version_directory(self._install_root(), version.name)
            return resolve_version_mod_paths(
                LaunchTarget(
                    kind="depot",
                    title=version.name,
                    root=root,
                    executable=None,
                    version=version,
                )
            )
        if version_name == STEAM_VERSION_KEY and self._steam_install.steam_game_dir is not None:
            root = self._steam_install.steam_game_dir
            return resolve_version_mod_paths(
                LaunchTarget(
                    kind="steam",
                    title="steam",
                    root=root,
                    executable=None,
                )
            )
        return None

    def _on_launch_clicked(self) -> None:
        if self._launch_thread is not None:
            return
        target = self._launch_target()
        if target is None:
            return
        profile = self._active_profile()
        render_api, launch_args, pak_ids = self._launch_options_from_profile()
        sync_mods = profile is not None
        mod_paths = (
            self._resolve_mod_paths_for_target(target) if sync_mods else None
        )
        self._play_launching = True
        self._presence_launch_version = target.title
        self.play_button.setText(tr("main.launching"))
        self.play_button.setEnabled(False)

        self._launch_thread = QThread(self)
        self._launch_worker = LaunchFlowWorker(
            target,
            self._steam_install,
            sync_mods=sync_mods,
            mod_paths=mod_paths,
            pak_ids=pak_ids,
            game_paks_dir=resolve_paks_dir(target),
            import_appdata_vault=target.kind == "steam",
            render_api=render_api,
            launch_args=launch_args,
        )
        self._last_launch_root = target.root.resolve()
        self._launch_worker.moveToThread(self._launch_thread)
        self._launch_thread.started.connect(self._launch_worker.run)
        self._launch_worker.finished.connect(self._on_launch_finished)
        self._launch_worker.finished.connect(self._launch_thread.quit)
        self._launch_worker.finished.connect(self._launch_worker.deleteLater)
        self._launch_thread.finished.connect(self._launch_thread.deleteLater)
        self._launch_thread.finished.connect(self._clear_launch_thread)
        self._launch_thread.start()

    def _clear_launch_thread(self) -> None:
        self._launch_thread = None
        self._launch_worker = None

    def _on_launch_finished(self, result: object) -> None:
        self._play_launching = False
        self.play_button.setText(tr("main.play"))
        if not isinstance(result, LaunchFlowResult):
            self._append_log(
                "Discord Rich Presence: notify skipped, invalid launch result"
            )
            self._update_action_buttons()
            return
        for line in result.log_lines:
            self._append_log(line)
        if result.game_still_running:
            QMessageBox.warning(
                self,
                tr("app.title"),
                tr("launch.game_running"),
            )
        elif result.missing_executable:
            QMessageBox.critical(
                self,
                tr("app.title"),
                tr("launch.missing_exe"),
            )
        elif result.user_message:
            QMessageBox.critical(self, tr("app.title"), result.user_message)

        presence_enabled = self._settings.discord_rich_presence()
        launch_version = self._presence_launch_version
        if not presence_enabled:
            self._append_log(
                "Discord Rich Presence: notify skipped, setting disabled"
            )
        elif not result.ok:
            self._append_log("Discord Rich Presence: notify skipped, result.ok=False")
        elif result.game_still_running:
            self._append_log(
                "Discord Rich Presence: notify skipped, game_still_running=True"
            )
        elif result.missing_executable:
            self._append_log(
                "Discord Rich Presence: notify skipped, missing_executable=True"
            )
        elif not launch_version:
            self._append_log(
                "Discord Rich Presence: notify skipped, no launch version name"
            )
        else:
            self._append_log(
                f"Discord Rich Presence: calling notify_game_launched "
                f"({launch_version!r})"
            )
            notify_game_launched(launch_version, enabled=True)
        self._presence_launch_version = None
        self._update_action_buttons()

    def _on_open_version_folder(self, target: LaunchTarget) -> None:
        if not target.installed:
            return
        open_in_file_manager(target.root)

    def _on_versions_info_clicked(self) -> None:
        dialog = VersionsInfoDialog(self)
        dialog.retranslate_ui()
        dialog.exec()

    def _on_add_version_requested(self) -> None:
        if self.downloader.is_running():
            QMessageBox.information(
                self,
                tr("add_version.dialog_title"),
                tr("add_version.blocked_download"),
            )
            return
        dialog = AddVersionDialog(
            self,
            project_root=self._project_root,
            db_path=self._settings.db_path(),
            username=self._settings.steam_username(),
        )
        dialog.retranslate_ui()
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._reload_versions()
            self._refresh_disk_info()
            self.mods_tab.refresh()

    def _on_remove_requested(self, target: LaunchTarget) -> None:
        if target.version is None:
            return
        from core.game_process import is_ready_or_not_running

        if not is_ready_or_not_running():
            self._last_launch_root = None
        version = target.version
        root = target.root.resolve()
        downloading_root = (
            self._downloading_root.resolve()
            if self._downloading_root is not None
            else None
        )
        block = removal_blocked(
            target_root=root,
            downloading_root=downloading_root,
            downloader_running=self.downloader.is_running(),
            last_launch_root=self._last_launch_root,
        )
        if block is RemovalBlockReason.DOWNLOADING:
            QMessageBox.information(
                self,
                tr("remove.dialog_title"),
                tr("remove.blocked_download"),
            )
            return
        if block is RemovalBlockReason.GAME_RUNNING:
            QMessageBox.information(
                self,
                tr("remove.dialog_title"),
                tr("remove.blocked_game"),
            )
            return

        dialog = RemoveVersionDialog(
            self,
            version_name=version.name,
            files_on_disk=target.installed and target.root.is_dir(),
        )
        dialog.retranslate_ui()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        choice = dialog.choice()
        if choice not in (RemoveVersionDialog.LIST_ONLY, RemoveVersionDialog.LIST_AND_FILES):
            return
        scope = (
            RemoveScope.LIST_ONLY
            if choice == RemoveVersionDialog.LIST_ONLY
            else RemoveScope.LIST_AND_FILES
        )
        result = remove_version_from_catalog(
            version,
            builtin=self._builtin_versions,
            scope=scope,
            install_root=self._install_root(),
            db_path=self._settings.db_path(),
        )
        if not result.ok:
            args = result.message_args or {}
            QMessageBox.critical(
                self,
                tr("app.title"),
                tr(result.message_key, **args),
            )
            return
        if scope == RemoveScope.LIST_AND_FILES:
            self._size_service.invalidate(root)
            self._settings.remove_ui_folder_size(str(root))
        self._refresh_game_detection()
        self._refresh_disk_info()

    def _on_restore_version_requested(self, target: LaunchTarget) -> None:
        if target.version is None:
            return
        self._settings.unhide_version_manifest(target.version.manifest_id)
        QMessageBox.information(
            self,
            tr("app.title"),
            tr("remove.restored_ok"),
        )
        self._reload_versions()

    def _run_config_backup(self, label: str) -> bool:
        _ = label
        try:
            backup = create_backup()
        except (FileNotFoundError, OSError) as exc:
            self._append_log(tr("launch.backup_failed", error=str(exc)))
            return False
        for removed in prune_backups(MAX_BACKUPS):
            self._append_log(tr("launch.backup_removed", backup_id=removed))
        self._append_log(
            tr(
                "launch.backup_ok",
                backup_id=backup.backup_id,
                files=", ".join(backup.files),
            )
        )
        return True

    def _on_config_backup(self) -> None:
        if not self._run_config_backup("backup"):
            QMessageBox.warning(self, tr("backup.title"), tr("backup.fail"))

    def _on_config_restore(self) -> None:
        if is_ready_or_not_running():
            QMessageBox.warning(
                self,
                tr("backup.restore_title"),
                tr("backup.close_game"),
            )
            return
        dialog = ConfigRestoreDialog(self)
        dialog.retranslate_ui()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        backup_id = dialog.selected_backup_id()
        if not backup_id:
            return
        answer = QMessageBox.question(
            self,
            tr("backup.restore_title"),
            tr("backup.restore_confirm", backup_id=backup_id),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            logs = restore_backup(backup_id)
        except (FileNotFoundError, OSError) as exc:
            QMessageBox.critical(self, tr("backup.restore_title"), str(exc))
            return
        for line in logs:
            self._append_log(line)

    def _on_settings_saved(self) -> None:
        self._refresh_disk_info()
        self._refresh_game_detection()

    def _on_steam_login_forgotten(self, removed: object) -> None:
        if not isinstance(removed, list):
            return
        for path in removed:
            if isinstance(path, str) and path.strip():
                self._append_log(tr("settings.forget_steam_removed", path=path))

    def _on_profile_create(self) -> None:
        dialog = ProfileDialog(
            self._versions,
            self._resolve_mod_paths_for_version_name,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            profile = self._settings.add_profile(**values)
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, tr("profile.title"), tr("profile.duplicate"))
            return
        self._settings.set_active_profile_id(profile.id)
        self._reload_profiles_ui()
        self._apply_profile(profile)

    def _on_profile_edit(self) -> None:
        profile = self._active_profile()
        if profile is None:
            QMessageBox.information(self, tr("profile.title"), tr("profile.select_first"))
            return
        dialog = ProfileDialog(
            self._versions,
            self._resolve_mod_paths_for_version_name,
            profile=profile,
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        try:
            updated = self._settings.save_profile(profile.id, **values)
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, tr("profile.title"), tr("profile.duplicate"))
            return
        if updated is None:
            return
        self._reload_profiles_ui()
        self._apply_profile(updated)

    def _on_profile_delete(self) -> None:
        profile = self._active_profile()
        if profile is None:
            return
        answer = QMessageBox.question(
            self,
            tr("profile.delete_title"),
            tr("profile.delete_confirm", name=profile.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        self._settings.remove_profile(profile.id)
        if self._settings.active_profile_id() == profile.id:
            self._settings.set_active_profile_id(None)
        self._reload_profiles_ui()
        self.mods_tab.refresh()

    def _resolve_download_credentials(
        self,
        *,
        mobile: bool,
        use_console: bool,
    ) -> tuple[str, str] | None:
        saved_username = self._settings.steam_username().strip()
        dialog = CredentialsDialog(self)
        dialog.retranslate_ui()
        if saved_username:
            dialog.username_edit.setText(saved_username)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None

        username = dialog.username()
        if not username:
            QMessageBox.warning(self, tr("download.title"), tr("download.need_login"))
            return None

        self._settings.set_steam_username(username)
        password = dialog.password()
        if not use_console and mobile and not password:
            QMessageBox.warning(
                self,
                tr("download.title"),
                tr("download.need_password_mobile"),
            )
            return None
        return username, password

    def _check_disk_space(self) -> bool:
        root = self._install_root()
        free = disk_free_bytes(root)
        if free >= LOW_FREE_SPACE_BYTES:
            return True
        answer = QMessageBox.warning(
            self,
            tr("download.low_space_title"),
            tr(
                "download.low_space_body",
                free=format_bytes(free),
                recommended=format_bytes(LOW_FREE_SPACE_BYTES),
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        return answer == QMessageBox.StandardButton.Yes

    def _on_download_clicked(self, target: LaunchTarget | None = None) -> None:
        selected = target or self._selected_target()
        if selected is not None:
            self.versions_page.select_target(selected)
            self._sync_version_combo_to_selection()
        if selected is None or selected.kind != "depot" or selected.version is None:
            QMessageBox.information(
                self,
                tr("download.title"),
                tr("download.pick_depot"),
            )
            return
        version = selected.version
        if not self._check_disk_space():
            return
        if ensure_depot_downloader_ui(self) is None:
            return

        mobile = self._settings.mobile_steam_guard()
        use_console = self._settings.download_console_window()
        credentials = self._resolve_download_credentials(
            mobile=mobile,
            use_console=use_console,
        )
        if credentials is None:
            return
        username, password = credentials

        self._downloading_root = selected.root
        self._download_integrated_ui = not use_console
        self._clear_download_wait_ui()

        self.log_panel.clear()
        self.versions_page.auth_status_label.hide()
        if use_console:
            self.progress.setRange(0, 0)
        else:
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
        self.versions_page.set_downloading(selected.root, 0)
        self.download_speed_label.setText(tr("main.download_speed_idle"))

        self.downloader.start(
            version,
            username,
            password=password or None,
            install_root=self._install_root(),
            mobile_steam_guard=mobile,
            use_console_window=use_console,
            login_id=self._settings.ensure_steam_login_id(),
        )
        password = ""
        self._update_action_buttons()

    def _on_cancel_clicked(self) -> None:
        self.downloader.cancel()

    def _on_download_progress(self, value: int) -> None:
        if self._download_bottom_wait == _DownloadBottomWait.MANIFEST:
            self._clear_download_wait_ui()
        self.progress.setValue(value)
        if self._downloading_root is not None:
            self.versions_page.set_downloading(self._downloading_root, value)

    def _on_download_transfer_stats(self, stats: object) -> None:
        if not isinstance(stats, DownloadTransferStats):
            return
        if self._download_bottom_wait == _DownloadBottomWait.MANIFEST:
            self._clear_download_wait_ui()
        self.progress.setValue(stats.percent)
        if stats.speed_bytes_per_sec > 0:
            self.download_speed_label.setText(format_speed(stats.speed_bytes_per_sec))
        if self._downloading_root is not None:
            self.versions_page.set_downloading(self._downloading_root, stats.percent)
            self.versions_page.set_download_speed(
                self._downloading_root,
                stats.speed_bytes_per_sec,
            )

    def _on_password_required(self) -> None:
        if not self.downloader.is_running():
            return

        dialog = CredentialsDialog(self)
        dialog.retranslate_ui()
        dialog.username_edit.setText(self._settings.steam_username())
        dialog.username_edit.setEnabled(False)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        password = dialog.password()
        if password:
            self.downloader.send_stdin_line(password)

    def _on_steam_mobile_confirm(self) -> None:
        label = self.versions_page.auth_status_label
        label.setText(tr("download.steam_mobile_hint"))
        label.show()
        self._append_log(tr("download.steam_mobile_log"))
        self._enter_download_wait_steam_app()

    def _on_steam_guard_required(self) -> None:
        if not self.downloader.is_running():
            return
        self._enter_download_wait_steam_app()
        dialog = SteamGuardDialog(self)
        dialog.retranslate_ui()
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        code = dialog.code()
        if not code:
            return
        self.downloader.send_stdin_line(code)

    def _on_download_state(self, state: DownloadState) -> None:
        running = state == DownloadState.RUNNING
        self.cancel_button.setEnabled(running)
        if state in (DownloadState.FINISHED_OK, DownloadState.FINISHED_ERROR):
            self.versions_page.auth_status_label.hide()
            self._clear_download_wait_ui()
            self.progress.setRange(0, 100)
            self.progress.setValue(100 if state == DownloadState.FINISHED_OK else 0)
            completed_root: Path | None = None
            if self._downloading_root is not None:
                if state == DownloadState.FINISHED_OK:
                    completed_root = self._downloading_root.resolve()
                self.versions_page.set_downloading(self._downloading_root, None)
                self._size_service.invalidate(self._downloading_root)
                self._size_service.request(self._downloading_root)
            self._downloading_root = None
            self._refresh_download_speed_label()
            self._refresh_disk_info()
            self._refresh_game_detection()
            if completed_root is not None:
                for item in self.versions_page.all_targets():
                    if self._target_root_key(item) == str(completed_root):
                        self.versions_page.select_target(item)
                        self._sync_version_combo_to_selection()
                        self._save_selected_version()
                        break
        self._update_action_buttons()

    def _enter_download_wait_steam_app(self) -> None:
        if not self._download_integrated_ui or not self.downloader.is_running():
            return
        self._download_bottom_wait = _DownloadBottomWait.STEAM_APP
        self._download_wait_since = time.monotonic()
        self.progress.setRange(0, 0)
        self.download_status_label.show()
        self._tick_download_wait_label()
        if not self._download_wait_timer.isActive():
            self._download_wait_timer.start()

    def _enter_download_wait_manifest(self) -> None:
        if not self._download_integrated_ui or not self.downloader.is_running():
            return
        if self._download_bottom_wait == _DownloadBottomWait.STEAM_APP:
            return
        self._download_bottom_wait = _DownloadBottomWait.MANIFEST
        self._download_wait_since = time.monotonic()
        self.progress.setRange(0, 0)
        self.download_status_label.show()
        self._tick_download_wait_label()
        if not self._download_wait_timer.isActive():
            self._download_wait_timer.start()

    def _transition_steam_app_wait_to_manifest(self) -> None:
        if not self._download_integrated_ui or not self.downloader.is_running():
            return
        self._download_bottom_wait = _DownloadBottomWait.MANIFEST
        self._download_wait_since = time.monotonic()
        self._tick_download_wait_label()
        if not self._download_wait_timer.isActive():
            self._download_wait_timer.start()

    def _clear_download_wait_ui(self) -> None:
        self._download_bottom_wait = _DownloadBottomWait.NONE
        self._download_wait_since = None
        self._download_wait_timer.stop()
        self.download_status_label.hide()
        if (
            self.downloader.is_running()
            and self._download_integrated_ui
            and self.progress.maximum() == 0
        ):
            self.progress.setRange(0, 100)

    def _tick_download_wait_label(self) -> None:
        if self._download_wait_since is None:
            return
        elapsed = int(time.monotonic() - self._download_wait_since)
        if self._download_bottom_wait == _DownloadBottomWait.STEAM_APP:
            self.download_status_label.setText(
                tr("main.download_wait_steam_app", seconds=elapsed)
            )
        elif self._download_bottom_wait == _DownloadBottomWait.MANIFEST:
            self.download_status_label.setText(
                tr("main.download_fetching_manifest", seconds=elapsed)
            )

    def _on_downloader_log_line(self, line: str) -> None:
        if self._download_integrated_ui and self.downloader.is_running():
            if self._download_bottom_wait == _DownloadBottomWait.STEAM_APP:
                if line_indicates_steam_auth_wait(line):
                    self._download_wait_since = time.monotonic()
                    self._tick_download_wait_label()
                else:
                    self._transition_steam_app_wait_to_manifest()
            elif line_indicates_steam_auth_wait(line):
                self._enter_download_wait_steam_app()
        self._append_log(line)

    def _on_download_auth_submitted(self) -> None:
        if self._download_bottom_wait != _DownloadBottomWait.STEAM_APP:
            self._enter_download_wait_manifest()

    def _append_log(self, line: str) -> None:
        self.log_panel.append(line)

    def _show_error(self, message: str) -> None:
        QMessageBox.critical(self, tr("app.title"), message)
        self._append_log(tr("main.error_log", message=message))