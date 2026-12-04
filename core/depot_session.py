from __future__ import annotations

import os
import shutil
from pathlib import Path

from core.depot_bootstrap import depot_install_dir

_ACCOUNT_CONFIG_NAME = "account.config"


def _remove_isolated_depot_account_configs(local_app_data: Path) -> list[str]:
    """DepotDownloader (SteamRE) stores tokens in account.config via GetUserStoreForAssembly().

    On disk the path is usually hash/Url.* folders without the text DepotDownloader.
    """
    removed: list[str] = []
    isolated_root = local_app_data / "IsolatedStorage"
    if not isolated_root.is_dir():
        return removed
    for config_path in isolated_root.rglob(_ACCOUNT_CONFIG_NAME):
        if not config_path.is_file():
            continue
        if config_path.name.casefold() != _ACCOUNT_CONFIG_NAME:
            continue
        path_text = str(config_path).casefold()
        belongs = "depotdownloader" in path_text
        if not belongs:
            try:
                content = config_path.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                content = ""
            belongs = any(
                marker in content
                for marker in ("LoginTokens", "SentryData", "ContentServerPenalty")
            )
        if not belongs:
            continue
        try:
            config_path.unlink()
        except OSError:
            continue
        removed.append(str(config_path.resolve()))
    return removed


def _remove_legacy_depot_dirs(*, project_root: Path) -> list[str]:
    _ = project_root
    removed: list[str] = []
    local = os.environ.get("LOCALAPPDATA", "").strip()
    roaming = os.environ.get("APPDATA", "").strip()
    candidates = [
        Path(local) / "DepotDownloader" if local else None,
        Path(local) / "org.SteamRE.DepotDownloader" if local else None,
        Path(roaming) / "DepotDownloader" if roaming else None,
        Path.home() / ".DepotDownloader",
        depot_install_dir() / ".DepotDownloader",
    ]
    for path in candidates:
        if path is None or not path.exists():
            continue
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        else:
            try:
                path.unlink()
            except OSError:
                continue
        removed.append(str(path.resolve()))
    return removed


def clear_depot_downloader_sessions(*, project_root: Path) -> list[str]:
    removed: list[str] = []
    local = os.environ.get("LOCALAPPDATA", "").strip()
    if local:
        removed.extend(_remove_isolated_depot_account_configs(Path(local)))
    removed.extend(_remove_legacy_depot_dirs(project_root=project_root))
    return removed