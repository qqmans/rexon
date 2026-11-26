from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path


def _is_frozen() -> bool:
    return getattr(sys, "frozen", False)


@lru_cache(maxsize=1)
def app_root() -> Path:
    """Launcher install directory (source tree or folder containing the built .exe)."""
    if _is_frozen():
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def resource_path(rel: str) -> Path:
    """Bundled read-only assets (QSS, icons, translation files under the project tree)."""
    path = Path(rel)
    if _is_frozen():
        base = Path(getattr(sys, "_MEIPASS", str(app_root())))
        return base / path
    return app_root() / path


def asset_path(name: str) -> Path:
    """Branding images under assets/ (logo, Discord icon, etc.)."""
    return resource_path(f"assets/{name}")