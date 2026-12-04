from __future__ import annotations

import shutil
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

from core.i18n import tr
from core.mod_paks import MODS_DIR_PARTS, is_base_game_pak

_ARCHIVE_SUFFIXES = {".zip", ".7z", ".rar"}
_COMPANION_SUFFIXES = (".ucas", ".utoc")


@dataclass(frozen=True, slots=True)
class ModInstallResult:
    installed: tuple[str, ...] = ()
    conflicts: tuple[str, ...] = ()
    error: str | None = None


def _mods_dir(version_dir: Path) -> Path:
    return version_dir.joinpath(*MODS_DIR_PARTS)


def _extract_archive(archive: Path, dest: Path) -> str | None:
    suffix = archive.suffix.casefold()
    if suffix == ".zip":
        try:
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(dest)
        except (OSError, zipfile.BadZipFile) as exc:
            return tr("mods.install_zip_failed", error=str(exc))
        return None

    if suffix == ".7z":
        try:
            import py7zr
        except ImportError:
            return tr("mods.install_need_py7zr")
        try:
            with py7zr.SevenZipFile(archive, mode="r") as archive_file:
                archive_file.extractall(path=dest)
        except Exception as exc:
            return tr("mods.install_7z_failed", error=str(exc))
        return None

    if suffix == ".rar":
        try:
            import rarfile
        except ImportError:
            return tr("mods.install_need_rarfile")
        try:
            with rarfile.RarFile(archive) as rf:
                rf.extractall(dest)
        except rarfile.RarCannotExec:
            return tr("mods.install_need_unrar")
        except rarfile.Error as exc:
            return tr("mods.install_rar_failed", error=str(exc))
        return None

    return tr("mods.install_unsupported_format", suffix=archive.suffix)


def _find_companion(root: Path, stem: str, suffix: str) -> Path | None:
    pattern = f"{stem}{suffix}"
    for path in root.rglob(pattern):
        if path.is_file():
            return path
    return None


def _collect_from_tree(root: Path) -> dict[str, Path]:
    chosen: dict[str, Path] = {}
    for pak in root.rglob("*.pak"):
        if not pak.is_file() or is_base_game_pak(pak.name):
            continue
        chosen[pak.name] = pak
        stem = pak.stem
        for suffix in _COMPANION_SUFFIXES:
            companion = _find_companion(root, stem, suffix)
            if companion is not None:
                chosen[companion.name] = companion
    return chosen


def _collect_single_pak(path: Path) -> dict[str, Path]:
    chosen = {path.name: path}
    parent = path.parent
    for suffix in _COMPANION_SUFFIXES:
        side = parent / f"{path.stem}{suffix}"
        if side.is_file():
            chosen[side.name] = side
    return chosen


def _collect_install_files(source: Path, tree_root: Path | None) -> dict[str, Path]:
    if source.suffix.casefold() == ".pak" and source.is_file():
        return _collect_single_pak(source)
    if tree_root is None:
        return {}
    return _collect_from_tree(tree_root)


def _conflicts(dest_root: Path, names: dict[str, Path], overwrite: frozenset[str]) -> list[str]:
    hits: list[str] = []
    for name in names:
        if name in overwrite:
            continue
        if (dest_root / name).is_file():
            hits.append(name)
    return sorted(hits, key=str.casefold)


def _move_into(dest_root: Path, names: dict[str, Path]) -> list[str]:
    dest_root.mkdir(parents=True, exist_ok=True)
    installed: list[str] = []
    for name in sorted(names, key=str.casefold):
        source = names[name]
        dest = dest_root / name
        if dest.is_file():
            dest.unlink()
        elif dest.exists():
            shutil.rmtree(dest)
        shutil.copy2(source, dest)
        installed.append(name)
    return installed


def install_from_file(
    path: Path,
    version_dir: Path,
    *,
    overwrite_names: frozenset[str] | None = None,
) -> ModInstallResult:
    archive = path.expanduser().resolve()
    if not archive.is_file():
        return ModInstallResult(error=tr("mods.install_file_missing"))

    mods_dir = _mods_dir(version_dir)
    overwrite = overwrite_names or frozenset()
    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    tree_root: Path | None = None

    try:
        if archive.suffix.casefold() == ".pak":
            names = _collect_single_pak(archive)
        elif archive.suffix.casefold() in _ARCHIVE_SUFFIXES:
            temp_dir = tempfile.TemporaryDirectory(prefix="ron-mod-install-")
            tree_root = Path(temp_dir.name)
            error = _extract_archive(archive, tree_root)
            if error:
                return ModInstallResult(error=error)
            names = _collect_from_tree(tree_root)
        else:
            return ModInstallResult(error=tr("mods.install_supported_formats"))

        if not any(name.casefold().endswith(".pak") for name in names):
            return ModInstallResult(error=tr("mods.install_no_paks_in_archive"))

        conflicts = _conflicts(mods_dir, names, overwrite)
        if conflicts:
            return ModInstallResult(conflicts=tuple(conflicts))

        installed = _move_into(mods_dir, names)
        return ModInstallResult(installed=tuple(installed))
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()