from pathlib import Path

from core import config_backup


def test_backup_restore_and_prune(tmp_path: Path, monkeypatch) -> None:
    config_dir = tmp_path / "ReadyOrNot" / "Saved" / "Config" / "Windows"
    config_dir.mkdir(parents=True)
    (config_dir / "Engine.ini").write_text("[Engine]\n", encoding="utf-8")
    (config_dir / "GameUserSettings.ini").write_text("[Settings]\n", encoding="utf-8")

    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    monkeypatch.setenv("RON_LAUNCHER_DATA", str(tmp_path / "RoNLauncher"))

    backup = config_backup.create_backup()
    assert backup.backup_id
    assert backup.files == ("Engine.ini", "GameUserSettings.ini")

    (config_dir / "Engine.ini").write_text("changed\n", encoding="utf-8")
    config_backup.restore_backup(backup.backup_id)
    assert (config_dir / "Engine.ini").read_text(encoding="utf-8") == "[Engine]\n"

    for index in range(12):
        monkeypatch.setattr(
            config_backup,
            "_new_backup_id",
            lambda i=index: f"2026-01-{i + 1:02d}_12-00-00",
        )
        config_backup.create_backup()

    removed = config_backup.prune_backups(10)
    assert len(removed) == 3
    assert len(config_backup.list_backups()) == 10