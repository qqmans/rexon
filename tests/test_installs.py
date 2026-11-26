from __future__ import annotations

from pathlib import Path

from core.installs import (
    directory_size_bytes,
    format_bytes,
    is_version_installed,
    version_directory,
)
from core.launch import find_game_executable


def test_format_bytes() -> None:
    assert format_bytes(0) == "0 B"
    assert "GB" in format_bytes(2 * 1024**3)


def test_version_installed(tmp_path: Path) -> None:
    root = tmp_path / "versions"
    root.mkdir()
    assert not is_version_installed(root, "ron-test")
    folder = version_directory(root, "ron-test")
    folder.mkdir()
    assert is_version_installed(root, "ron-test")


def test_find_game_executable(tmp_path: Path) -> None:
    root = tmp_path / "game"
    nested = root / "ReadyOrNot" / "Binaries" / "Win64"
    nested.mkdir(parents=True)
    exe = nested / "ReadyOrNot.exe"
    exe.write_bytes(b"")
    found = find_game_executable(root)
    assert found == exe


def test_directory_size(tmp_path: Path) -> None:
    d = tmp_path / "data"
    d.mkdir()
    (d / "a.bin").write_bytes(b"x" * 10)
    assert directory_size_bytes(d) == 10