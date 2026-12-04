from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QIcon

from core.paths import asset_path

DISCORD_INVITE_URL = "https://discord.gg/JX9r46VEEq"
GITHUB_REPO_URL = "https://github.com/qqmans/rexon"

_APP_ICON_CANDIDATES = (
    "rexon_logo.ico",
    "rexon_logo_512.png",
    "rexon_logo_icon_1024.png",
)

_LOGO_MARK_CANDIDATES = (
    "rexon_logo_icon_1024.png",
    "rexon_logo_512.png",
    "rexon_logo_transparent.png",
)


def _first_existing(names: tuple[str, ...]) -> Path | None:
    for name in names:
        path = asset_path(name)
        if path.is_file():
            return path
    return None


def app_icon_path() -> Path | None:
    return _first_existing(_APP_ICON_CANDIDATES)


def logo_mark_path() -> Path | None:
    return _first_existing(_LOGO_MARK_CANDIDATES)


def app_window_icon() -> QIcon:
    path = app_icon_path()
    if path is None:
        return QIcon()
    return QIcon(str(path))


def discord_icon_path() -> Path | None:
    path = asset_path("discord_blurple_512.png")
    return path if path.is_file() else None


def github_icon_path() -> Path | None:
    path = asset_path("github_mark_512.png")
    return path if path.is_file() else None