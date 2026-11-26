from pathlib import Path
from unittest.mock import patch

from core.game_detect import LaunchTarget
from core.launch_flow import execute_launch
from core.steam_license import SteamInstallInfo


def test_execute_launch_steam_without_sync() -> None:
    license_ok = SteamInstallInfo(message="ok", steam_game_dir=Path("x"))
    target = LaunchTarget(kind="steam", title="Steam", root=Path("x"), executable=None)
    with patch("core.launch_flow.launch_steam_build", return_value="steam ok") as launch:
        with patch("core.launch_flow.prune_backups", return_value=[]):
            with patch("core.launch_flow.create_backup") as backup:
                backup.return_value.backup_id = "t"
                backup.return_value.files = ["a.ini"]
                result = execute_launch(
                target,
                license_ok,
                sync_mods=False,
                mod_paths=None,
                pak_ids=set(),
                game_paks_dir=None,
                import_appdata_vault=True,
                render_api="dx12",
                launch_args="",
                )
    assert result.ok
    launch.assert_called_once()