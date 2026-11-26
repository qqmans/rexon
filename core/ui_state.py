from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication

DEFAULT_WINDOW_WIDTH = 1480
DEFAULT_WINDOW_HEIGHT = 840

DEFAULT_SIDEBAR_PAGE = "versions"

VALID_SIDEBAR_PAGES = frozenset(
    {"versions", "mods", "profiles", "news", "backups", "settings"}
)


@dataclass(frozen=True)
class WindowGeometry:
    x: int
    y: int
    width: int
    height: int
    maximized: bool


def window_geometry_to_json(geo: WindowGeometry) -> str:
    payload = {
        "x": geo.x,
        "y": geo.y,
        "w": geo.width,
        "h": geo.height,
        "maximized": geo.maximized,
    }
    return json.dumps(payload, separators=(",", ":"))


def parse_window_geometry(raw: str) -> WindowGeometry | None:
    text = raw.strip()
    if not text:
        return None
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None
    try:
        x = int(data.get("x", 0))
        y = int(data.get("y", 0))
        w = int(data.get("w", DEFAULT_WINDOW_WIDTH))
        h = int(data.get("h", DEFAULT_WINDOW_HEIGHT))
        maximized = bool(data.get("maximized", False))
    except (TypeError, ValueError):
        return None
    if w < 320 or h < 240:
        return None
    return WindowGeometry(x=x, y=y, width=w, height=h, maximized=maximized)


def fit_window_geometry(
    geo: WindowGeometry,
    *,
    min_width: int,
    min_height: int,
) -> WindowGeometry:
    width = max(geo.width, min_width)
    height = max(geo.height, min_height)
    rect = QRect(geo.x, geo.y, width, height)
    visible = _clamp_rect_to_visible_screens(rect)
    return WindowGeometry(
        x=visible.x(),
        y=visible.y(),
        width=visible.width(),
        height=visible.height(),
        maximized=geo.maximized,
    )


def _clamp_rect_to_visible_screens(rect: QRect) -> QRect:
    if rect.isEmpty():
        return rect
    min_visible = 120
    for screen in QGuiApplication.screens():
        avail = screen.availableGeometry()
        overlap = avail.intersected(rect)
        if overlap.width() >= min_visible and overlap.height() >= min_visible:
            return rect
    primary = QGuiApplication.primaryScreen()
    if primary is None:
        return rect
    avail = primary.availableGeometry()
    width = min(rect.width(), avail.width())
    height = min(rect.height(), avail.height())
    x = avail.x() + max(0, (avail.width() - width) // 2)
    y = avail.y() + max(0, (avail.height() - height) // 2)
    return QRect(x, y, width, height)


def parse_folder_sizes(raw: str) -> dict[str, tuple[int, int]]:
    text = raw.strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return {}
    if not isinstance(data, dict):
        return {}
    out: dict[str, tuple[int, int]] = {}
    for key, entry in data.items():
        if not isinstance(key, str) or not isinstance(entry, dict):
            continue
        try:
            size = int(entry.get("bytes", -1))
            ts = int(entry.get("ts", 0))
        except (TypeError, ValueError):
            continue
        if size < 0:
            continue
        out[key] = (size, ts)
    return out


def folder_sizes_to_json(entries: dict[str, tuple[int, int]]) -> str:
    payload: dict[str, Any] = {}
    for key, (size, ts) in entries.items():
        payload[key] = {"bytes": size, "ts": ts}
    return json.dumps(payload, separators=(",", ":"))


def folder_size_entry_now(size: int) -> dict[str, int]:
    return {"bytes": size, "ts": int(time.time())}