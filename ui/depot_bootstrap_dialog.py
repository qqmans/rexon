from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.depot_bootstrap import DepotBootstrapError, depot_downloader_exe
from core.i18n import tr
from ui.workers.depot_bootstrap_worker import DepotBootstrapThread


class DepotBootstrapDialog(QDialog):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        force: bool = False,
    ) -> None:
        super().__init__(parent)
        self._force = force
        self._thread: DepotBootstrapThread | None = None
        self._result: Path | None = None
        self._user_cancelled = False

        layout = QVBoxLayout(self)
        self._status = QLabel()
        self._status.setWordWrap(True)
        layout.addWidget(self._status)

        self._progress = QProgressBar()
        self._progress.setRange(0, 0)
        layout.addWidget(self._progress)

        buttons = QHBoxLayout()
        self.retry_button = QPushButton()
        self.retry_button.clicked.connect(self._start)
        self.retry_button.hide()
        buttons.addWidget(self.retry_button)

        self.cancel_button = QPushButton()
        self.cancel_button.clicked.connect(self.reject)
        buttons.addWidget(self.cancel_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.retranslate_ui()
        self._start()

    def retranslate_ui(self) -> None:
        self.setWindowTitle(tr("depot_bootstrap.dialog_title"))
        if self._thread is not None and self._thread.isRunning():
            self._status.setText(tr("depot_bootstrap.progress"))
        self.retry_button.setText(tr("depot_bootstrap.retry"))
        self.cancel_button.setText(tr("depot_bootstrap.cancel"))

    def result_path(self) -> Path | None:
        return self._result

    def _start(self) -> None:
        if self._thread is not None and self._thread.isRunning():
            return
        self._result = None
        self.retry_button.hide()
        self._status.setText(tr("depot_bootstrap.progress"))
        self._progress.setRange(0, 0)
        thread = DepotBootstrapThread(self, force=self._force)
        thread.progress.connect(self._on_progress)
        thread.succeeded.connect(self._on_succeeded)
        thread.failed.connect(self._on_failed)
        thread.finished.connect(self._clear_thread)
        self._thread = thread
        thread.start()

    def _on_progress(self, done: int, total: object) -> None:
        if isinstance(total, int) and total > 0:
            self._progress.setRange(0, total)
            self._progress.setValue(min(done, total))
        else:
            self._progress.setRange(0, 0)

    def _on_succeeded(self, path: str) -> None:
        self._result = Path(path)
        self.accept()

    def _on_failed(self, error: object) -> None:
        self._progress.setRange(0, 1)
        self._progress.setValue(0)
        if isinstance(error, DepotBootstrapError):
            if error.message_key == "depot_bootstrap.cancelled":
                return
            args = error.message_args or {}
            message = tr(error.message_key, **args)
        else:
            message = tr("depot_bootstrap.network")
        self._status.setText(message)
        self.retry_button.show()

    def _clear_thread(self) -> None:
        self._thread = None

    def _stop_thread(self) -> None:
        thread = self._thread
        if thread is None or not thread.isRunning():
            return
        self._user_cancelled = True
        thread.request_cancel()
        thread.wait()

    def reject(self) -> None:
        self._stop_thread()
        super().reject()

    def closeEvent(self, event) -> None:  # noqa: N802
        self._stop_thread()
        super().closeEvent(event)


def ensure_depot_downloader_ui(
    parent: QWidget | None,
    *,
    force: bool = False,
) -> Path | None:
    if depot_downloader_exe().is_file() and not force:
        return depot_downloader_exe()
    dialog = DepotBootstrapDialog(parent, force=force)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return None
    return dialog.result_path() or depot_downloader_exe()