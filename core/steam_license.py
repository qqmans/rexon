from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path

from core.i18n import tr
from core.settings import GAME_EXECUTABLE_NAME


def _find_game_executable(version_root: Path) -> Path | None:
    if not version_root.is_dir():
        return None
    direct = version_root / GAME_EXECUTABLE_NAME
    if direct.is_file():
        return direct
    matches = [p for p in version_root.rglob(GAME_EXECUTABLE_NAME) if p.is_file()]
    if not matches:
        return None
    matches.sort(key=lambda p: (len(p.parts), str(p)))
    return matches[0]

READY_OR_NOT_APP_ID = "1144200"
APP_MANIFEST_NAME = f"appmanifest_{READY_OR_NOT_APP_ID}.acf"
_READY_NAME_MARKERS = ("ready or not", "readyornot")


@dataclass(frozen=True, slots=True)
class SteamInstallInfo:
    message: str
    steam_root: Path | None = None
    steam_game_dir: Path | None = None
    steam_game_exe: Path | None = None


SteamLicenseStatus = SteamInstallInfo


def _steam_root_from_registry() -> Path | None:
    if sys.platform != "win32":
        return None
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as key:
            steam_path, _ = winreg.QueryValueEx(key, "SteamPath")
        path = Path(str(steam_path))
        return path if path.is_dir() else None
    except OSError:
        return None


def _steam_root_from_home() -> Path | None:
    home = Path.home()
    for path in (home / ".steam" / "steam", home / ".local" / "share" / "Steam"):
        if path.is_dir():
            return path
    return None


def find_steam_root() -> Path | None:
    root = _steam_root_from_registry()
    if root is not None:
        return root
    return _steam_root_from_home()


def _normalize_library_path(raw: str) -> Path:
    text = raw.replace("\\\\", "\\").strip().strip('"')
    return Path(text)


def _library_roots(steam_root: Path) -> list[Path]:
    roots: list[Path] = [steam_root]
    for vdf_path in (
        steam_root / "steamapps" / "libraryfolders.vdf",
        steam_root / "config" / "libraryfolders.vdf",
    ):
        if not vdf_path.is_file():
            continue
        text = vdf_path.read_text(encoding="utf-8", errors="replace")
        for match in re.finditer(r'"path"\s*"([^"]+)"', text, flags=re.I):
            roots.append(_normalize_library_path(match.group(1)))
        for match in re.finditer(r'"\d+"\s*\n\s*"([^"]+)"', text):
            raw = match.group(1)
            if raw and not raw.isdigit():
                roots.append(_normalize_library_path(raw))

    unique: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        try:
            key = str(root.resolve()).lower()
        except OSError:
            key = str(root).lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(root)
    return unique


def _read_vdf_value(text: str, key: str) -> str | None:
    match = re.search(rf'"{re.escape(key)}"\s*"([^"]*)"', text, flags=re.I)
    return match.group(1) if match else None


def _find_app_manifest(library_roots: list[Path]) -> Path | None:
    for root in library_roots:
        manifest = root / "steamapps" / APP_MANIFEST_NAME
        if manifest.is_file():
            return manifest
    return None


def _resolve_steam_install(manifest: Path) -> tuple[Path | None, Path | None]:
    try:
        text = manifest.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, None
    install_dir_name = _read_vdf_value(text, "installdir")
    if not install_dir_name:
        return None, None
    game_dir = manifest.parent / "common" / install_dir_name
    if not game_dir.is_dir():
        return game_dir, None
    exe = _find_game_executable(game_dir)
    return game_dir, exe


def _folder_looks_like_ron(folder: Path) -> bool:
    name = folder.name.casefold().replace(" ", "")
    return any(marker.replace(" ", "") in name for marker in _READY_NAME_MARKERS)


def _scan_steam_libraries_for_exe(steam_root: Path) -> tuple[Path | None, Path | None]:
    for lib in _library_roots(steam_root):
        common = lib / "steamapps" / "common"
        if not common.is_dir():
            continue
        for folder in sorted(common.iterdir()):
            if not folder.is_dir() or not _folder_looks_like_ron(folder):
                continue
            exe = _find_game_executable(folder)
            if exe is not None:
                return folder, exe
    return None, None


def resolve_custom_game_path(raw: str) -> tuple[Path | None, Path | None]:
    text = raw.strip()
    if not text:
        return None, None
    path = Path(text)
    if path.is_file():
        if path.name.casefold() == GAME_EXECUTABLE_NAME.casefold():
            return path.parent, path
        return path.parent, None
    if path.is_dir():
        exe = _find_game_executable(path)
        return path, exe
    return None, None


def detect_steam_game(custom_game_path: str = "") -> SteamInstallInfo:
    game_dir, game_exe = resolve_custom_game_path(custom_game_path)
    if game_exe is not None:
        return SteamInstallInfo(
            message=tr("game.custom_path_ok", path=game_dir),
            steam_game_dir=game_dir,
            steam_game_exe=game_exe,
        )
    if custom_game_path.strip():
        return SteamInstallInfo(
            message=tr("game.custom_path_invalid"),
            steam_game_dir=game_dir,
        )

    steam_root = find_steam_root()
    if steam_root is None:
        return SteamInstallInfo(message=tr("license.steam_missing"))

    libraries = _library_roots(steam_root)
    manifest = _find_app_manifest(libraries)
    if manifest is not None:
        manifest_dir, manifest_exe = _resolve_steam_install(manifest)
        if manifest_exe is not None:
            return SteamInstallInfo(
                message=tr("game.steam_manifest_found", exe=manifest_exe),
                steam_root=steam_root,
                steam_game_dir=manifest_dir,
                steam_game_exe=manifest_exe,
            )
        if manifest_dir is not None and manifest_dir.is_dir():
            return SteamInstallInfo(
                message=tr("license.installed_no_exe", dir=manifest_dir),
                steam_root=steam_root,
                steam_game_dir=manifest_dir,
            )

    scan_dir, scan_exe = _scan_steam_libraries_for_exe(steam_root)
    if scan_exe is not None:
        return SteamInstallInfo(
            message=tr("game.steam_common_found", exe=scan_exe),
            steam_root=steam_root,
            steam_game_dir=scan_dir,
            steam_game_exe=scan_exe,
        )

    return SteamInstallInfo(
        message=tr("game.steam_not_found_in_libraries"),
        steam_root=steam_root,
    )


def check_ready_or_not_license(custom_game_path: str = "") -> SteamInstallInfo:
    return detect_steam_game(custom_game_path)