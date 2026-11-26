from __future__ import annotations

import os
import shutil
import stat
from pathlib import Path

from core.i18n import tr


def version_directory(install_root: Path, version_name: str) -> Path:
    return install_root / version_name


def is_version_installed(install_root: Path, version_name: str) -> bool:
    return version_directory(install_root, version_name).is_dir()


def directory_size_bytes(path: Path) -> int:
    if not path.is_dir():
        return 0
    total = 0
    for entry in path.rglob("*"):
        if entry.is_file():
            try:
                total += entry.stat().st_size
            except OSError:
                continue
    return total


def format_speed(bytes_per_sec: float) -> str:
    if bytes_per_sec <= 0:
        return "0 B/s"
    return f"{format_bytes(int(bytes_per_sec))}/s"


def format_bytes(size: int) -> str:
    if size < 0:
        size = 0
    units = ("B", "KB", "MB", "GB", "TB")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            if unit == "B":
                return f"{int(value)} {unit}"
            return f"{value:.2f} {unit}"
        value /= 1024
    return f"{value:.2f} TB"


def disk_free_bytes(path: Path) -> int:
    target = path if path.exists() else path.parent if path.parent.exists() else path
    try:
        return shutil.disk_usage(target).free
    except OSError:
        return 0


def disk_usage_summary(path: Path) -> str:
    target = path if path.exists() else path.parent if path.parent.exists() else path
    try:
        usage = shutil.disk_usage(target)
    except OSError:
        return tr("disk.unknown")
    return tr(
        "disk.summary",
        free=format_bytes(usage.free),
        total=format_bytes(usage.total),
    )


def _force_remove_readonly(func, path: str, exc_info) -> None:
    del exc_info
    os.chmod(path, stat.S_IWRITE)
    func(path)


def delete_version_folder(folder: Path) -> None:
    path = Path(folder)
    if not path.is_dir():
        raise FileNotFoundError(tr("folder.not_found", path=path))
    shutil.rmtree(path, onerror=_force_remove_readonly)


def delete_version(install_root: Path, version_name: str) -> None:
    delete_version_folder(version_directory(install_root, version_name))