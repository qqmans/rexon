from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from core.game_detect import LaunchTarget
from core.i18n import tr, set_locale
from core.launch import launch_game, prepare_standalone_steam_env
from core.launch_flow import execute_launch
from core.steam_license import READY_OR_NOT_APP_ID, SteamInstallInfo


def _depot_tree(tmp_path: Path) -> tuple[Path, Path]:
    version_root = tmp_path / "ron-old"
    win64 = version_root / "ReadyOrNot" / "Binaries" / "Win64"
    win64.mkdir(parents=True)
    executable = win64 / "ReadyOrNot.exe"
    executable.write_bytes(b"exe")
    (win64 / "ReadyOrNot-Win64-Shipping.exe").write_bytes(b"ship")
    return version_root, executable


def test_prepare_standalone_steam_env_writes_all_locations(tmp_path: Path) -> None:
    version_root, executable = _depot_tree(tmp_path)
    (executable.parent / "steam_appid.txt").write_text("840820\n", encoding="utf-8")

    prepare_standalone_steam_env(version_root, executable)

    expected = f"{READY_OR_NOT_APP_ID}\n"
    assert (executable.parent / "steam_appid.txt").read_text(encoding="utf-8") == expected
    assert (version_root / "steam_appid.txt").read_text(encoding="utf-8") == expected
    backup = executable.parent / "steam_appid.txt.rexon-orig"
    assert backup.read_text(encoding="utf-8").strip() == "840820"


def test_prepare_standalone_steam_env_idempotent(tmp_path: Path) -> None:
    set_locale("en")
    version_root, executable = _depot_tree(tmp_path)
    prepare_standalone_steam_env(version_root, executable)
    again = prepare_standalone_steam_env(version_root, executable)
    assert again == [
        tr("launch.steam_appid_unchanged", path=executable.parent / "steam_appid.txt"),
        tr(
            "launch.steam_appid_unchanged",
            path=version_root / "steam_appid.txt",
        ),
    ]


def test_launch_game_passes_extra_env(monkeypatch, tmp_path: Path) -> None:
    _, executable = _depot_tree(tmp_path)
    captured: list[dict] = []

    def fake_popen(*_args, **kwargs):
        captured.append(kwargs)
        return MagicMock()

    monkeypatch.setattr("core.launch.subprocess.Popen", fake_popen)
    extra = {"SteamAppId": READY_OR_NOT_APP_ID, "SteamGameId": READY_OR_NOT_APP_ID}
    launch_game(executable, extra_env=extra)

    assert captured
    env = captured[0]["env"]
    assert env["SteamAppId"] == READY_OR_NOT_APP_ID
    assert env["SteamGameId"] == READY_OR_NOT_APP_ID


def test_execute_launch_steam_skips_depot_env() -> None:
    license_ok = SteamInstallInfo(message="ok", steam_game_dir=Path("x"))
    target = LaunchTarget(kind="steam", title="Steam", root=Path("x"), executable=None)
    with patch("core.launch_flow.prepare_standalone_steam_env") as prep:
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
                        import_appdata_vault=False,
                        render_api="dx12",
                        launch_args="",
                    )
    assert result.ok
    prep.assert_not_called()
    launch.assert_called_once()


def test_execute_launch_depot_prepares_and_launches(tmp_path: Path) -> None:
    version_root, executable = _depot_tree(tmp_path)
    target = LaunchTarget(
        kind="depot",
        title="old",
        root=version_root,
        executable=executable,
    )
    license_ok = SteamInstallInfo(message="ok")
    with patch("core.launch_flow.launch_game") as game:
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
                    import_appdata_vault=False,
                    render_api="dx12",
                    launch_args="",
                )
    assert result.ok
    game.assert_called_once()
    assert game.call_args.kwargs["extra_env"] == {
        "SteamAppId": READY_OR_NOT_APP_ID,
        "SteamGameId": READY_OR_NOT_APP_ID,
    }
    assert (version_root / "steam_appid.txt").is_file()