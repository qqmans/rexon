from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

from core.i18n import tr
from core.render_api import normalize_render_api, render_launch_flag
from core.settings import GAME_EXECUTABLE_NAME
from core.steam_license import READY_OR_NOT_APP_ID, SteamLicenseStatus, find_steam_root

_STEAM_APPID_FILENAME = "steam_appid.txt"
_STEAM_APPID_BACKUP_SUFFIX = ".rexon-orig"


def _steam_appid_target_dirs(version_root: Path, executable: Path) -> list[Path]:
    roots: list[Path] = [executable.parent, version_root]
    binaries = version_root / "ReadyOrNot" / "Binaries" / "Win64"
    if binaries.is_dir():
        for shipping in binaries.glob("*-Win64-Shipping.exe"):
            if shipping.is_file():
                roots.append(shipping.parent)
    seen: set[Path] = set()
    unique: list[Path] = []
    for item in roots:
        resolved = item.resolve()
        if resolved in seen:
            continue
        seen.add(resolved)
        unique.append(resolved)
    return unique


def prepare_standalone_steam_env(version_root: Path, executable: Path) -> list[str]:
    expected = READY_OR_NOT_APP_ID.strip()
    logs: list[str] = []
    for directory in _steam_appid_target_dirs(version_root, executable):
        path = directory / _STEAM_APPID_FILENAME
        try:
            if path.is_file():
                existing = path.read_text(encoding="utf-8", errors="replace").strip()
                if existing == expected:
                    logs.append(tr("launch.steam_appid_unchanged", path=path))
                    continue
                backup = path.parent / f"{path.name}{_STEAM_APPID_BACKUP_SUFFIX}"
                if not backup.is_file():
                    shutil.copy2(path, backup)
                    logs.append(
                        tr(
                            "launch.steam_appid_backed_up",
                            path=path,
                            backup=backup,
                        )
                    )
            path.write_text(f"{expected}\n", encoding="utf-8")
            logs.append(tr("launch.steam_appid_written", path=path))
        except OSError as exc:
            logs.append(
                tr("launch.steam_appid_failed", path=path, error=str(exc)),
            )
    return logs


def format_depot_launch_command(
    executable: Path,
    render_api: str,
    launch_args: str = "",
    enabled_mods: Iterable[str] = (),
) -> tuple[list[str], Path]:
    flag = render_launch_flag(normalize_render_api(render_api))
    command = [
        str(executable),
        flag,
        *_extra_command_parts(launch_args, enabled_mods),
    ]
    return command, executable.parent


def find_game_executable(
    version_root: Path,
    exe_name: str = GAME_EXECUTABLE_NAME,
) -> Path | None:
    if not version_root.is_dir():
        return None

    direct = version_root / exe_name
    if direct.is_file():
        return direct

    matches = [p for p in version_root.rglob(exe_name) if p.is_file()]
    if not matches:
        return None
    matches.sort(key=lambda p: (len(p.parts), str(p)))
    return matches[0]


def _steam_executable(steam_root: Path | None) -> Path:
    root = steam_root or find_steam_root()
    if root is None:
        raise FileNotFoundError(tr("launch.steam_not_found"))
    exe = root / "steam.exe"
    if not exe.is_file():
        raise FileNotFoundError(tr("launch.steam_exe_missing", path=exe))
    return exe


def _pop_steam_process(steam_exe: Path, arguments: list[str]) -> None:
    if sys.platform == "win32":
        subprocess.Popen(
            [str(steam_exe), *arguments],
            cwd=str(steam_exe.parent),
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        return
    subprocess.Popen([str(steam_exe), *arguments], cwd=str(steam_exe.parent), start_new_session=True)


def launch_steam_app(
    app_id: str = READY_OR_NOT_APP_ID,
    steam_root: Path | None = None,
    render_api: str | None = None,
) -> str:
    steam_exe = _steam_executable(steam_root)
    if render_api is not None:
        flag = render_launch_flag(normalize_render_api(render_api))
        uri = f"steam://run/{app_id}//{flag}"
        _pop_steam_process(steam_exe, [uri])
        return f"steam://run/{app_id}//{flag}"

    _pop_steam_process(steam_exe, ["-applaunch", str(app_id)])
    return f"steam.exe -applaunch {app_id}"


def _extra_command_parts(
    launch_args: str = "",
    enabled_mods: Iterable[str] = (),
) -> list[str]:
    parts: list[str] = []
    text = launch_args.strip()
    if text:
        parts.extend(shlex.split(text, posix=False))
    for mod in enabled_mods:
        piece = mod.strip()
        if not piece:
            continue
        if piece.startswith("-"):
            parts.extend(shlex.split(piece, posix=False))
        else:
            parts.append(piece)
    return parts


def launch_steam_build(
    install_info: SteamLicenseStatus,
    render_api: str,
    launch_args: str = "",
    enabled_mods: Iterable[str] = (),
) -> str:
    from core.game_detect import resolve_steam_executable

    flag = render_launch_flag(normalize_render_api(render_api))
    exe = resolve_steam_executable(install_info)
    if exe is not None:
        launch_game(exe, render_api, launch_args, enabled_mods)
        return tr("launch.steam_exe_launched", flag=flag)

    message = launch_steam_app(
        steam_root=install_info.steam_root,
        render_api=None,
    )
    return tr("launch.steam_applaunch_no_install", message=message)


def launch_game(
    executable: Path,
    render_api: str = "dx12",
    launch_args: str = "",
    enabled_mods: Iterable[str] = (),
    extra_env: dict[str, str] | None = None,
) -> None:
    if not executable.is_file():
        raise FileNotFoundError(tr("launch.exe_not_found", path=executable))

    command, cwd_path = format_depot_launch_command(
        executable,
        render_api,
        launch_args,
        enabled_mods,
    )
    cwd = str(cwd_path)
    popen_kwargs: dict[str, object] = {"cwd": cwd}
    if extra_env:
        popen_kwargs["env"] = {**os.environ, **extra_env}
    if sys.platform == "win32":
        subprocess.Popen(
            command,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
            **popen_kwargs,
        )
        return
    subprocess.Popen(command, start_new_session=True, **popen_kwargs)