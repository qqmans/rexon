from __future__ import annotations

from pathlib import Path

from core.paths import app_root, asset_path, resource_path
from ui.branding import app_icon_path, discord_icon_path, github_icon_path
from ui.theme import icon_path, style_path


def test_app_root_is_project_root(project_root: Path) -> None:
    assert app_root() == project_root


def test_resource_paths_under_project(project_root: Path) -> None:
    assert style_path() == resource_path("ui/style.qss")
    assert style_path().is_file()
    assert icon_path("versions") == resource_path("ui/icons/versions.svg")
    assert icon_path("versions").is_file()
    assert (project_root / "versions.json") == app_root() / "versions.json"


def test_branding_assets_exist() -> None:
    assert asset_path("rexon_logo.ico").is_file()
    assert asset_path("discord_blurple_512.png").is_file()
    assert asset_path("github_mark_512.png").is_file()
    assert app_icon_path() is not None
    assert discord_icon_path() is not None
    assert github_icon_path() is not None