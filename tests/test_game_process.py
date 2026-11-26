from core import game_process


def test_is_ready_or_not_running_false_when_empty(monkeypatch) -> None:
    monkeypatch.setattr(game_process, "_windows_process_images", lambda: set())
    assert not game_process.is_ready_or_not_running()


def test_is_ready_or_not_running_detects_exe(monkeypatch) -> None:
    monkeypatch.setattr(
        game_process,
        "_windows_process_images",
        lambda: {"Discord.exe", "ReadyOrNot.exe"},
    )
    assert game_process.is_ready_or_not_running()