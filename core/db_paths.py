from __future__ import annotations

import os
from pathlib import Path


def launcher_data_dir() -> Path:
    override = os.environ.get("RON_LAUNCHER_DATA")
    if override:
        return Path(override)
    appdata = os.environ.get("APPDATA")
    if not appdata:
        raise OSError("APPDATA is not set")
    return Path(appdata) / "RoNLauncher"


def launcher_db_path() -> Path:
    override = os.environ.get("RON_LAUNCHER_DB")
    if override:
        return Path(override)
    return launcher_data_dir() / "launcher.db"