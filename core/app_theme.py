from __future__ import annotations

THEME_DARK = "dark"
DEFAULT_THEME = THEME_DARK


def normalize_theme(raw: str | None) -> str:
    _ = raw
    return THEME_DARK