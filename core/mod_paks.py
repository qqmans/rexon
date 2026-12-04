from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from core.db_paths import launcher_data_dir
from core.i18n import tr

MODS_DIR_PARTS = ("ReadyOrNot", "Content", "Paks", "~mods")
GAME_PAKS_PARTS = ("ReadyOrNot", "Content", "Paks")
DISABLED_MODS_DIR_NAME = "_disabled_mods"
LEGACY_DISABLED_DIR_NAME = ".ron_launcher_disabled"
_BASE_PAK_SIZE_GUARD_BYTES = 1024**3
_COMPANION_SUFFIXES = (".sig", ".ucas", ".utoc")

_BASE_PAK_RE = re.compile(
    r"^(?:pakchunk\d+|ReadyOrNot)-Windows(?:NoEditor)?\.pak$",
    re.IGNORECASE,
)


@dataclass(frozen=True, slots=True)
class VersionModPaths:
    version_root: Path
    mods_dir: Path
    disabled_dir: Path


@dataclass(frozen=True, slots=True)
class ModPak:
    id: str
    name: str
    enabled: bool


def version_mod_paths(version_root: Path) -> VersionModPaths:
    root = version_root.resolve()
    return VersionModPaths(
        version_root=root,
        mods_dir=root.joinpath(*MODS_DIR_PARTS),
        disabled_dir=root / DISABLED_MODS_DIR_NAME,
    )


def default_game_paks_dir(version_root: Path) -> Path:
    return version_root.joinpath(*GAME_PAKS_PARTS)


def legacy_appdata_vault_dir() -> Path:
    return launcher_data_dir() / "disabled_paks"


def is_base_game_pak(filename: str) -> bool:
    return _BASE_PAK_RE.match(filename) is not None


def _iter_pak_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(root.rglob("*.pak"), key=lambda path: str(path).casefold())


def _companion_paths(pak_path: Path) -> list[Path]:
    companions: list[Path] = []
    for suffix in _COMPANION_SUFFIXES:
        side = pak_path.with_name(f"{pak_path.stem}{suffix}")
        if side.is_file():
            companions.append(side)
    return companions


def _resolve_game_paks_dir(
    version_root: Path,
    game_paks_dir: Path | None,
) -> Path:
    if game_paks_dir is not None:
        return game_paks_dir
    return default_game_paks_dir(version_root)


def _preserve_in_game_paks(
    path: Path,
    game_paks_dir: Path,
) -> tuple[bool, str | None]:
    if path.parent.resolve() != game_paks_dir.resolve():
        return False, None
    if is_base_game_pak(path.name):
        return True, None
    try:
        size = path.stat().st_size
    except OSError:
        return False, None
    if size > _BASE_PAK_SIZE_GUARD_BYTES:
        return True, "mods.skip_likely_base_pak"
    return False, None


def discover_all_mod_paks(paths: VersionModPaths) -> list[ModPak]:
    by_id: dict[str, ModPak] = {}

    for path in _iter_pak_files(paths.mods_dir):
        if is_base_game_pak(path.name):
            continue
        rel = path.relative_to(paths.mods_dir).as_posix()
        by_id[rel] = ModPak(id=rel, name=path.name, enabled=True)

    for path in _iter_pak_files(paths.disabled_dir):
        if is_base_game_pak(path.name):
            continue
        rel = path.relative_to(paths.disabled_dir).as_posix()
        if rel not in by_id:
            by_id[rel] = ModPak(id=rel, name=path.name, enabled=False)

    return sorted(by_id.values(), key=lambda item: item.name.casefold())


def _dest_for_id(root: Path, mod_id: str) -> Path:
    return root / Path(*mod_id.split("/"))


