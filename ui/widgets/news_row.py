from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from core.i18n import tr
from core.steam_news import SteamNewsItem, format_news_date


class NewsRowWidget(QWidget):
    open_requested = Signal(str)

    def __init__(self, item: SteamNewsItem, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._post_url = item.url
        self.setObjectName("NewsRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        clickable = bool(self._post_url)
        self.setProperty("clickable", clickable)
        self.setCursor(
            Qt.CursorShape.PointingHandCursor
            if clickable
            else Qt.CursorShape.ArrowCursor
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(12)

        self.thumb = QLabel()
        self.thumb.setObjectName("NewsThumb")
        self.thumb.setFixedSize(168, 94)
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._no_image = False
        self.thumb.setText("…")
        layout.addWidget(self.thumb)

        text_col = QVBoxLayout()
        title = QLabel(item.title)
        title.setWordWrap(True)
        font = title.font()
        font.setBold(True)
        title.setFont(font)
        text_col.addWidget(title)

        date_label = QLabel(format_news_date(item.published))
        date_label.setObjectName("StatusMuted")
        text_col.addWidget(date_label)

        preview = QLabel(item.preview)
        preview.setWordWrap(True)
        preview.setObjectName("StatusMuted")
        text_col.addWidget(preview)
        text_col.addStretch()
        layout.addLayout(text_col, stretch=1)

        if item.image_data and self._apply_thumb_bytes(item.image_data):
            return
        self._no_image = True
        self.thumb.setText(tr("news.no_photo"))

    def retranslate_ui(self) -> None:
        if self._no_image:
            self.thumb.setText(tr("news.no_photo"))

    def _apply_thumb_bytes(self, data: bytes) -> bool:
        pixmap = QPixmap()
        if not pixmap.loadFromData(data):
            return False
        self.thumb.setPixmap(
            pixmap.scaled(
                self.thumb.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self.thumb.setText("")
        return True

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if (
            self._post_url
            and event.button() == Qt.MouseButton.LeftButton
        ):
            self.open_requested.emit(self._post_url)
        super().mousePressEvent(event)