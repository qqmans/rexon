from __future__ import annotations

from pathlib import Path

from core.database import init_database, db_connection
from core.manifest_probe import (
    UserVersionAddRequest,
    analyze_manifest_probe_output,
    build_manifest_probe_args,
    is_duplicate_manifest_id,
    normalize_manifest_id,
    parse_manifest_dump_text,
    save_user_added_version,
)
from core.version_store import list_user_versions


def test_normalize_manifest_id_digits_only() -> None:
    assert normalize_manifest_id("4023769974246946252") == "4023769974246946252"
    assert normalize_manifest_id(" abc ") is None
    assert normalize_manifest_id("12a34") is None


def test_parse_manifest_dump_text() -> None:
    sample = """
Content Manifest for Depot 1144201

Manifest ID / date     : 1 / 01.01.2020 00:00:00
Total number of files  : 42
Total number of chunks : 100
Total bytes on disk    : 123456789
Total bytes compressed : 90000000
"""
    stats = parse_manifest_dump_text(sample)
    assert stats is not None
    assert stats.file_count == 42
    assert stats.size_bytes == 123456789


def test_analyze_manifest_probe_output_reads_dump_file(tmp_path: Path) -> None:
    manifest_id = "999888777"
    dump = tmp_path / f"manifest_1144201_{manifest_id}.txt"
    dump.write_text(
        "Total number of files  : 3\nTotal bytes on disk    : 500\n",
        encoding="utf-8",
    )
    result = analyze_manifest_probe_output(
        exit_code=0,
        lines=[],
        work_dir=tmp_path,
        manifest_id=manifest_id,
    )
    assert result.ok
    assert result.stats is not None
    assert result.stats.file_count == 3
    assert result.stats.size_bytes == 500


def test_analyze_manifest_probe_login_failure() -> None:
    result = analyze_manifest_probe_output(
        exit_code=1,
        lines=["Password:"],
        work_dir=Path("."),
        manifest_id="123",
    )
    assert not result.ok
    assert result.message_key == "add_version.check_failed_login"


def test_is_duplicate_manifest_id(tmp_path: Path) -> None:
    versions_json = tmp_path / "versions.json"
    versions_json.write_text(
        '[{"name":"b","date":"","depot_id":"1144201","manifest_id":"111","notes":""}]',
        encoding="utf-8",
    )
    db = init_database(tmp_path / "launcher.db")
    assert is_duplicate_manifest_id("111", versions_json=versions_json, db_path=db)
    assert not is_duplicate_manifest_id("222", versions_json=versions_json, db_path=db)

    save_user_added_version(
        UserVersionAddRequest(
            manifest_id="222",
            name="custom",
            release_date="2024-06-01",
            size_bytes=10,
            file_count=1,
        ),
        db_path=db,
    )
    assert is_duplicate_manifest_id("222", versions_json=versions_json, db_path=db)


def test_save_user_added_version_sqlite(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    save_user_added_version(
        UserVersionAddRequest(
            manifest_id="333444",
            name="my-build",
            release_date="2025-01-15",
            size_bytes=2048,
            file_count=9,
        ),
        db_path=db,
    )
    versions = list_user_versions(db)
    assert len(versions) == 1
    assert versions[0].manifest_id == "333444"
    assert versions[0].name == "my-build"
    with db_connection(db) as conn:
        row = conn.execute(
            "SELECT size_bytes, file_count, added_at FROM user_versions WHERE manifest_id = ?",
            ("333444",),
        ).fetchone()
    assert row is not None
    assert int(row["size_bytes"]) == 2048
    assert int(row["file_count"]) == 9
    assert str(row["added_at"])


def test_build_manifest_probe_args() -> None:
    args = build_manifest_probe_args("123", "user", Path("C:/temp"))
    assert "-manifest-only" in args
    assert "-remember-password" in args
    assert "-password" not in args