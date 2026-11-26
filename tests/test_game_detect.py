from __future__ import annotations

from pathlib import Path

from core.game_detect import build_launch_targets
from core.steam_license import SteamInstallInfo
from core.versions import GameVersion


def test_build_launch_targets_steam_and_depot(tmp_path: Path) -> None:
    steam_exe = tmp_path / "steam" / "ReadyOrNot.exe"
    steam_exe.parent.mkdir(parents=True)
    steam_exe.write_bytes(b"")
    depot_root = tmp_path / "versions" / "ron-test"
    depot_root.mkdir(parents=True)
    (depot_root / "ReadyOrNot.exe").write_bytes(b"")

    license_status = SteamInstallInfo(
        message="ok",
        steam_game_dir=steam_exe.parent,
        steam_game_exe=steam_exe,
    )
    versions = [
        GameVersion(
            name="ron-test",
            date="2026-01-01",
            depot_id="1",
            manifest_id="2",
            notes="",
        )
    ]
    targets = build_launch_targets(license_status, tmp_path / "versions", versions)
    assert targets[0].kind == "steam"
    assert targets[0].executable == steam_exe
    assert targets[1].kind == "depot"
    assert targets[1].executable is not None