from __future__ import annotations

import hashlib
import os
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from core.db_paths import launcher_data_dir

DEPOT_VERSION = "3.4.0"
DEPOT_ZIP_URL = (
    "https://github.com/SteamRE/DepotDownloader/releases/download/"
    f"DepotDownloader_{DEPOT_VERSION}/DepotDownloader-windows-x64.zip"
)
EXPECTED_ZIP_SHA256 = (
    "41c9e9f0df54b3ad02e67a11726756e5c73283bd7c2e1b04acfa5ae4c2ed3767"
)
DEPOT_EXE_NAME = "DepotDownloader.exe"
DEPOT_LICENSE_NAME = "LICENSE"

ProgressCallback = Callable[[int, int | None], None]
CancelCheck = Callable[[], bool]


def _raise_if_cancelled(cancel: CancelCheck | None) -> None:
    if cancel is not None and cancel():
        raise DepotBootstrapError("depot_bootstrap.cancelled")


@dataclass(slots=True)
class DepotBootstrapError(Exception):
    message_key: str
    message_args: dict[str, object] = field(default_factory=dict)

    def __str__(self) -> str:
        return self.message_key


def depot_install_dir() -> Path:
    return launcher_data_dir() / "tools" / "DepotDownloader"


def depot_downloader_exe() -> Path:
    return depot_install_dir() / DEPOT_EXE_NAME


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_zip_sha256(path: Path, expected: str | None = None) -> bool:
    digest = expected if expected is not None else EXPECTED_ZIP_SHA256
    return sha256_file(path).casefold() == digest.casefold()


def _zip_member_name(names: list[str], suffix: str) -> str | None:
    needle = suffix.casefold()
    for name in names:
        base = name.rstrip("/").split("/")[-1].casefold()
        if base == needle:
            return name
    return None


def _extract_depot_payload(zip_path: Path, install_dir: Path) -> None:
    install_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as archive:
        names = archive.namelist()
        exe_member = _zip_member_name(names, DEPOT_EXE_NAME)
        license_member = _zip_member_name(names, DEPOT_LICENSE_NAME)
        if exe_member is None:
            raise DepotBootstrapError("depot_bootstrap.extract_failed")
        with archive.open(exe_member) as src:
            (install_dir / DEPOT_EXE_NAME).write_bytes(src.read())
        if license_member is not None:
            with archive.open(license_member) as src:
                (install_dir / DEPOT_LICENSE_NAME).write_bytes(src.read())


def install_from_verified_zip(
    zip_path: Path,
    *,
    install_dir: Path | None = None,
) -> Path:
    if not verify_zip_sha256(zip_path):
        try:
            zip_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise DepotBootstrapError("depot_bootstrap.hash_mismatch")
    target = install_dir or depot_install_dir()
    _extract_depot_payload(zip_path, target)
    exe = target / DEPOT_EXE_NAME
    if not exe.is_file():
        raise DepotBootstrapError("depot_bootstrap.extract_failed")
    return exe


def _download_zip(
    url: str,
    dest: Path,
    on_progress: ProgressCallback | None,
    cancel: CancelCheck | None = None,
) -> None:
    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "Rexon/1.1"},
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            total_raw = response.headers.get("Content-Length")
            total = int(total_raw) if total_raw and total_raw.isdigit() else None
            done = 0
            if on_progress is not None:
                on_progress(0, total)
            with dest.open("wb") as handle:
                while True:
                    _raise_if_cancelled(cancel)
                    chunk = response.read(256 * 1024)
                    if not chunk:
                        break
                    handle.write(chunk)
                    done += len(chunk)
                    if on_progress is not None:
                        on_progress(done, total)
                    _raise_if_cancelled(cancel)
    except DepotBootstrapError:
        raise
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise DepotBootstrapError(
            "depot_bootstrap.network",
            {"error": str(exc)},
        ) from exc


def ensure_depotdownloader(
    *,
    force: bool = False,
    on_progress: ProgressCallback | None = None,
    cancel: CancelCheck | None = None,
) -> Path:
    exe = depot_downloader_exe()
    if exe.is_file() and not force:
        return exe

    if force:
        install = depot_install_dir()
        if install.exists():
            shutil.rmtree(install, ignore_errors=True)

    tmp_fd, tmp_name = tempfile.mkstemp(suffix=".zip")
    os.close(tmp_fd)
    tmp = Path(tmp_name)
    try:
        _download_zip(DEPOT_ZIP_URL, tmp, on_progress, cancel)
        _raise_if_cancelled(cancel)
        return install_from_verified_zip(tmp)
    except DepotBootstrapError:
        raise
    except Exception as exc:
        raise DepotBootstrapError("depot_bootstrap.network", {"error": str(exc)}) from exc
    finally:
        tmp.unlink(missing_ok=True)