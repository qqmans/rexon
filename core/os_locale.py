from __future__ import annotations

import sys

from core.i18n import LOCALE_EN, LOCALE_RU

_WINDOWS_RU_PRIMARY = frozenset({0x19, 0x22})


def default_locale_from_windows() -> str:
    if sys.platform != "win32":
        return LOCALE_EN
    try:
        import ctypes

        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        primary = lang_id & 0x3FF
    except (AttributeError, OSError):
        return LOCALE_EN
    if primary in _WINDOWS_RU_PRIMARY:
        return LOCALE_RU
    return LOCALE_EN