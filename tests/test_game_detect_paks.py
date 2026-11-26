from pathlib import Path

from core.game_detect import LaunchTarget, resolve_paks_dir, resolve_version_mod_paths


def test_resolve_paks_dir_from_exe(tmp_path: Path) -> None:
    game = tmp_path / "Ready Or Not"
    paks = game / "ReadyOrNot" / "Content" / "Paks"
    paks.mkdir(parents=True)
    exe = game / "ReadyOrNot.exe"
    exe.write_bytes(b"")

    target = LaunchTarget(
        kind="steam",
        title="steam",
        root=game,
        executable=exe,
    )
    assert resolve_paks_dir(target) == paks
    mod_paths = resolve_version_mod_paths(target)
    assert mod_paths.mods_dir == paks / "~mods"
    assert mod_paths.disabled_dir == game / "_disabled_mods"