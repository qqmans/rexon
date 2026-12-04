from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.game_detect import LaunchTarget
from core.i18n import tr
from core.installs import format_bytes, format_speed


class VersionCard(QFrame):
    clicked = Signal(object)
    download_clicked = Signal(object)
    delete_clicked = Signal(object)
    restore_clicked = Signal(object)
    open_folder_clicked = Signal(object)

    def __init__(self, target: LaunchTarget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._target = target
        self._status_key = ""
        self._hidden_listing = False
        self._user_added = False
        self.setObjectName("VersionCard")
        self.setProperty("selected", False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        top = QHBoxLayout()
        self.title_label = QLabel()
        self.title_label.setWordWrap(True)
        font = self.title_label.font()
        font.setPointSize(font.pointSize() + 1)
        font.setBold(True)
        self.title_label.setFont(font)
        top.addWidget(self.title_label, stretch=1)
        self.custom_label = QLabel()
        self.custom_label.setObjectName("CustomVersionBadge")
        self.custom_label.hide()
        top.addWidget(self.custom_label)
        self.status_label = QLabel()
        top.addWidget(self.status_label)
        layout.addLayout(top)

        self.date_label = QLabel()
        self.date_label.setObjectName("StatusMuted")
        layout.addWidget(self.date_label)

        self.notes_label = QLabel()
        self.notes_label.setWordWrap(True)
        self.notes_label.setObjectName("StatusMuted")
        layout.addWidget(self.notes_label)

        self.size_label = QLabel()
        self.size_label.setObjectName("StatusMuted")
        layout.addWidget(self.size_label)

        self.card_progress = QProgressBar()
        self.card_progress.setRange(0, 100)
        self.card_progress.setValue(0)
        self.card_progress.hide()
        layout.addWidget(self.card_progress)

        buttons = QHBoxLayout()
        self.download_button = QPushButton()
        self.download_button.clicked.connect(
            lambda: self.download_clicked.emit(self._target)
        )
        buttons.addWidget(self.download_button)

        self.open_button = QPushButton()
        self.open_button.clicked.connect(
            lambda: self.open_folder_clicked.emit(self._target)
        )
        buttons.addWidget(self.open_button)

        self.remove_button = QPushButton()
        self.remove_button.clicked.connect(self._emit_delete_clicked)
        buttons.addWidget(self.remove_button)

        self.restore_button = QPushButton()
        self.restore_button.hide()
        self.restore_button.clicked.connect(self._emit_restore_clicked)
        buttons.addWidget(self.restore_button)
        buttons.addStretch()
        layout.addLayout(buttons)

        self.retranslate_ui()
        self.refresh_state()

    def target(self) -> LaunchTarget:
        return self._target

    def retranslate_ui(self) -> None:
        self.download_button.setText(tr("card.download"))
        self.open_button.setText(tr("card.open_folder"))
        self.remove_button.setText(tr("card.remove"))
        self.restore_button.setText(tr("card.restore"))
        self.custom_label.setText(tr("card.custom"))
        if self._status_key == "downloading":
            self.status_label.setText(tr("card.downloading"))
        elif self._status_key:
            self.refresh_state()

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def set_size_text(self, text: str) -> None:
        self.size_label.setText(text)

    def set_download_progress(self, value: int | None) -> None:
        if value is None:
            self.card_progress.hide()
            return
        self.card_progress.show()
        self.card_progress.setValue(max(0, min(100, value)))

    def set_download_speed(self, speed_bps: float | None) -> None:
        if self._status_key != "downloading":
            return
        if speed_bps is None or speed_bps <= 0:
            self.status_label.setText(tr("card.downloading"))
            return
        self.status_label.setText(
            tr("card.downloading_speed", speed=format_speed(speed_bps))
        )

    def refresh_state(self) -> None:
        target = self._target
        self._status_key = ""
        if target.kind == "steam":
            self.title_label.setText(tr("card.steam_title"))
            self.date_label.setText(tr("card.steam_branch"))
            self.notes_label.setText(tr("card.steam_notes"))
            if target.executable is not None:
                self.status_label.setText(tr("card.installed"))
                self.status_label.setObjectName("StatusOk")
            elif target.installed:
                self.status_label.setText(tr("card.partial"))
                self.status_label.setObjectName("StatusMuted")
            else:
                self.status_label.setText(tr("card.not_downloaded"))
                self.status_label.setObjectName("StatusMuted")
            self.download_button.hide()
            self.remove_button.hide()
            self.restore_button.hide()
            self.open_button.setVisible(target.installed and target.root.is_dir())
            if not target.installed:
                self.size_label.setText("")
            return

        version = target.version
        assert version is not None
        self.title_label.setText(version.name)
        self.date_label.setText(
            tr("card.build_date", date=version.date, depot=version.depot_id)
        )
        self.notes_label.setText(version.notes or tr("card.no_description"))

        if target.executable is not None:
            self.status_label.setText(tr("card.installed"))
            self.status_label.setObjectName("StatusOk")
        elif target.installed:
            self.status_label.setText(tr("card.partial"))
            self.status_label.setObjectName("StatusMuted")
        else:
            self.status_label.setText(tr("card.not_downloaded"))
            self.status_label.setObjectName("StatusMuted")

        self.custom_label.setVisible(
            self._user_added and not self._hidden_listing and target.kind == "depot"
        )
        self.download_button.setVisible(not self._hidden_listing)
        self.remove_button.setVisible(not self._hidden_listing)
        self.restore_button.setVisible(self._hidden_listing)
        self.open_button.setVisible(target.installed and not self._hidden_listing)

    def set_hidden_listing(self, hidden: bool) -> None:
        self._hidden_listing = hidden
        self.setProperty("hiddenVersion", hidden)
        self.style().unpolish(self)
        self.style().polish(self)
        self.refresh_state()

    def set_user_added(self, user_added: bool) -> None:
        self._user_added = user_added
        self.custom_label.setVisible(user_added and not self._hidden_listing)

    def _emit_delete_clicked(self) -> None:
        self.delete_clicked.emit(self._target)

    def _emit_restore_clicked(self) -> None:
        self.restore_clicked.emit(self._target)

    def _click_targeted_button(self, event) -> QPushButton | None:
        widget = self.childAt(event.position().toPoint())
        while widget is not None and widget is not self:
            if isinstance(widget, QPushButton):
                return widget
            widget = widget.parentWidget()
        return None

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if self._click_targeted_button(event) is not None:
                super().mousePressEvent(event)
                return
            self.clicked.emit(self._target)
        super().mousePressEvent(event)

    def apply_size_bytes(self, size_bytes: int | None) -> None:
        if not self._target.installed or self._target.kind == "steam":
            return
        if size_bytes is None:
            self.set_size_text(tr("card.size_pending"))
        else:
            self.set_size_text(tr("card.size_value", size=format_bytes(size_bytes)))

    def set_downloading_status(self) -> None:
        self._status_key = "downloading"
        self.status_label.setText(tr("card.downloading"))
        self.status_label.setObjectName("StatusMuted")