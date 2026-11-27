from __future__ import annotations

from pathlib import Path

import pytest

from core.database import init_database
from core.version_catalog import (
    filter_visible,
    is_builtin_version,
    load_builtin_versions,
    load_catalog_versions,
    merge_versions,
)
from core.version_removal import (
    RemoveScope,
    remove_version_from_catalog,
    version_folder_for_removal,
)
from core.version_store import (
    delete_user_version,
    hide_manifest,
    is_user_version,
    list_hidden_manifest_ids,
    list_user_versions,
    upsert_user_version,
)
from core.versions import GameVersion


def _sample_version(name: str = "custom", manifest_id: str = "123") -> GameVersion:
    return GameVersion(
        name=name,
        date="2024-01-01",
        depot_id="100",
        manifest_id=manifest_id,
        notes="",
    )


def test_hide_builtin_only_in_sqlite(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    versions_json = tmp_path / "versions.json"
    versions_json.write_text(
        '[{"name":"builtin","date":"d","depot_id":"1","manifest_id":"m1","notes":""}]',
        encoding="utf-8",
    )
    builtin = load_builtin_versions(versions_json)
    assert len(builtin) == 1

    hide_manifest("m1", db)
    assert "m1" in list_hidden_manifest_ids(db)
    assert load_builtin_versions(versions_json)[0].manifest_id == "m1"

    visible, _, hidden = load_catalog_versions(
        versions_json, db_path=db, show_hidden=False
    )
    assert visible == []
    assert hidden == {"m1"}


def test_delete_user_version_from_sqlite(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    version = _sample_version()
    upsert_user_version(version, db)
    assert is_user_version(version.manifest_id, db)

    assert delete_user_version(version.manifest_id, db)
    assert not is_user_version(version.manifest_id, db)
    assert list_user_versions(db) == []


def test_remove_catalog_hides_builtin_hides_user_deletes(
    tmp_path: Path,
) -> None:
    db = init_database(tmp_path / "launcher.db")
    install_root = tmp_path / "install"
    install_root.mkdir()
    user = _sample_version(name="u1", manifest_id="user-m")
    upsert_user_version(user, db)
    builtin = [_sample_version(name="b1", manifest_id="builtin-m")]

    hidden_result = remove_version_from_catalog(
        builtin[0],
        builtin=builtin,
        scope=RemoveScope.LIST_ONLY,
        install_root=install_root,
        db_path=db,
    )
    assert hidden_result.ok
    assert is_builtin_version("builtin-m", builtin)
    assert "builtin-m" in list_hidden_manifest_ids(db)

    delete_result = remove_version_from_catalog(
        user,
        builtin=builtin,
        scope=RemoveScope.LIST_ONLY,
        install_root=install_root,
        db_path=db,
    )
    assert delete_result.ok
    assert not is_user_version("user-m", db)


def test_remove_files_only_leaves_catalog_unchanged(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    install_root = tmp_path / "install"
    install_root.mkdir()
    user = _sample_version(name="missing", manifest_id="user-m")
    upsert_user_version(user, db)
    builtin = [_sample_version(name="missing-b", manifest_id="builtin-m")]

    user_result = remove_version_from_catalog(
        user,
        builtin=builtin,
        scope=RemoveScope.LIST_AND_FILES,
        install_root=install_root,
        db_path=db,
    )
    assert user_result.ok
    assert user_result.message_key == "remove.no_files_on_disk"
    assert is_user_version("user-m", db)

    builtin_result = remove_version_from_catalog(
        builtin[0],
        builtin=builtin,
        scope=RemoveScope.LIST_AND_FILES,
        install_root=install_root,
        db_path=db,
    )
    assert builtin_result.ok
    assert builtin_result.message_key == "remove.no_files_on_disk"
    assert "builtin-m" not in list_hidden_manifest_ids(db)


def test_remove_files_only_deletes_folder_keeps_builtin(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    install_root = tmp_path / "install"
    install_root.mkdir()
    version = _sample_version(name="on-disk", manifest_id="builtin-m")
    folder = install_root / version.name
    folder.mkdir()
    (folder / "stub.txt").write_text("x", encoding="utf-8")
    builtin = [version]

    result = remove_version_from_catalog(
        version,
        builtin=builtin,
        scope=RemoveScope.LIST_AND_FILES,
        install_root=install_root,
        db_path=db,
    )
    assert result.ok
    assert result.message_key == "remove.deleted_files_ok"
    assert not folder.exists()
    assert "builtin-m" not in list_hidden_manifest_ids(db)


def test_version_folder_for_removal_inside_install_root(tmp_path: Path) -> None:
    install = tmp_path / "versions"
    install.mkdir()
    folder = version_folder_for_removal(install, "ron-build")
    assert folder == install / "ron-build"


def test_version_folder_for_removal_rejects_install_root(tmp_path: Path) -> None:
    install = tmp_path / "versions"
    install.mkdir()
    with pytest.raises(ValueError, match="install root"):
        version_folder_for_removal(install, ".")


def test_version_folder_for_removal_rejects_outside(tmp_path: Path) -> None:
    install = tmp_path / "versions"
    install.mkdir()
    with pytest.raises(ValueError, match="inside"):
        version_folder_for_removal(install, "../../outside")


def test_merge_versions_newest_date_first() -> None:
    older = GameVersion(
        name="ron-2025-01-01",
        date="2025-01-01",
        depot_id="1144201",
        manifest_id="1",
        notes="",
    )
    newer = GameVersion(
        name="ron-2026-12-31",
        date="2026-12-31",
        depot_id="1144201",
        manifest_id="2",
        notes="",
    )
    merged = merge_versions([older, newer], [])
    assert [v.manifest_id for v in merged] == ["2", "1"]


def test_filter_visible_respects_hidden_ids() -> None:
    versions = [
        _sample_version(name="a", manifest_id="1"),
        _sample_version(name="b", manifest_id="2"),
    ]
    hidden = {"2"}
    visible = filter_visible(versions, hidden_ids=hidden, show_hidden=False)
    assert [v.manifest_id for v in visible] == ["1"]
    assert [v.manifest_id for v in filter_visible(versions, hidden_ids=hidden, show_hidden=True)] == [
        "1",
        "2",
    ]