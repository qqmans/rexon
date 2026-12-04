from __future__ import annotations

import random
from pathlib import Path

from core.database import db_connection, get_setting, has_setting, init_database, set_setting
from core.i18n import normalize_locale
from core.install_paths import suggested_install_root
from core.os_locale import default_locale_from_windows
from core.db_paths import launcher_db_path
from core.profiles import Profile, create_profile, delete_profile, get_profile, list_profiles, update_profile
from core.version_store import (
    delete_user_version,
    hide_manifest,
    list_hidden_manifest_ids,
    list_user_versions,
    unhide_manifest,
)
from core.versions import GameVersion
from core.render_api import DEFAULT_RENDER_API, RenderApi, normalize_render_api
from core.depot_session import clear_depot_downloader_sessions
from core.ui_state import (
    DEFAULT_SIDEBAR_PAGE,
    VALID_SIDEBAR_PAGES,
    WindowGeometry,
    folder_size_entry_now,
    folder_sizes_to_json,
    parse_folder_sizes,
    parse_window_geometry,
    window_geometry_to_json,
)
from core.app_theme import DEFAULT_THEME, normalize_theme

LOW_FREE_SPACE_BYTES = 25 * 1024**3
GAME_EXECUTABLE_NAME = "ReadyOrNot.exe"


def _read_bool(raw: str | None, *, default: bool) -> bool:
    if raw is None:
        return default
    text = raw.strip().casefold()
    if text in ("1", "true", "yes", "on"):
        return True
    if text in ("0", "false", "no", "off"):
        return False
    return default


