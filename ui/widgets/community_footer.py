from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.i18n import tr
from ui.branding import DISCORD_INVITE_URL, GITHUB_REPO_URL, discord_icon_path, github_icon_path


class CommunityFooter(QFrame):
    def __init__(self, parent: QWidget | None = None, *, compact: bool = False) -> None:
        super().__init__(parent)
        self.setObjectName("SettingsCommunityFooter")
        link_btn = 48 if compact else 72
        link_icon = 36 if compact else 56

        self.line1 = QLabel()
        self.line1.setWordWrap(True)
        self.line2 = QLabel()
        self.line2.setObjectName("CommunityFooterAccent")
        self.line2.setWordWrap(True)
        self.line3 = QLabel()
        self.line3.setWordWrap(True)

        self.github_button = QPushButton()
        self.github_button.setObjectName("CommunityLinkButton")
        self.github_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.github_button.setFlat(True)
        self.github_button.clicked.connect(self._open_github)
        self.github_button.setFixedSize(link_btn, link_btn)
        self.github_button.setIconSize(QSize(link_icon, link_icon))

        self.discord_button = QPushButton()
        self.discord_button.setObjectName("CommunityLinkButton")
        self.discord_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.discord_button.setFlat(True)
        self.discord_button.clicked.connect(self._open_discord)
        self.discord_button.setFixedSize(link_btn, link_btn)
        self.discord_button.setIconSize(QSize(link_icon, link_icon))

        if compact:
            outer = QVBoxLayout(self)
            outer.setContentsMargins(10, 10, 10, 12)
            outer.setSpacing(8)
            icons = QHBoxLayout()
            icons.addStretch()
            icons.addWidget(self.github_button)
            icons.addWidget(self.discord_button)
            icons.addStretch()
            outer.addLayout(icons)
            outer.addWidget(self.line1)
            outer.addWidget(self.line2)
            outer.addWidget(self.line3)
        else:
            outer = QHBoxLayout(self)
            outer.setContentsMargins(16, 16, 16, 16)
            outer.setSpacing(16)
            links = QVBoxLayout()
            links.setSpacing(8)
            links.addWidget(self.github_button)
            links.addWidget(self.discord_button)
            outer.addLayout(links, alignment=Qt.AlignmentFlag.AlignTop)
            text_col = QVBoxLayout()
            text_col.setSpacing(6)
            text_col.addWidget(self.line1)
            text_col.addWidget(self.line2)
            text_col.addWidget(self.line3)
            outer.addLayout(text_col, stretch=1)

        self._load_images()
        self.retranslate_ui()

    def _load_images(self) -> None:
        github = github_icon_path()
        if github is not None:
            self.github_button.setIcon(QIcon(str(github)))

        discord = discord_icon_path()
        if discord is not None:
            self.discord_button.setIcon(QIcon(str(discord)))

    def retranslate_ui(self) -> None:
        self.line1.setText(tr("settings.community_line1"))
        self.line2.setText(tr("settings.community_line2"))
        line3 = tr("settings.community_line3").strip()
        self.line3.setText(line3)
        self.line3.setVisible(bool(line3))
        self.github_button.setToolTip(tr("settings.community_github_tooltip"))
        self.discord_button.setToolTip(tr("settings.community_discord_tooltip"))

    def _open_github(self) -> None:
        QDesktopServices.openUrl(QUrl(GITHUB_REPO_URL))

    def _open_discord(self) -> None:
        QDesktopServices.openUrl(QUrl(DISCORD_INVITE_URL))