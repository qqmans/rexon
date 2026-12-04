from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from core.i18n import set_locale
from core.paths import app_root
from core.settings import AppSettings
from ui.branding import app_window_icon
from ui.theme import apply_theme
from ui.main_window import MainWindow


def main() -> int:
    project_root = app_root()
    app = QApplication(sys.argv)
    app.setApplicationName("Rexon")
    app.setOrganizationName("Rexon")

    settings = AppSettings()
    set_locale(settings.language())
    apply_theme(app, settings.theme())

    window_icon = app_window_icon()
    if not window_icon.isNull():
        app.setWindowIcon(window_icon)

    window = MainWindow(project_root, settings=settings, app=app)
    if window.startup_cancelled:
        window.finalize_shutdown(save_ui=False)
        return 0
    if not window_icon.isNull():
        window.setWindowIcon(window_icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())