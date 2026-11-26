from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from core.i18n import tr
from core.installs import (
    format_bytes,
    is_version_installed,
    version_directory,
)
from core.launch import find_game_executable
from core.mod_paks import VersionModPaths, version_mod_paths
from core.steam_license import (
    READY_OR_NOT_APP_ID,
    SteamInstallInfo,
    _scan_steam_libraries_for_exe,
    find_steam_root,
)
from core.versions import GameVersion

LaunchKind = Literal["steam", "depot"]

PAKS_UNDER_GAME = ("ReadyOrNot", "Content", "Paks")

SteamLicenseStatus = SteamInstallInfo


@dataclass(frozen=True, slots=True)
class LaunchTarget:
    kind: LaunchKind
    title: str
    root: Path
    executable: Path | None
    version: GameVersion | None = None
    installed: bool = False


def resolve_version_mod_paths(target: LaunchTarget) -> VersionModPaths:
    return version_mod_paths(target.root)


def resolve_paks_dir(
    target: LaunchTarget,
    override: Path | None = None,
) -> Path | None:
    if override is not None:
        path = Path(override)
        if path.is_dir():
            return path

    roots: list[Path] = []
    if target.executable is not None:
        roots.append(target.executable.parent)
    if target.root not in roots:
        roots.append(target.root)

    for root in roots:
        direct = root.joinpath(*PAKS_UNDER_GAME)
        if direct.is_dir():
            return direct

    if target.executable is not None:
        for parent in target.executable.parents:
            candidate = parent / "Content" / "Paks"
            if candidate.is_dir():
                return candidate
    return None


def resolve_steam_executable(install_info: SteamInstallInfo) -> Path | None:
    if install_info.steam_game_exe is not None:
        return install_info.steam_game_exe
    if install_info.steam_root is not None:
        _folder, exe = _scan_steam_libraries_for_exe(install_info.steam_root)
        if exe is not None:
            return exe
    root = find_steam_root()
    if root is not None:
        _folder, exe = _scan_steam_libraries_for_exe(root)
        return exe
    return None


def build_launch_targets(
    install_info: SteamInstallInfo,
    install_root: Path,
    versions: list[GameVersion],
) -> list[LaunchTarget]:
    targets: list[LaunchTarget] = []

    steam_exe = resolve_steam_executable(install_info)
    steam_dir = (
        install_info.steam_game_dir
        or (steam_exe.parent if steam_exe else None)
        or Path(".")
    )
    targets.append(
        LaunchTarget(
            kind="steam",
            title=tr("game.steam_main_title"),
            root=steam_dir,
            executable=steam_exe,
            version=None,
            installed=steam_exe is not None or steam_dir.is_dir(),
        )
    )

    for version in versions:
        folder = version_directory(install_root, version.name)
        installed = is_version_installed(install_root, version.name)
        exe = find_game_executable(folder) if installed else None
        targets.append(
            LaunchTarget(
                kind="depot",
                title=version.name,
                root=folder,
                executable=exe,
                version=version,
                installed=installed,
            )
        )

    return targets


def summarize_game_presence(
    install_info: SteamInstallInfo,
    targets: list[LaunchTarget],
) -> str:
    parts: list[str] = []
    steam = next((t for t in targets if t.kind == "steam"), None)
    if steam is not None:
        if steam.executable is not None:
            parts.append(tr("game.steam_found", exe=steam.executable))
        elif steam.installed:
            parts.append(tr("game.steam_folder_no_exe"))
    depot_ready = [
        t for t in targets if t.kind == "depot" and t.executable is not None
    ]
    if depot_ready:
        parts.append(tr("game.depot_with_exe", count=len(depot_ready)))
    depot_folders = [t for t in targets if t.kind == "depot" and t.installed]
    if depot_folders and not depot_ready:
        parts.append(tr("game.depot_folder_no_exe", count=len(depot_folders)))
    if not parts:
        return install_info.message or tr("game.not_found")
    return " · ".join(parts)


def format_target_notes(
    target: LaunchTarget,
    *,
    size_bytes: int | None = None,
) -> str:
    lines = [f"Тип: {'Steam (основная)' if target.kind == 'steam' else 'Depot-версия'}"]
    lines.append(f"Папка: {target.root}")
    if target.kind == "steam":
        if target.executable is not None:
            lines.append(
                "Запуск: exe из Steam-библиотеки + один флаг -dx11/-dx12 "
                "(без диалогов Steam; клиент Steam должен быть открыт)."
            )
            lines.append(f"Файлы: {target.executable}")
        else:
            lines.append(f"Запуск: steam -applaunch {READY_OR_NOT_APP_ID} (игра не установлена).")
    elif target.executable is not None:
        lines.append(f"Запуск: {target.executable}")
        lines.append("Старт напрямую (depot-версия).")
    elif target.installed:
        lines.append("Папка есть, ReadyOrNot.exe не найден.")
    else:
        lines.append("Не установлено.")
    if target.version is not None:
        lines.append(tr("game.manifest_line", manifest_id=target.version.manifest_id))
        if target.version.notes:
            lines.append(target.version.notes)
        if target.installed:
            if size_bytes is not None:
                lines.append(f"Размер: {format_bytes(size_bytes)}")
            else:
                lines.append("Размер: вычисляется…")
    return "\n".join(lines)