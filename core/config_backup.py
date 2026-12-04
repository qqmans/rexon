from __future__ import annotations

import os
import re
import shutil
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from core.db_paths import launcher_data_dir
from core.i18n import tr

CONFIG_FILE_NAMES = ("Engine.ini", "GameUserSettings.ini")
MAX_BACKUPS = 10
_BACKUP_ID_RE = re.compile(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}$")


@dataclass(frozen=True, slots=True)
class ConfigBackup:
    backup_id: str
    path: Path
    files: tuple[str, ...]


def ready_or_not_config_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise OSError(tr("config.localappdata_missing"))
    return Path(local) / "ReadyOrNot" / "Saved" / "Config" / "Windows"


def backups_root() -> Path:
    return launcher_data_dir() / "backups"


def _read_ini_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _write_ini_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def _new_backup_id() -> str:
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def _parse_backup_time(backup_id: str) -> datetime | None:
    if not _BACKUP_ID_RE.match(backup_id):
        return None
    try:
        return datetime.strptime(backup_id, "%Y-%m-%d_%H-%M-%S")
    except ValueError:
        return None


def list_backups() -> list[ConfigBackup]:
    root = backups_root()
    if not root.is_dir():
        return []

    items: list[ConfigBackup] = []
    for entry in root.iterdir():
        if not entry.is_dir():
            continue
        files = tuple(
            name
            for name in CONFIG_FILE_NAMES
            if (entry / name).is_file()
        )
        if not files:
            continue
        items.append(ConfigBackup(backup_id=entry.name, path=entry, files=files))

    def sort_key(item: ConfigBackup) -> tuple[int, str]:
        parsed = _parse_backup_time(item.backup_id)
        if parsed is not None:
            return (1, parsed.isoformat())
        return (0, item.backup_id)

    items.sort(key=sort_key, reverse=True)
    return items


def create_backup() -> ConfigBackup:
    config_dir = ready_or_not_config_dir()
    if not config_dir.is_dir():
        raise FileNotFoundError(
            tr("config_backup.config_dir_missing", path=config_dir)
        )

    backup_id = _new_backup_id()
    dest = backups_root() / backup_id
    dest.mkdir(parents=True, exist_ok=False)
    copied: list[str] = []

    for name in CONFIG_FILE_NAMES:
        source = config_dir / name
        if not source.is_file():
            continue
        text = _read_ini_text(source)
        _write_ini_text(dest / name, text)
        copied.append(name)

    if not copied:
        shutil.rmtree(dest)
        raise FileNotFoundError(tr("config_backup.no_ini_files"))

    return ConfigBackup(backup_id=backup_id, path=dest, files=tuple(copied))


def restore_backup(backup_id: str) -> list[str]:
    backup_dir = backups_root() / backup_id
    if not backup_dir.is_dir():
        raise FileNotFoundError(
            tr("config_backup.backup_not_found", backup_id=backup_id)
        )

    config_dir = ready_or_not_config_dir()
    config_dir.mkdir(parents=True, exist_ok=True)
    logs: list[str] = []

    for name in CONFIG_FILE_NAMES:
        source = backup_dir / name
        if not source.is_file():
            continue
        text = _read_ini_text(source)
        _write_ini_text(config_dir / name, text)
        logs.append(tr("config_backup.restored_file", name=name))

    if not logs:
        raise FileNotFoundError(
            tr("config_backup.backup_empty", backup_id=backup_id)
        )
    return logs


def prune_backups(keep: int = MAX_BACKUPS) -> list[str]:
    backups = list_backups()
    removed: list[str] = []
    for old in backups[keep:]:
        shutil.rmtree(old.path)
        removed.append(old.backup_id)
    return removed