from __future__ import annotations

import sqlite3
from pathlib import Path

from core.database import db_connection, launcher_db_path
from core.versions import GameVersion


def _row_to_version(row: sqlite3.Row) -> GameVersion:
    return GameVersion(
        name=str(row["name"]),
        date=str(row["date"]),
        depot_id=str(row["depot_id"]),
        manifest_id=str(row["manifest_id"]),
        notes=str(row["notes"]),
    )


def list_hidden_manifest_ids(db_path: Path | None = None) -> set[str]:
    with db_connection(db_path or launcher_db_path()) as conn:
        rows = conn.execute("SELECT manifest_id FROM hidden_versions").fetchall()
    return {str(row["manifest_id"]) for row in rows}


def hide_manifest(manifest_id: str, db_path: Path | None = None) -> None:
    mid = manifest_id.strip()
    if not mid:
        return
    with db_connection(db_path or launcher_db_path()) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO hidden_versions (manifest_id) VALUES (?)",
            (mid,),
        )


def unhide_manifest(manifest_id: str, db_path: Path | None = None) -> None:
    mid = manifest_id.strip()
    if not mid:
        return
    with db_connection(db_path or launcher_db_path()) as conn:
        conn.execute("DELETE FROM hidden_versions WHERE manifest_id = ?", (mid,))


def user_manifest_ids(db_path: Path | None = None) -> set[str]:
    return {version.manifest_id for version in list_user_versions(db_path)}


def list_user_versions(db_path: Path | None = None) -> list[GameVersion]:
    with db_connection(db_path or launcher_db_path()) as conn:
        rows = conn.execute(
            "SELECT name, date, depot_id, manifest_id, notes FROM user_versions "
            "ORDER BY name COLLATE NOCASE"
        ).fetchall()
    return [_row_to_version(row) for row in rows]


def delete_user_version(manifest_id: str, db_path: Path | None = None) -> bool:
    mid = manifest_id.strip()
    if not mid:
        return False
    with db_connection(db_path or launcher_db_path()) as conn:
        cursor = conn.execute(
            "DELETE FROM user_versions WHERE manifest_id = ?",
            (mid,),
        )
        return cursor.rowcount > 0


def upsert_user_version(version: GameVersion, db_path: Path | None = None) -> None:
    insert_user_version(
        name=version.name,
        manifest_id=version.manifest_id,
        release_date=version.date,
        depot_id=version.depot_id,
        notes=version.notes,
        size_bytes=0,
        file_count=0,
        added_at="",
        db_path=db_path,
    )


def insert_user_version(
    *,
    name: str,
    manifest_id: str,
    release_date: str,
    depot_id: str,
    notes: str = "",
    size_bytes: int = 0,
    file_count: int = 0,
    added_at: str = "",
    db_path: Path | None = None,
) -> None:
    with db_connection(db_path or launcher_db_path()) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO user_versions "
            "(name, date, depot_id, manifest_id, notes, size_bytes, file_count, added_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                name.strip(),
                release_date.strip(),
                depot_id.strip(),
                manifest_id.strip(),
                notes,
                max(0, int(size_bytes)),
                max(0, int(file_count)),
                added_at,
            ),
        )


def is_user_version(manifest_id: str, db_path: Path | None = None) -> bool:
    mid = manifest_id.strip()
    if not mid:
        return False
    with db_connection(db_path or launcher_db_path()) as conn:
        row = conn.execute(
            "SELECT 1 FROM user_versions WHERE manifest_id = ? LIMIT 1",
            (mid,),
        ).fetchone()
    return row is not None