from __future__ import annotations

from PySide6.QtWidgets import QVBoxLayout, QWidget

from ui.news_tab import NewsTabWidget


class NewsPage(QWidget):
    def __init__(self, news_tab: NewsTabWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(news_tab)
        self.news_tab = news_tab