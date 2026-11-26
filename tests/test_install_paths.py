from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from core.install_paths import (
    install_root_volume_available,
    suggested_install_root,
    VERSIONS_FOLDER_NAME,
)


def test_suggested_install_root_picks_most_free_drive() -> None:
    freed = {
        Path("C:/"): type("U", (), {"free": 100, "total": 1000, "used": 900})(),
        Path("D:/"): type("U", (), {"free": 500, "total": 1000, "used": 500})(),
    }

    def fake_usage(path: Path):
        return freed[path]

    with patch("core.install_paths.list_fixed_drive_roots", return_value=list(freed)):
        with patch("core.install_paths.shutil.disk_usage", side_effect=fake_usage):
            root = suggested_install_root()
    assert root == Path(f"D:\\{VERSIONS_FOLDER_NAME}")


def test_install_root_volume_available_tmp(tmp_path: Path) -> None:
    assert install_root_volume_available(tmp_path)
    missing = tmp_path / "nope" / "sub"
    assert install_root_volume_available(missing)


def test_install_root_volume_unavailable_drive(monkeypatch: pytest.MonkeyPatch) -> None:
    path = Path("Z:\\RoN_versions\\ron-test")
    monkeypatch.setattr("core.install_paths.Path.exists", lambda self: False)
    assert not install_root_volume_available(path)