class AppSettings:
    def __init__(self, db_path: Path | None = None) -> None:
        self._db_path = init_database(db_path or launcher_db_path())

    def _path(self) -> Path:
        return self._db_path

    def db_path(self) -> Path:
        return self._path()

    def has_install_root(self) -> bool:
        with db_connection(self._path()) as conn:
            return has_setting(conn, "install_root")

    def install_root(self) -> Path:
        with db_connection(self._path()) as conn:
            if has_setting(conn, "install_root"):
                return Path(get_setting(conn, "install_root"))
        return suggested_install_root()

    def set_install_root(self, path: Path) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "install_root", str(path))

    def steam_username(self) -> str:
        with db_connection(self._path()) as conn:
            return get_setting(conn, "steam_username", "")

    def set_steam_username(self, username: str) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "steam_username", username.strip())

    def steam_game_path(self) -> str:
        with db_connection(self._path()) as conn:
            return get_setting(conn, "steam_game_path", "").strip()

    def set_steam_game_path(self, path: str) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "steam_game_path", path.strip())

    def steam_login_id(self) -> int | None:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "steam_login_id", "").strip()
        if not raw:
            return None
        try:
            value = int(raw)
        except ValueError:
            return None
        if value <= 0 or value > 0x7FFFFFFF:
            return None
        return value

    def ensure_steam_login_id(self) -> int:
        existing = self.steam_login_id()
        if existing is not None:
            return existing
        login_id = random.randint(1, 0x7FFFFFFF)
        with db_connection(self._path()) as conn:
            set_setting(conn, "steam_login_id", str(login_id))
        return login_id

    def render_api(self) -> RenderApi:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "render_api", DEFAULT_RENDER_API)
        return normalize_render_api(raw)

    def set_render_api(self, api: str) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "render_api", normalize_render_api(api))

    def theme(self) -> str:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "theme", DEFAULT_THEME)
        return normalize_theme(raw)

    def set_theme(self, theme: str) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "theme", normalize_theme(theme))

    def has_language_setting(self) -> bool:
        with db_connection(self._path()) as conn:
            return has_setting(conn, "language")

    def language(self) -> str:
        with db_connection(self._path()) as conn:
            if has_setting(conn, "language"):
                return normalize_locale(get_setting(conn, "language"))
        return default_locale_from_windows()

    def set_language(self, locale: str) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "language", normalize_locale(locale))

    def mobile_steam_guard(self) -> bool:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "mobile_steam_guard", None)
        return _read_bool(raw, default=True)

    def set_mobile_steam_guard(self, enabled: bool) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "mobile_steam_guard", "1" if enabled else "0")

    def download_console_window(self) -> bool:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "download_console_window", None)
        return _read_bool(raw, default=False)

    def set_download_console_window(self, enabled: bool) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "download_console_window", "1" if enabled else "0")

    def discord_rich_presence(self) -> bool:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "discord_rich_presence", None)
        return _read_bool(raw, default=True)

    def set_discord_rich_presence(self, enabled: bool) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "discord_rich_presence", "1" if enabled else "0")

    def check_updates_on_startup(self) -> bool:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "check_updates_on_startup", None)
        return _read_bool(raw, default=True)

    def set_check_updates_on_startup(self, enabled: bool) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "check_updates_on_startup", "1" if enabled else "0")

    def active_profile_id(self) -> int | None:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "active_profile_id", "")
        text = raw.strip()
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            return None

    def set_active_profile_id(self, profile_id: int | None) -> None:
        with db_connection(self._path()) as conn:
            value = "" if profile_id is None else str(profile_id)
            set_setting(conn, "active_profile_id", value)

    def profiles(self) -> list[Profile]:
        with db_connection(self._path()) as conn:
            return list_profiles(conn)

    def profile(self, profile_id: int) -> Profile | None:
        with db_connection(self._path()) as conn:
            return get_profile(conn, profile_id)

    def add_profile(
        self,
        name: str,
        version_name: str,
        render_api: str,
        launch_args: str = "",
        enabled_mods: list[str] | None = None,
    ) -> Profile:
        with db_connection(self._path()) as conn:
            return create_profile(
                conn,
                name,
                version_name,
                normalize_render_api(render_api),
                launch_args,
                enabled_mods,
            )

    def save_profile(
        self,
        profile_id: int,
        *,
        name: str | None = None,
        version_name: str | None = None,
        render_api: str | None = None,
        launch_args: str | None = None,
        enabled_mods: list[str] | None = None,
    ) -> Profile | None:
        with db_connection(self._path()) as conn:
            api = normalize_render_api(render_api) if render_api is not None else None
            return update_profile(
                conn,
                profile_id,
                name=name,
                version_name=version_name,
                render_api=api,
                launch_args=launch_args,
                enabled_mods=enabled_mods,
            )

    def remove_profile(self, profile_id: int) -> bool:
        with db_connection(self._path()) as conn:
            return delete_profile(conn, profile_id)

    def ui_window_geometry(self) -> WindowGeometry | None:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "ui_window", "")
        return parse_window_geometry(raw)

    def set_ui_window_geometry(self, geometry: WindowGeometry) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "ui_window", window_geometry_to_json(geometry))

    def ui_sidebar_page(self) -> str:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "ui_sidebar_page", DEFAULT_SIDEBAR_PAGE).strip()
        if raw in VALID_SIDEBAR_PAGES:
            return raw
        return DEFAULT_SIDEBAR_PAGE

    def set_ui_sidebar_page(self, page: str) -> None:
        key = page.strip()
        if key not in VALID_SIDEBAR_PAGES:
            return
        with db_connection(self._path()) as conn:
            set_setting(conn, "ui_sidebar_page", key)

    def ui_selected_version(self) -> str:
        with db_connection(self._path()) as conn:
            return get_setting(conn, "ui_selected_version", "").strip()

    def set_ui_selected_version(self, version_name: str) -> None:
        name = version_name.strip()
        if not name:
            return
        with db_connection(self._path()) as conn:
            set_setting(conn, "ui_selected_version", name)

    def ui_log_visible(self) -> bool:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "ui_log_open", None)
        return _read_bool(raw, default=False)

    def set_ui_log_visible(self, visible: bool) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "ui_log_open", "1" if visible else "0")

    def ui_folder_sizes(self) -> dict[str, tuple[int, int]]:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "ui_folder_sizes", "")
        return parse_folder_sizes(raw)

    def remember_ui_folder_size(self, path_key: str, size_bytes: int) -> None:
        key = path_key.strip()
        if not key or size_bytes < 0:
            return
        with db_connection(self._path()) as conn:
            merged = parse_folder_sizes(get_setting(conn, "ui_folder_sizes", ""))
            merged[key] = (size_bytes, folder_size_entry_now(size_bytes)["ts"])
            set_setting(conn, "ui_folder_sizes", folder_sizes_to_json(merged))

    def remove_ui_folder_size(self, path_key: str) -> None:
        key = path_key.strip()
        if not key:
            return
        with db_connection(self._path()) as conn:
            merged = parse_folder_sizes(get_setting(conn, "ui_folder_sizes", ""))
            if key not in merged:
                return
            del merged[key]
            set_setting(conn, "ui_folder_sizes", folder_sizes_to_json(merged))

    def show_hidden_versions(self) -> bool:
        with db_connection(self._path()) as conn:
            raw = get_setting(conn, "show_hidden_versions", None)
        return _read_bool(raw, default=False)

    def set_show_hidden_versions(self, enabled: bool) -> None:
        with db_connection(self._path()) as conn:
            set_setting(conn, "show_hidden_versions", "1" if enabled else "0")

    def hidden_manifest_ids(self) -> set[str]:
        return list_hidden_manifest_ids(self._path())

    def hide_version_manifest(self, manifest_id: str) -> None:
        hide_manifest(manifest_id, self._path())

    def unhide_version_manifest(self, manifest_id: str) -> None:
        unhide_manifest(manifest_id, self._path())

    def user_versions(self) -> list[GameVersion]:
        return list_user_versions(self._path())

    def remove_user_version_record(self, manifest_id: str) -> bool:
        return delete_user_version(manifest_id, self._path())

    def forget_steam_login(self, project_root: Path) -> list[str]:
        removed = clear_depot_downloader_sessions(project_root=project_root)
        with db_connection(self._path()) as conn:
            set_setting(conn, "steam_username", "")
        return removed

    def reset_ui_settings(self) -> None:
        with db_connection(self._path()) as conn:
            for key in (
                "ui_window",
                "ui_sidebar_page",
                "ui_selected_version",
                "ui_log_open",
                "ui_folder_sizes",
            ):
                conn.execute("DELETE FROM settings WHERE key = ?", (key,))