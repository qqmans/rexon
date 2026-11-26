from __future__ import annotations

from pathlib import Path

from core.steam_license import (
    APP_MANIFEST_NAME,
    _find_app_manifest,
    _library_roots,
    _resolve_steam_install,
)


def test_find_app_manifest(tmp_path: Path) -> None:
    steam = tmp_path / "Steam"
    manifest = steam / "steamapps" / APP_MANIFEST_NAME
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        '"appid" "1144200"\n"installdir" "Ready Or Not"\n',
        encoding="utf-8",
    )
    found = _find_app_manifest([steam])
    assert found == manifest


def test_resolve_steam_install(tmp_path: Path) -> None:
    steam = tmp_path / "Steam"
    manifest = steam / "steamapps" / APP_MANIFEST_NAME
    manifest.parent.mkdir(parents=True)
    game_dir = steam / "steamapps" / "common" / "Ready Or Not"
    game_dir.mkdir(parents=True)
    exe = game_dir / "ReadyOrNot.exe"
    exe.write_bytes(b"")
    manifest.write_text('"installdir" "Ready Or Not"\n', encoding="utf-8")
    resolved_dir, resolved_exe = _resolve_steam_install(manifest)
    assert resolved_dir == game_dir
    assert resolved_exe == exe


def test_library_roots_includes_default(tmp_path: Path) -> None:
    steam = tmp_path / "Steam"
    steam.mkdir()
    roots = _library_roots(steam)
    assert steam in roots