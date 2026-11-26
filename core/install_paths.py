from __future__ import annotations

import shutil
import string
import sys
from pathlib import Path

VERSIONS_FOLDER_NAME = "RoN_versions"


def list_fixed_drive_roots() -> list[Path]:
    if sys.platform == "win32":
        roots: list[Path] = []
        for letter in string.ascii_uppercase:
            root = Path(f"{letter}:/")
            if root.is_dir():
                roots.append(root)
        return roots
    home = Path.home()
    return [home]


def suggested_install_root() -> Path:
    best_root = Path.home() / VERSIONS_FOLDER_NAME
    best_free = -1
    for drive in list_fixed_drive_roots():
        try:
            usage = shutil.disk_usage(drive)
        except OSError:
            continue
        if usage.free > best_free:
            best_free = usage.free
            best_root = Path(f"{drive.drive}\\{VERSIONS_FOLDER_NAME}")
    return best_root


def install_root_volume_available(path: Path) -> bool:
    drive = path.drive
    if drive and not Path(f"{drive}\\").exists():
        return False
    target = path
    while not target.exists() and target != target.parent:
        target = target.parent
    if drive and not target.drive:
        target = Path(f"{drive}\\")
    try:
        shutil.disk_usage(target)
    except OSError:
        return False
    return True