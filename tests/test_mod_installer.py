import zipfile
from pathlib import Path

from core.mod_installer import install_from_file
from core.mod_paks import MODS_DIR_PARTS


def _mods_dir(root: Path) -> Path:
    return root.joinpath(*MODS_DIR_PARTS)


def test_install_from_zip(tmp_path: Path) -> None:
    archive = tmp_path / "mod.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("nested/ModA.pak", b"a")
        zf.writestr("nested/ModA.ucas", b"b")
        zf.writestr("readme.txt", b"ignore")

    result = install_from_file(archive, tmp_path)
    assert result.error is None
    assert not result.conflicts
    assert "ModA.pak" in result.installed
    assert "ModA.ucas" in result.installed
    assert (_mods_dir(tmp_path) / "ModA.pak").is_file()


def test_install_reports_conflicts(tmp_path: Path) -> None:
    mods = _mods_dir(tmp_path)
    mods.mkdir(parents=True)
    (mods / "ModA.pak").write_bytes(b"old")

    archive = tmp_path / "mod.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("ModA.pak", b"new")

    result = install_from_file(archive, tmp_path)
    assert result.conflicts == ("ModA.pak",)
    assert not result.installed
    assert (mods / "ModA.pak").read_bytes() == b"old"

    ok = install_from_file(archive, tmp_path, overwrite_names=frozenset({"ModA.pak"}))
    assert ok.installed == ("ModA.pak",)
    assert (mods / "ModA.pak").read_bytes() == b"new"


def test_install_single_pak(tmp_path: Path) -> None:
    pak = tmp_path / "Solo.pak"
    pak.write_bytes(b"x")
    result = install_from_file(pak, tmp_path)
    assert result.installed == ("Solo.pak",)
    assert (_mods_dir(tmp_path) / "Solo.pak").is_file()


def test_zip_without_pak_errors(tmp_path: Path) -> None:
    archive = tmp_path / "empty.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("readme.txt", b"hi")
    result = install_from_file(archive, tmp_path)
    assert result.error
    assert "нет .pak" in result.error.casefold() or ".pak" in result.error