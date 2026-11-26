from pathlib import Path

from core.mod_paks import (
    VersionModPaths,
    discover_all_mod_paks,
    is_base_game_pak,
    sync_enabled_mods,
    version_mod_paths,
)


def test_is_base_game_pak() -> None:
    assert is_base_game_pak("pakchunk0-Windows.pak")
    assert not is_base_game_pak("MyMod_P.pak")


def _paths(root: Path) -> VersionModPaths:
    return version_mod_paths(root)


def test_discover_and_sync(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    paths.mods_dir.mkdir(parents=True)
    (paths.mods_dir / "ModA.pak").write_bytes(b"a")
    (paths.mods_dir / "ModB.pak").write_bytes(b"b")

    mods = discover_all_mod_paks(paths)
    assert len(mods) == 2

    sync_enabled_mods(paths, {mods[0].id})
    after = discover_all_mod_paks(paths)
    assert sum(1 for m in after if m.enabled) == 1
    assert (paths.disabled_dir / "ModB.pak").is_file()


def test_vanilla_moves_to_disabled(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    paths.mods_dir.mkdir(parents=True)
    (paths.mods_dir / "ModA.pak").write_bytes(b"a")

    sync_enabled_mods(paths, set())
    assert not list(paths.mods_dir.glob("*.pak"))
    assert (paths.disabled_dir / "ModA.pak").is_file()


def test_import_from_game_paks(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    game_paks = tmp_path / "ReadyOrNot" / "Content" / "Paks"
    game_paks.mkdir(parents=True)
    (game_paks / "pakchunk0-Windows.pak").write_bytes(b"x")
    (game_paks / "pakchunk99-Mods_X.pak").write_bytes(b"m")

    sync_enabled_mods(paths, set(), game_paks_dir=game_paks)
    assert (paths.disabled_dir / "pakchunk99-Mods_X.pak").is_file()
    assert (game_paks / "pakchunk99-Mods_X.pak").exists() is False