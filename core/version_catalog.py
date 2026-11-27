from __future__ import annotations

from pathlib import Path

from core.version_store import list_hidden_manifest_ids, list_user_versions
from core.versions import GameVersion, load_versions


def load_builtin_versions(json_path: Path) -> list[GameVersion]:
    return load_versions(json_path)


def builtin_manifest_ids(builtin: list[GameVersion]) -> set[str]:
    return {v.manifest_id for v in builtin}


def _catalog_sort_key(version: GameVersion) -> tuple[int, str, str]:
    missing_date = 0 if version.date.strip() else 1
    return (missing_date, version.date, version.name)


def merge_versions(
    builtin: list[GameVersion],
    user: list[GameVersion],
) -> list[GameVersion]:
    by_manifest: dict[str, GameVersion] = {v.manifest_id: v for v in builtin}
    for version in user:
        by_manifest[version.manifest_id] = version
    return sorted(by_manifest.values(), key=_catalog_sort_key, reverse=True)


def filter_visible(
    versions: list[GameVersion],
    *,
    hidden_ids: set[str],
    show_hidden: bool,
) -> list[GameVersion]:
    if show_hidden:
        return versions
    return [v for v in versions if v.manifest_id not in hidden_ids]


def load_catalog_versions(
    json_path: Path,
    *,
    db_path: Path | None,
    show_hidden: bool,
) -> tuple[list[GameVersion], list[GameVersion], set[str]]:
    builtin = load_builtin_versions(json_path)
    user = list_user_versions(db_path)
    hidden = list_hidden_manifest_ids(db_path)
    merged = merge_versions(builtin, user)
    visible = filter_visible(merged, hidden_ids=hidden, show_hidden=show_hidden)
    return visible, builtin, hidden


def is_builtin_version(manifest_id: str, builtin: list[GameVersion]) -> bool:
    return manifest_id in builtin_manifest_ids(builtin)