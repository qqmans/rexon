from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core.i18n import tr
from ui.branding import DISCORD_INVITE_URL, discord_icon_path, logo_mark_path


class CommunityFooter(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SettingsCommunityFooter")

        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 16, 16, 16)
        outer.setSpacing(16)

        self.logo_label = QLabel()
        self.logo_label.setObjectName("CommunityFooterLogo")
        self.logo_label.setFixedSize(56, 56)
        self.logo_label.setScaledContents(True)
        outer.addWidget(self.logo_label, alignment=Qt.AlignmentFlag.AlignTop)

        text_col = QVBoxLayout()
        text_col.setSpacing(6)
        self.line1 = QLabel()
        self.line1.setWordWrap(True)
        self.line2 = QLabel()
        self.line2.setObjectName("CommunityFooterAccent")
        self.line2.setWordWrap(True)
        self.line3 = QLabel()
        self.line3.setWordWrap(True)
        text_col.addWidget(self.line1)
        text_col.addWidget(self.line2)
        text_col.addWidget(self.line3)
        outer.addLayout(text_col, stretch=1)

        self.discord_button = QPushButton()
        self.discord_button.setObjectName("DiscordLinkButton")
        self.discord_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.discord_button.setFlat(True)
        self.discord_button.clicked.connect(self._open_discord)
        outer.addWidget(self.discord_button, alignment=Qt.AlignmentFlag.AlignVCenter)

        self._load_images()
        self.retranslate_ui()

    def _load_images(self) -> None:
        mark = logo_mark_path()
        if mark is not None:
            pixmap = QPixmap(str(mark))
            if not pixmap.isNull():
                self.logo_label.setPixmap(
                    pixmap.scaled(
                        56,
                        56,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

        discord = discord_icon_path()
        if discord is not None:
            self.discord_button.setIcon(QIcon(str(discord)))
        self.discord_button.setFixedSize(72, 72)
        self.discord_button.setIconSize(QSize(56, 56))

    def retranslate_ui(self) -> None:
        self.line1.setText(tr("settings.community_line1"))
        self.line2.setText(tr("settings.community_line2"))
        self.line3.setText(tr("settings.community_line3"))
        self.discord_button.setToolTip(tr("settings.community_discord_tooltip"))

    def _open_discord(self) -> None:
        QDesktopServices.openUrl(QUrl(DISCORD_INVITE_URL))