from __future__ import annotations

from PySide6.QtCore import QObject, Qt, QThread, QUrl, Signal, QSize, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.widgets.news_row import NewsRowWidget

from core.i18n import tr
from core.steam_license import READY_OR_NOT_APP_ID
from core.steam_news import SteamNewsItem, fetch_steam_news


class _NewsLoadWorker(QObject):
    finished = Signal(list, str)

    def __init__(self, app_id: str, count: int) -> None:
        super().__init__()
        self._app_id = app_id
        self._count = count

    @Slot()
    def load(self) -> None:
        try:
            items = fetch_steam_news(self._app_id, count=self._count)
            self.finished.emit(items, "")
        except OSError as exc:
            self.finished.emit([], str(exc))


class NewsTabWidget(QWidget):
    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        app_id: str = READY_OR_NOT_APP_ID,
        count: int = 10,
    ) -> None:
        super().__init__(parent)
        self._app_id = app_id
        self._count = count
        self._thread: QThread | None = None
        self._worker: _NewsLoadWorker | None = None
        self._loaded = False
        self._item_count = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)

        header = QHBoxLayout()
        self.header_label = QLabel()
        header.addWidget(self.header_label)
        header.addStretch()
        self.refresh_button = QPushButton()
        self.refresh_button.clicked.connect(self._start_load)
        header.addWidget(self.refresh_button)
        layout.addLayout(header)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("NewsList")
        self.list_widget.setAlternatingRowColors(False)
        self.list_widget.setSpacing(4)
        self.list_widget.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.list_widget.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        layout.addWidget(self.list_widget, stretch=1)

        self.hint_label = QLabel()
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        self.retranslate_ui()

    def retranslate_ui(self) -> None:
        self.header_label.setText(tr("news.header"))
        self.refresh_button.setText(tr("news.refresh"))
        self.hint_label.setText(tr("news.hint"))
        if self._thread is not None:
            self.status_label.setText(tr("news.loading"))
        elif self._item_count > 0:
            self.status_label.setText(tr("news.loaded", count=self._item_count))
        elif self._loaded:
            self.status_label.setText(tr("news.empty"))
        else:
            self.status_label.setText(tr("news.idle"))

        for i in range(self.list_widget.count()):
            widget = self.list_widget.itemWidget(self.list_widget.item(i))
            if isinstance(widget, NewsRowWidget):
                widget.retranslate_ui()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._loaded and not self._thread:
            self._start_load()

    def _start_load(self) -> None:
        if self._thread is not None:
            return
        self._loaded = True
        self.refresh_button.setEnabled(False)
        self.status_label.setText(tr("news.loading"))
        self.list_widget.clear()

        self._thread = QThread(self)
        self._worker = _NewsLoadWorker(self._app_id, self._count)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.load)
        self._worker.finished.connect(self._on_loaded)
        self._worker.finished.connect(self._thread.quit)
        self._thread.finished.connect(self._cleanup_thread)
        self._thread.start()

    def shutdown(self, timeout_ms: int = 30_000) -> None:
        if self._thread is None:
            return
        if self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(timeout_ms)

    def _cleanup_thread(self) -> None:
        if self._worker is not None:
            self._worker.deleteLater()
            self._worker = None
        if self._thread is not None:
            self._thread.deleteLater()
            self._thread = None

    def _on_loaded(self, items: list, error: str) -> None:
        self.refresh_button.setEnabled(True)
        if error:
            self.status_label.setText(error)
            return

        if not items:
            self._item_count = 0
            self.status_label.setText(tr("news.empty"))
            return

        for item in items:
            if not isinstance(item, SteamNewsItem):
                continue
            self._append_item(item)
        self._item_count = len(items)
        self.status_label.setText(tr("news.loaded", count=self._item_count))

    def _append_item(self, item: SteamNewsItem) -> None:
        row = NewsRowWidget(item)
        row.open_requested.connect(self._open_url)
        list_item = QListWidgetItem(self.list_widget)
        list_item.setData(Qt.ItemDataRole.UserRole, item.url)
        list_item.setToolTip(item.url)
        hint = row.sizeHint()
        list_item.setSizeHint(QSize(hint.width(), max(hint.height(), 110)))
        self.list_widget.addItem(list_item)
        self.list_widget.setItemWidget(list_item, row)

    @staticmethod
    def _open_url(url: str) -> None:
        if url:
            QDesktopServices.openUrl(QUrl(url))