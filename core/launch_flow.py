from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from core.config_backup import MAX_BACKUPS, create_backup, prune_backups
from core.game_process import is_ready_or_not_running
from core.game_detect import LaunchTarget
from core.i18n import tr
from core.launch import (
    format_depot_launch_command,
    launch_game,
    launch_steam_build,
    prepare_standalone_steam_env,
)
from core.steam_license import READY_OR_NOT_APP_ID
from core.mod_paks import VersionModPaths, sync_enabled_mods
from core.steam_license import SteamLicenseStatus


@dataclass(frozen=True, slots=True)
class LaunchFlowResult:
    ok: bool
    log_lines: tuple[str, ...] = ()
    user_message: str | None = None
    game_still_running: bool = False
    missing_executable: bool = False


def _backup_logs() -> tuple[bool, tuple[str, ...]]:
    logs: list[str] = []
    try:
        backup = create_backup()
    except (FileNotFoundError, OSError) as exc:
        logs.append(tr("launch.backup_failed", error=str(exc)))
        return False, tuple(logs)
    for removed in prune_backups(MAX_BACKUPS):
        logs.append(tr("launch.backup_removed", backup_id=removed))
    logs.append(
        tr(
            "launch.backup_ok",
            backup_id=backup.backup_id,
            files=", ".join(backup.files),
        )
    )
    return True, tuple(logs)


def execute_launch(
    target: LaunchTarget,
    install_info: SteamLicenseStatus,
    *,
    sync_mods: bool,
    mod_paths: VersionModPaths | None,
    pak_ids: set[str],
    game_paks_dir: Path | None,
    import_appdata_vault: bool,
    render_api: str,
    launch_args: str,
) -> LaunchFlowResult:
    logs: list[str] = []
    ok, backup_lines = _backup_logs()
    logs.extend(backup_lines)

    if sync_mods and is_ready_or_not_running():
        return LaunchFlowResult(
            ok=False,
            log_lines=tuple(logs),
            game_still_running=True,
        )

    if sync_mods:
        if mod_paths is None:
            return LaunchFlowResult(
                ok=False,
                log_lines=tuple(logs),
                user_message=tr("launch.mods_path_missing"),
            )
        logs.append(
            tr("launch.mods_for_target", title=target.title, path=mod_paths.mods_dir)
        )
        logs.extend(
            sync_enabled_mods(
                mod_paths,
                pak_ids,
                game_paks_dir,
                import_appdata_vault=import_appdata_vault,
            )
        )

    try:
        if target.kind == "steam":
            message = launch_steam_build(
                install_info,
                render_api,
                launch_args=launch_args,
            )
            logs.append(message)
            return LaunchFlowResult(ok=True, log_lines=tuple(logs))

        if target.executable is None:
            return LaunchFlowResult(
                ok=False,
                log_lines=tuple(logs),
                missing_executable=True,
            )

        logs.extend(prepare_standalone_steam_env(target.root, target.executable))
        command, cwd = format_depot_launch_command(
            target.executable,
            render_api,
            launch_args=launch_args,
        )
        logs.append(
            tr(
                "launch.command_line",
                command=" ".join(command),
                cwd=cwd,
            )
        )
        extra_env = {
            "SteamAppId": READY_OR_NOT_APP_ID,
            "SteamGameId": READY_OR_NOT_APP_ID,
        }
        launch_game(
            target.executable,
            render_api=render_api,
            launch_args=launch_args,
            extra_env=extra_env,
        )
        logs.append(tr("launch.started_exe", exe=target.executable))
        return LaunchFlowResult(ok=True, log_lines=tuple(logs))
    except OSError as exc:
        return LaunchFlowResult(
            ok=False,
            log_lines=tuple(logs),
            user_message=str(exc),
        )