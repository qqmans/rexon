from __future__ import annotations

from pathlib import Path

import pytest
from core.depot_bootstrap import depot_downloader_exe
from core.depot_prompts import line_indicates_steam_auth_wait
from core.downloader import DepotDownloaderService
from core.versions import GameVersion


@pytest.fixture
def sample_version() -> GameVersion:
    return GameVersion(
        name="ron-test",
        date="2026-01-01",
        depot_id="1144201",
        manifest_id="4023769974246946252",
        notes="",
    )


def test_depot_downloader_path(project_root: Path) -> None:
    svc = DepotDownloaderService(project_root)
    assert svc.depot_downloader_path() == depot_downloader_exe()


def test_start_fails_without_exe(
    qapp, tmp_path: Path, sample_version: GameVersion, monkeypatch
) -> None:
    monkeypatch.setenv("RON_LAUNCHER_DATA", str(tmp_path / "launcher_data"))
    svc = DepotDownloaderService(tmp_path)
    errors: list[str] = []
    svc.error.connect(errors.append)

    svc.start(sample_version, "steam_user")

    assert len(errors) == 1
    assert "depotdownloader" in errors[0].casefold()
    assert not svc.is_running()


def test_progress_parsing_percent(qapp, tmp_path: Path) -> None:
    svc = DepotDownloaderService(tmp_path)
    values: list[int] = []
    svc.progress.connect(values.append)

    svc._handle_line("Downloading depot 1144201 (57%)")

    assert values == [57]


def test_progress_parsing_fraction(qapp, tmp_path: Path) -> None:
    svc = DepotDownloaderService(tmp_path)
    values: list[int] = []
    svc.progress.connect(values.append)

    svc._handle_line("  250 / 1000 ")

    assert values == [25]


def test_password_prompt(qapp, tmp_path: Path) -> None:
    svc = DepotDownloaderService(tmp_path)
    hits: list[bool] = []
    svc.password_required.connect(lambda: hits.append(True))

    svc._handle_line("Enter account password: ")

    assert hits == [True]


def test_steam_guard_prompt(qapp, tmp_path: Path) -> None:
    svc = DepotDownloaderService(tmp_path)
    hits: list[bool] = []
    svc.steam_guard_required.connect(lambda: hits.append(True))

    svc._handle_line(
        "Please enter your 2 factor auth code from your authenticator app: "
    )

    assert hits == [True]


def test_line_indicates_steam_auth_wait() -> None:
    assert line_indicates_steam_auth_wait(
        "STEAM GUARD! Use the Steam Mobile App to confirm your sign in..."
    )
    assert line_indicates_steam_auth_wait(
        "Please enter your 2 factor auth code from your authenticator app: "
    )
    assert not line_indicates_steam_auth_wait("Enter account password: ")


def test_auth_submitted_on_password_send(qapp, tmp_path: Path) -> None:
    svc = DepotDownloaderService(tmp_path)
    hits: list[bool] = []
    svc.auth_submitted.connect(lambda: hits.append(True))
    svc._awaiting_password = True

    assert svc.send_stdin_line("secret") is False
    assert hits == []

    class _Busy:
        def is_busy(self) -> bool:
            return True

        def write_stdin(self, text: str) -> bool:
            return True

    svc._worker = _Busy()  # type: ignore[assignment]
    assert svc.send_stdin_line("secret") is True
    assert hits == [True]
    assert not svc._awaiting_password


def test_steam_mobile_confirm_no_code_dialog(qapp, tmp_path: Path) -> None:
    svc = DepotDownloaderService(tmp_path)
    codes: list[bool] = []
    mobile: list[bool] = []
    svc.steam_guard_required.connect(lambda: codes.append(True))
    svc.steam_mobile_confirm.connect(lambda: mobile.append(True))

    svc._handle_line(
        "STEAM GUARD! Use the Steam Mobile App to confirm your sign in..."
    )

    assert mobile == [True]
    assert codes == []


def test_depot_downloader_present(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("RON_LAUNCHER_DATA", str(tmp_path))
    exe = depot_downloader_exe()
    if not exe.is_file():
        pytest.skip("DepotDownloader.exe not installed")
    assert exe.stat().st_size > 0


def test_build_args_remember_no_password_cli(
    tmp_path: Path, sample_version: GameVersion
) -> None:
    svc = DepotDownloaderService(tmp_path)
    args = svc._build_args(
        sample_version,
        "steam_user",
        tmp_path / "out",
        mobile_steam_guard=True,
        login_id=42,
    )
    assert "-remember-password" in args
    assert "-password" not in args


def test_main_window_import(project_root: Path) -> None:
    from ui.main_window import MainWindow

    assert MainWindow is not None