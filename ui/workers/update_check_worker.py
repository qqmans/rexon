from __future__ import annotations

import threading

from PySide6.QtCore import QThread, Signal

from core.update_check import check_for_update


class UpdateCheckThread(QThread):
    completed = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._cancel = threading.Event()

    def request_cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        if self._cancel.is_set():
            return
        result = check_for_update()
        if self._cancel.is_set():
            return
        self.completed.emit(result)