def _move_pak(source: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        if dest.is_file():
            dest.unlink()
        else:
            shutil.rmtree(dest)
    shutil.move(str(source), str(dest))
    for companion in _companion_paths(source):
        if not companion.is_file():
            continue
        companion_dest = dest.with_name(companion.name)
        if companion_dest.exists():
            companion_dest.unlink()
        shutil.move(str(companion), str(companion_dest))


def _import_tree(source: Path, dest_root: Path, label: str) -> list[str]:
    if not source.is_dir():
        return []
    logs: list[str] = []
    for path in _iter_pak_files(source):
        if is_base_game_pak(path.name):
            continue
        if source == dest_root or dest_root in path.parents:
            continue
        rel = path.name
        if source != dest_root:
            try:
                rel = path.relative_to(source).as_posix()
            except ValueError:
                rel = path.name
        dest = _dest_for_id(dest_root, rel)
        if dest.is_file():
            continue
        _move_pak(path, dest)
        logs.append(
            tr("mods.import_tree_line", label=label, name=path.name, dest=dest_root.name)
        )
    return logs


def _restore_misplaced_base_paks(
    paths: VersionModPaths,
    game_paks_dir: Path | None,
) -> list[str]:
    logs: list[str] = []
    paks_dir = _resolve_game_paks_dir(paths.version_root, game_paks_dir)
    paks_dir.mkdir(parents=True, exist_ok=True)
    if not paths.disabled_dir.is_dir():
        return logs

    for path in paths.disabled_dir.glob("*.pak"):
        restore = is_base_game_pak(path.name)
        if not restore:
            try:
                restore = path.stat().st_size > _BASE_PAK_SIZE_GUARD_BYTES
            except OSError:
                restore = False
        if not restore:
            continue
        dest = paks_dir / path.name
        if dest.is_file():
            continue
        _move_pak(path, dest)
        logs.append(tr("mods.restored_base_pak", name=path.name))
    return logs


def _migrate_sources(
    paths: VersionModPaths,
    game_paks_dir: Path | None,
    *,
    import_appdata_vault: bool,
) -> list[str]:
    logs: list[str] = []
    paths.disabled_dir.mkdir(parents=True, exist_ok=True)

    if import_appdata_vault:
        logs.extend(
            _import_tree(legacy_appdata_vault_dir(), paths.disabled_dir, "AppData")
        )

    if game_paks_dir is not None and game_paks_dir.is_dir():
        legacy = game_paks_dir / LEGACY_DISABLED_DIR_NAME
        logs.extend(_import_tree(legacy, paths.disabled_dir, "Legacy"))

        for path in game_paks_dir.glob("*.pak"):
            preserve, skip_key = _preserve_in_game_paks(path, game_paks_dir)
            if preserve:
                if skip_key is not None:
                    logs.append(tr(skip_key, name=path.name))
                continue
            dest = _dest_for_id(paths.disabled_dir, path.name)
            if not dest.is_file():
                _move_pak(path, dest)
                logs.append(tr("mods.import_from_paks", name=path.name))
    return logs


def sync_enabled_mods(
    paths: VersionModPaths,
    enabled_ids: set[str],
    game_paks_dir: Path | None = None,
    *,
    import_appdata_vault: bool = False,
) -> list[str]:
    paths.mods_dir.mkdir(parents=True, exist_ok=True)
    paths.disabled_dir.mkdir(parents=True, exist_ok=True)

    logs = _restore_misplaced_base_paks(paths, game_paks_dir)
    logs.extend(
        _migrate_sources(
            paths,
            game_paks_dir,
            import_appdata_vault=import_appdata_vault,
        )
    )
    known = discover_all_mod_paks(paths)
    if not known:
        return logs or [tr("mods.sync_no_paks")]

    profile_changes = 0
    for mod in known:
        if is_base_game_pak(mod.name):
            continue
        enabled_path = _dest_for_id(paths.mods_dir, mod.id)
        disabled_path = _dest_for_id(paths.disabled_dir, mod.id)
        want_enabled = mod.id in enabled_ids

        if want_enabled:
            if disabled_path.is_file():
                _move_pak(disabled_path, enabled_path)
                profile_changes += 1
                logs.append(tr("mods.sync_enabled", name=mod.name))
            elif enabled_path.is_file():
                continue
            else:
                logs.append(tr("mods.sync_missing_file", name=mod.name))
        elif enabled_path.is_file():
            _move_pak(enabled_path, disabled_path)
            profile_changes += 1
            logs.append(tr("mods.sync_disabled", name=mod.name))

    active = discover_all_mod_paks(paths)
    enabled_count = sum(1 for item in active if item.enabled)
    logs.append(
        tr(
            "mods.sync_summary",
            version=paths.version_root.name,
            enabled=enabled_count,
            disabled=len(active) - enabled_count,
        )
    )
    if profile_changes == 0:
        logs.append(tr("mods.sync_already_matches"))
    return logs


def open_in_file_manager(path: Path) -> None:
    import os
    import sys

    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606
    elif sys.platform == "darwin":
        import subprocess

        subprocess.run(["open", path], check=False)
    else:
        import subprocess

        subprocess.run(["xdg-open", path], check=False)