from __future__ import annotations

from pathlib import Path

from core.depot_session import clear_depot_downloader_sessions


def test_removes_isolated_account_config_only(
    tmp_path: Path, monkeypatch
) -> None:
    local = tmp_path / "LocalAppData"
    depot_iso = (
        local
        / "IsolatedStorage"
        / "raivipeo.1od"
        / "gw05ucak.tr5"
        / "Url.b22wznho5bkxvjebhsvp4sy12h0puvpi"
    )
    depot_iso.mkdir(parents=True)
    account = depot_iso / "account.config"
    account.write_text("LoginTokens", encoding="utf-8")
    other_iso = local / "IsolatedStorage" / "x" / "OtherApp" / "other.dat"
    other_iso.parent.mkdir(parents=True)
    other_iso.write_text("keep", encoding="utf-8")
    spare_config = local / "IsolatedStorage" / "y" / "Url.abc" / "account.config"
    spare_config.parent.mkdir(parents=True)
    spare_config.write_text("also", encoding="utf-8")

    monkeypatch.setenv("LOCALAPPDATA", str(local))
    removed = clear_depot_downloader_sessions(project_root=tmp_path)

    assert str(account.resolve()) in removed
    assert str(spare_config.resolve()) not in removed
    assert not account.exists()
    assert spare_config.exists()
    assert other_iso.exists()