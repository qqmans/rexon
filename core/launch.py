from __future__ import annotations

import shlex
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

from core.i18n import tr
from core.render_api import normalize_render_api, render_launch_flag
from core.settings import GAME_EXECUTABLE_NAME
from core.steam_license import READY_OR_NOT_APP_ID, SteamLicenseStatus, find_steam_root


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
        raise FileNotFoundError("Steam не найден на этом компьютере.")
    exe = root / "steam.exe"
    if not exe.is_file():
        raise FileNotFoundError(f"steam.exe не найден: {exe}")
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
        return (
            f"Ready or Not (Steam): {flag} — без окон выбора Steam "
            "(нужен запущенный клиент Steam)."
        )

    message = launch_steam_app(
        steam_root=install_info.steam_root,
        render_api=None,
    )
    return f"{message} — на диске нет установки, выбери DX в Steam."


def launch_game(
    executable: Path,
    render_api: str = "dx12",
    launch_args: str = "",
    enabled_mods: Iterable[str] = (),
) -> None:
    if not executable.is_file():
        raise FileNotFoundError(tr("launch.exe_not_found", path=executable))

    flag = render_launch_flag(normalize_render_api(render_api))
    command = [
        str(executable),
        flag,
        *_extra_command_parts(launch_args, enabled_mods),
    ]
    cwd = str(executable.parent)
    if sys.platform == "win32":
        subprocess.Popen(
            command,
            cwd=cwd,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
        )
        return
    subprocess.Popen(command, cwd=cwd, start_new_session=True)