from __future__ import annotations

from pathlib import Path

import pytest

from core.database import init_database, set_setting
from core.settings import AppSettings


def test_has_install_root_false_until_saved(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    settings = AppSettings(db)
    assert not settings.has_install_root()


def test_install_root_saved_round_trip(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    settings = AppSettings(db)
    target = tmp_path / "versions"
    settings.set_install_root(target)
    assert settings.has_install_root()
    assert settings.install_root() == target


def test_language_uses_saved_over_os(tmp_path: Path) -> None:
    db = init_database(tmp_path / "launcher.db")
    settings = AppSettings(db)
    from core.database import db_connection

    with db_connection(db) as conn:
        set_setting(conn, "language", "en")
    assert settings.language() == "en"
    assert settings.has_language_setting()