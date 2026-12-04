from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from core.depot_bootstrap import DepotBootstrapError, ensure_depotdownloader


class DepotBootstrapThread(QThread):
    progress = Signal(int, object)
    succeeded = Signal(str)
    failed = Signal(object)

    def __init__(self, parent=None, *, force: bool = False) -> None:
        super().__init__(parent)
        self._force = force
        self._cancel_event = threading.Event()

    def request_cancel(self) -> None:
        self._cancel_event.set()

    def run(self) -> None:
        try:
            path = ensure_depotdownloader(
                force=self._force,
                on_progress=self._emit_progress,
                cancel=self._cancel_event.is_set,
            )
            self.succeeded.emit(str(path))
        except DepotBootstrapError as exc:
            self.failed.emit(exc)
        except Exception as exc:
            self.failed.emit(
                DepotBootstrapError("depot_bootstrap.network", {"error": str(exc)})
            )

    def _emit_progress(self, done: int, total: int | None) -> None:
        self.progress.emit(done, total)