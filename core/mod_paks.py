from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from core.db_paths import launcher_data_dir

MODS_DIR_PARTS = ("ReadyOrNot", "Content", "Paks", "~mods")
DISABLED_MODS_DIR_NAME = "_disabled_mods"
LEGACY_DISABLED_DIR_NAME = ".ron_launcher_disabled"
_BASE_PAK_RE = re.compile(r"^pakchunk\d+-Windows\.pak$", re.IGNORECASE)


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


def legacy_appdata_vault_dir() -> Path:
    return launcher_data_dir() / "disabled_paks"


def is_base_game_pak(filename: str) -> bool:
    return _BASE_PAK_RE.match(filename) is not None


def _iter_pak_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    return sorted(root.rglob("*.pak"), key=lambda path: str(path).casefold())


def discover_all_mod_paks(paths: VersionModPaths) -> list[ModPak]:
    by_id: dict[str, ModPak] = {}

    for path in _iter_pak_files(paths.mods_dir):
        rel = path.relative_to(paths.mods_dir).as_posix()
        by_id[rel] = ModPak(id=rel, name=path.name, enabled=True)

    for path in _iter_pak_files(paths.disabled_dir):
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
    sig_src = source.with_suffix(".sig")
    if sig_src.is_file():
        sig_dest = dest.with_suffix(".sig")
        if sig_dest.exists():
            sig_dest.unlink()
        shutil.move(str(sig_src), str(sig_dest))


def _import_tree(source: Path, dest_root: Path, label: str) -> list[str]:
    if not source.is_dir():
        return []
    logs: list[str] = []
    for path in _iter_pak_files(source):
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
        logs.append(f"{label}: {path.name} → {dest_root.name}")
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
            if is_base_game_pak(path.name):
                continue
            dest = _dest_for_id(paths.disabled_dir, path.name)
            if not dest.is_file():
                _move_pak(path, dest)
                logs.append(f"Импорт из Paks: {path.name}")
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

    logs = _migrate_sources(
        paths,
        game_paks_dir,
        import_appdata_vault=import_appdata_vault,
    )
    known = discover_all_mod_paks(paths)
    if not known:
        return logs or ["Моды: нет .pak в ~mods и _disabled_mods."]

    for mod in known:
        enabled_path = _dest_for_id(paths.mods_dir, mod.id)
        disabled_path = _dest_for_id(paths.disabled_dir, mod.id)
        want_enabled = mod.id in enabled_ids

        if want_enabled:
            if disabled_path.is_file():
                _move_pak(disabled_path, enabled_path)
                logs.append(f"Вкл: {mod.name}")
            elif enabled_path.is_file():
                continue
            else:
                logs.append(f"Нет файла: {mod.name}")
        elif enabled_path.is_file():
            _move_pak(enabled_path, disabled_path)
            logs.append(f"Выкл: {mod.name}")

    active = discover_all_mod_paks(paths)
    enabled_count = sum(1 for item in active if item.enabled)
    logs.append(
        f"Моды ({paths.version_root.name}): "
        f"~mods — {enabled_count}, _disabled_mods — {len(active) - enabled_count}."
    )
    if not any(line.startswith("Вкл") or line.startswith("Выкл") for line in logs):
        logs.append("Моды: набор уже совпадает с профилем.")
    return logs


def open_in_file_manager(path: Path) -> None:
    import os
    import sys

    path.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(path)  # noqa: S606
        return
    if sys.platform == "darwin":
        os.system(f'open "{path}"')
        return
    os.system(f'xdg-open "{path}"')