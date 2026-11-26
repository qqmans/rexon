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
"""


def init_database(db_path: Path | None = None) -> Path:
    path = db_path or launcher_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as conn:
        conn.executescript(_SCHEMA)
        _migrate_from_qsettings(conn)
        conn.commit()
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