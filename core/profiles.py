from __future__ import annotations

import json
from dataclasses import dataclass
from sqlite3 import Connection

from core.database import parse_mods_json

STEAM_VERSION_KEY = "__steam__"


@dataclass(frozen=True, slots=True)
class Profile:
    id: int
    name: str
    version_name: str
    render_api: str
    launch_args: str
    enabled_mods: list[str]


def _row_to_profile(row) -> Profile:
    return Profile(
        id=int(row["id"]),
        name=str(row["name"]),
        version_name=str(row["version_name"]),
        render_api=str(row["render_api"]),
        launch_args=str(row["launch_args"] or ""),
        enabled_mods=parse_mods_json(str(row["enabled_mods"] or "[]")),
    )


def list_profiles(conn: Connection) -> list[Profile]:
    rows = conn.execute(
        "SELECT id, name, version_name, render_api, launch_args, enabled_mods "
        "FROM profiles ORDER BY name COLLATE NOCASE"
    ).fetchall()
    return [_row_to_profile(row) for row in rows]


def get_profile(conn: Connection, profile_id: int) -> Profile | None:
    row = conn.execute(
        "SELECT id, name, version_name, render_api, launch_args, enabled_mods "
        "FROM profiles WHERE id = ?",
        (profile_id,),
    ).fetchone()
    return _row_to_profile(row) if row else None


def create_profile(
    conn: Connection,
    name: str,
    version_name: str,
    render_api: str,
    launch_args: str = "",
    enabled_mods: list[str] | None = None,
) -> Profile:
    mods_json = json.dumps(enabled_mods or [], ensure_ascii=False)
    cursor = conn.execute(
        "INSERT INTO profiles (name, version_name, render_api, launch_args, enabled_mods) "
        "VALUES (?, ?, ?, ?, ?)",
        (name.strip(), version_name, render_api, launch_args.strip(), mods_json),
    )
    profile_id = int(cursor.lastrowid)
    profile = get_profile(conn, profile_id)
    assert profile is not None
    return profile


def update_profile(
    conn: Connection,
    profile_id: int,
    *,
    name: str | None = None,
    version_name: str | None = None,
    render_api: str | None = None,
    launch_args: str | None = None,
    enabled_mods: list[str] | None = None,
) -> Profile | None:
    current = get_profile(conn, profile_id)
    if current is None:
        return None

    new_name = name.strip() if name is not None else current.name
    new_version = version_name if version_name is not None else current.version_name
    new_render = render_api if render_api is not None else current.render_api
    new_args = launch_args.strip() if launch_args is not None else current.launch_args
    new_mods = enabled_mods if enabled_mods is not None else current.enabled_mods
    mods_json = json.dumps(new_mods, ensure_ascii=False)

    conn.execute(
        "UPDATE profiles SET name = ?, version_name = ?, render_api = ?, "
        "launch_args = ?, enabled_mods = ? WHERE id = ?",
        (new_name, new_version, new_render, new_args, mods_json, profile_id),
    )
    return get_profile(conn, profile_id)


def delete_profile(conn: Connection, profile_id: int) -> bool:
    cursor = conn.execute("DELETE FROM profiles WHERE id = ?", (profile_id,))
    return cursor.rowcount > 0