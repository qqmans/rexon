from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

from core.installs import delete_version_folder, directory_size_bytes


class _SizeSignals(QObject):
    finished = Signal(str, object)


class DirectorySizeRunnable(QRunnable):
    def __init__(self, path: Path) -> None:
        super().__init__()
        self._path = path
        self.signals = _SizeSignals()

    def run(self) -> None:
        key = str(self._path.resolve())
        size = directory_size_bytes(self._path)
        self.signals.finished.emit(key, size)


class DirectorySizeService(QObject):
    size_ready = Signal(str, object)

    def __init__(self) -> None:
        super().__init__()
        self._cache: dict[str, int] = {}
        self._pending: set[str] = set()

    def cached_bytes(self, path: Path) -> int | None:
        key = str(path.resolve())
        return self._cache.get(key)

    def seed(self, path: Path, size: int) -> None:
        if size < 0:
            return
        key = str(path.resolve())
        self._cache[key] = size

    def clear_cache(self) -> None:
        self._cache.clear()
        self._pending.clear()

    def request(self, path: Path) -> None:
        if not path.is_dir():
            return
        key = str(path.resolve())
        if key in self._cache:
            self.size_ready.emit(key, self._cache[key])
        if key in self._pending:
            return
        self._pending.add(key)
        runnable = DirectorySizeRunnable(path)
        runnable.signals.finished.connect(self._on_finished)
        QThreadPool.globalInstance().start(runnable)

    @Slot(str, object)
    def _on_finished(self, key: str, size: object) -> None:
        self._pending.discard(key)
        if not isinstance(size, int):
            return
        self._cache[key] = size
        self.size_ready.emit(key, size)

    def invalidate(self, path: Path) -> None:
        key = str(path.resolve())
        self._cache.pop(key, None)
        self._pending.discard(key)


class DeleteVersionWorker(QObject):
    finished = Signal(bool, str)

    def __init__(self, folder: Path) -> None:
        super().__init__()
        self._folder = folder

    @Slot()
    def run(self) -> None:
        try:
            delete_version_folder(self._folder)
            self.finished.emit(True, "")
        except OSError as exc:
            self.finished.emit(False, str(exc))