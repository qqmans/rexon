from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from core.paths import app_root


@dataclass(frozen=True, slots=True)
class GameVersion:
    name: str
    date: str
    depot_id: str
    manifest_id: str
    notes: str


def versions_file_path(base_dir: Path | None = None) -> Path:
    root = base_dir or app_root()
    return root / "versions.json"


def load_versions(path: Path | None = None) -> list[GameVersion]:
    file_path = path or versions_file_path()
    if not file_path.is_file():
        raise FileNotFoundError(f"versions file not found: {file_path}")

    with file_path.open(encoding="utf-8") as handle:
        raw = json.load(handle)

    if not isinstance(raw, list):
        raise ValueError("versions.json must contain a JSON array")

    versions: list[GameVersion] = []
    for index, entry in enumerate(raw):
        if not isinstance(entry, dict):
            raise ValueError(f"versions[{index}] must be an object")
        try:
            versions.append(
                GameVersion(
                    name=str(entry["name"]),
                    date=str(entry.get("date", "")),
                    depot_id=str(entry["depot_id"]),
                    manifest_id=str(entry["manifest_id"]),
                    notes=str(entry.get("notes", "")),
                )
            )
        except KeyError as exc:
            raise ValueError(f"versions[{index}] missing field: {exc}") from exc

    return versions


def save_versions(path: Path, versions: list[GameVersion]) -> None:
    payload = [asdict(item) for item in versions]
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )