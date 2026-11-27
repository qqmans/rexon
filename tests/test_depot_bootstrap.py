from __future__ import annotations

import zipfile
from pathlib import Path

import pytest

from core import depot_bootstrap
from core.depot_bootstrap import (
    DepotBootstrapError,
    ensure_depotdownloader,
    install_from_verified_zip,
    sha256_file,
    verify_zip_sha256,
)


def _write_fake_depot_zip(path: Path) -> None:
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("DepotDownloader/DepotDownloader.exe", b"fake-exe")
        archive.writestr("DepotDownloader/LICENSE", b"MIT")


def test_verify_zip_sha256_match_and_mismatch(tmp_path: Path) -> None:
    zip_path = tmp_path / "depot.zip"
    _write_fake_depot_zip(zip_path)
    digest = sha256_file(zip_path)

    assert verify_zip_sha256(zip_path, digest)
    assert not verify_zip_sha256(zip_path, "0" * 64)


def test_install_from_verified_zip_success(tmp_path: Path, monkeypatch) -> None:
    zip_path = tmp_path / "depot.zip"
    install = tmp_path / "install"
    _write_fake_depot_zip(zip_path)
    monkeypatch.setattr(depot_bootstrap, "EXPECTED_ZIP_SHA256", sha256_file(zip_path))

    exe = install_from_verified_zip(zip_path, install_dir=install)

    assert exe == install / "DepotDownloader.exe"
    assert exe.read_bytes() == b"fake-exe"
    assert (install / "LICENSE").read_bytes() == b"MIT"


def test_install_from_verified_zip_hash_mismatch_deletes_zip(
    tmp_path: Path,
) -> None:
    zip_path = tmp_path / "depot.zip"
    _write_fake_depot_zip(zip_path)

    with pytest.raises(DepotBootstrapError) as info:
        install_from_verified_zip(zip_path, install_dir=tmp_path / "install")

    assert info.value.message_key == "depot_bootstrap.hash_mismatch"
    assert not zip_path.exists()


def test_ensure_depotdownloader_uses_existing(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RON_LAUNCHER_DATA", str(tmp_path))
    install = tmp_path / "tools" / "DepotDownloader"
    install.mkdir(parents=True)
    exe = install / "DepotDownloader.exe"
    exe.write_bytes(b"present")

    assert ensure_depotdownloader() == exe