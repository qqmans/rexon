from __future__ import annotations

import pytest

from core.i18n import LOCALE_EN, LOCALE_RU
from core.os_locale import default_locale_from_windows


@pytest.mark.parametrize(
    ("lang_id", "expected"),
    [
        (0x0419, LOCALE_RU),
        (0x0422, LOCALE_RU),
        (0x0409, LOCALE_EN),
        (0x040C, LOCALE_EN),
    ],
)
def test_default_locale_from_windows(lang_id: int, expected: str, monkeypatch: pytest.MonkeyPatch) -> None:
    import ctypes

    monkeypatch.setattr("core.os_locale.sys.platform", "win32")
    monkeypatch.setattr(
        ctypes.windll.kernel32,
        "GetUserDefaultUILanguage",
        lambda: lang_id,
    )
    assert default_locale_from_windows() == expected


def test_default_locale_non_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("core.os_locale.sys.platform", "linux")
    assert default_locale_from_windows() == LOCALE_EN