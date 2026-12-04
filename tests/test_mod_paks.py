from pathlib import Path

from core import mod_paks
from core.mod_paks import (
    VersionModPaths,
    discover_all_mod_paks,
    is_base_game_pak,
    sync_enabled_mods,
    version_mod_paths,
)

def test_is_base_game_pak() -> None:
    assert is_base_game_pak("pakchunk0-Windows.pak")
    assert is_base_game_pak("ReadyOrNot-WindowsNoEditor.pak")
    assert is_base_game_pak("readyornot-windows.pak")
    assert not is_base_game_pak("MyMod_P.pak")


def _paths(root: Path) -> VersionModPaths:
    return version_mod_paths(root)


def _game_paks(root: Path) -> Path:
    return root / "ReadyOrNot" / "Content" / "Paks"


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


def test_import_from_game_paks_moves_mod_only(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    game_paks = _game_paks(tmp_path)
    game_paks.mkdir(parents=True)
    (game_paks / "pakchunk0-Windows.pak").write_bytes(b"x")
    (game_paks / "pakchunk99-Mods_X.pak").write_bytes(b"m")

    sync_enabled_mods(paths, set(), game_paks_dir=game_paks)
    assert (game_paks / "pakchunk0-Windows.pak").is_file()
    assert (paths.disabled_dir / "pakchunk99-Mods_X.pak").is_file()
    assert not (game_paks / "pakchunk99-Mods_X.pak").exists()


def test_readyornot_base_pak_stays_in_paks(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    game_paks = _game_paks(tmp_path)
    game_paks.mkdir(parents=True)
    base = game_paks / "ReadyOrNot-WindowsNoEditor.pak"
    base.write_bytes(b"game")

    sync_enabled_mods(paths, set(), game_paks_dir=game_paks)
    assert base.is_file()
    assert not (paths.disabled_dir / base.name).exists()
    assert discover_all_mod_paks(paths) == []


def test_large_root_pak_skipped_in_paks(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(mod_paks, "_BASE_PAK_SIZE_GUARD_BYTES", 64)
    paths = _paths(tmp_path)
    game_paks = _game_paks(tmp_path)
    game_paks.mkdir(parents=True)
    huge = game_paks / "MysteryHuge.pak"
    huge.write_bytes(b"\0" * 128)

    sync_enabled_mods(paths, set(), game_paks_dir=game_paks)
    assert huge.is_file()
    assert not (paths.disabled_dir / huge.name).exists()


def test_root_mod_pak_moved_to_disabled(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    game_paks = _game_paks(tmp_path)
    game_paks.mkdir(parents=True)
    mod = game_paks / "CoolMod_Custom.pak"
    mod.write_bytes(b"mod")

    sync_enabled_mods(paths, set(), game_paks_dir=game_paks)
    assert not mod.exists()
    assert (paths.disabled_dir / mod.name).is_file()


def test_restore_base_pak_from_disabled(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    game_paks = _game_paks(tmp_path)
    game_paks.mkdir(parents=True)
    paths.disabled_dir.mkdir(parents=True)
    misplaced = paths.disabled_dir / "ReadyOrNot-WindowsNoEditor.pak"
    misplaced.write_bytes(b"game")
    sig = misplaced.with_suffix(".sig")
    sig.write_bytes(b"sig")

    sync_enabled_mods(paths, set(), game_paks_dir=game_paks)
    dest = game_paks / misplaced.name
    assert dest.is_file()
    assert (game_paks / "ReadyOrNot-WindowsNoEditor.sig").is_file()
    assert not misplaced.exists()