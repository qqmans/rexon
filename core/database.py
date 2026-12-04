from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from core.db_paths import launcher_data_dir, launcher_db_path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY NOT NULL,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    version_name TEXT NOT NULL,
    render_api TEXT NOT NULL DEFAULT 'dx12',
    launch_args TEXT NOT NULL DEFAULT '',
    enabled_mods TEXT NOT NULL DEFAULT '[]'
);

CREATE TABLE IF NOT EXISTS hidden_versions (
    manifest_id TEXT PRIMARY KEY NOT NULL
);

CREATE TABLE IF NOT EXISTS user_versions (
    name TEXT PRIMARY KEY NOT NULL,
    date TEXT NOT NULL DEFAULT '',
    depot_id TEXT NOT NULL,
    manifest_id TEXT NOT NULL UNIQUE,
    notes TEXT NOT NULL DEFAULT '',
    size_bytes INTEGER NOT NULL DEFAULT 0,
    file_count INTEGER NOT NULL DEFAULT 0,
    added_at TEXT NOT NULL DEFAULT ''
);
"""


def _migrate_user_versions_columns(conn: sqlite3.Connection) -> None:
    rows = conn.execute("PRAGMA table_info(user_versions)").fetchall()
    columns = {str(row[1]) for row in rows}
    if "size_bytes" not in columns:
        conn.execute(
            "ALTER TABLE user_versions "
            "ADD COLUMN size_bytes INTEGER NOT NULL DEFAULT 0"
        )
    if "file_count" not in columns:
        conn.execute(
            "ALTER TABLE user_versions "
            "ADD COLUMN file_count INTEGER NOT NULL DEFAULT 0"
        )
    if "added_at" not in columns:
        conn.execute(
            "ALTER TABLE user_versions "
            "ADD COLUMN added_at TEXT NOT NULL DEFAULT ''"
        )


def _migrate_schema(conn: sqlite3.Connection) -> None:
    _migrate_user_versions_columns(conn)


def init_database(db_path: Path | None = None) -> Path:
    path = db_path or launcher_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    try:
        conn.executescript(_SCHEMA)
        _migrate_from_qsettings(conn)
        _migrate_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return path


def _settings_count(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT COUNT(*) FROM settings").fetchone()
    return int(row[0]) if row else 0


def _migrate_from_qsettings(conn: sqlite3.Connection) -> None:
    if _settings_count(conn) > 0:
        return
    try:
        from PySide6.QtCore import QSettings
    except ImportError:
        return

    qs = QSettings()
    pairs = {
        "install_root": qs.value("install_root"),
        "steam_username": qs.value("steam_username"),
        "render_api": qs.value("render_api"),
    }
    for key, raw in pairs.items():
        if raw is None:
            continue
        text = str(raw).strip()
        if text:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?)",
                (key, text),
            )


@contextmanager
def db_connection(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    path = db_path or launcher_db_path()
    if not path.parent.is_dir():
        launcher_data_dir().mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def has_setting(conn: sqlite3.Connection, key: str) -> bool:
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?",
        (key,),
    ).fetchone()
    if row is None:
        return False
    return str(row["value"]).strip() != ""


def get_setting(conn: sqlite3.Connection, key: str, default: str = "") -> str:
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?",
        (key,),
    ).fetchone()
    if row is None:
        return default
    return str(row["value"])


def set_setting(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def parse_mods_json(raw: str) -> list[str]:
    try:
        data = json.loads(raw or "[]")
    except json.JSONDecodeError:
        return []
    if not isinstance(data, list):
        return []
    return [str(item) for item in data if str(item).strip()]