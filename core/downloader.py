from __future__ import annotations

import re
import time
from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from core.console_worker import DownloadWorker
from core.depot_bootstrap import depot_downloader_exe
from core.i18n import tr
from core.install_paths import suggested_install_root
from core.versions import GameVersion

APP_ID = "1144200"


class DownloadState(Enum):
    IDLE = auto()
    RUNNING = auto()
    FINISHED_OK = auto()
    FINISHED_ERROR = auto()


@dataclass(slots=True)
class DownloadProgress:
    percent: int | None
    line: str


from core.depot_prompts import (
    PASSWORD_PROMPT_PATTERNS,
    STEAM_GUARD_CODE_PATTERNS,
    STEAM_MOBILE_CONFIRM_PATTERN,
)

PERCENT_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*%")
DOWNLOADED_FRACTION = re.compile(
    r"(\d+)\s*/\s*(\d+)",
    re.I,
)


_SPEED_EMA_ALPHA = 0.35


@dataclass(slots=True)
class DownloadTransferStats:
    percent: int
    done_bytes: int
    total_bytes: int
    speed_bytes_per_sec: float


class DepotDownloaderService(QObject):
    log_line = Signal(str)
    progress = Signal(int)
    transfer_stats = Signal(object)
    steam_guard_required = Signal()
    steam_mobile_confirm = Signal()
    password_required = Signal()
    auth_submitted = Signal()
    state_changed = Signal(DownloadState)
    error = Signal(str)

    def __init__(self, project_root: Path, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._project_root = project_root
        self._worker: DownloadWorker | None = None
        self._awaiting_password = False
        self._awaiting_steam_guard = False
        self._current_version: GameVersion | None = None
        self._cancel_requested = False
        self._mobile_confirm_notified = False
        self._prefer_mobile_guard = False
        self._mobile_prompt_at: float | None = None
        self._integrated_mode = True
        self._transfer_done = 0
        self._transfer_total = 0
        self._speed_last_bytes = 0
        self._speed_last_at: float | None = None
        self._speed_ema: float | None = None
        self._pending_password: str | None = None
        self._output_watchdog: QTimer | None = None
        self._stdout_seen = False

    def depot_downloader_path(self) -> Path:
        return depot_downloader_exe()

    def is_running(self) -> bool:
        if self._worker is not None and self._worker.is_busy():
            return True
        return False

    def _build_args(
        self,
        version: GameVersion,
        username: str,
        target_dir: Path,
        *,
        mobile_steam_guard: bool,
        login_id: int,
    ) -> list[str]:
        args = [
            "-app",
            APP_ID,
            "-depot",
            version.depot_id,
            "-manifest",
            version.manifest_id,
            "-username",
            username,
            "-loginid",
            str(login_id),
            "-dir",
            str(target_dir),
            "-remember-password",
        ]
        if not mobile_steam_guard:
            args.append("-no-mobile")
        return args

    def start(
        self,
        version: GameVersion,
        username: str,
        password: str | None = None,
        install_root: Path | None = None,
        mobile_steam_guard: bool = True,
        use_console_window: bool = False,
        login_id: int | None = None,
    ) -> None:
        if self.is_running():
            self.error.emit(tr("downloader.already_running"))
            return

        exe = self.depot_downloader_path()
        if not exe.is_file():
            self.error.emit(tr("downloader.missing_exe", path=str(exe)))
            return

        root = install_root or suggested_install_root()
        target_dir = root / version.name
        try:
            target_dir.resolve().relative_to(root.resolve())
        except ValueError:
            self.error.emit(tr("downloader.path_outside_root"))
            return
        if login_id is None or login_id <= 0:
            login_id = 1
        secret = (password or "").strip()
        self._pending_password = secret if secret else None
        args = self._build_args(
            version,
            username,
            target_dir,
            mobile_steam_guard=mobile_steam_guard,
            login_id=login_id,
        )

        self._integrated_mode = not use_console_window
        self._prefer_mobile_guard = mobile_steam_guard
        self._current_version = version
        self._cancel_requested = False
        self._awaiting_password = False
        self._awaiting_steam_guard = False
        self._mobile_confirm_notified = False
        self._mobile_prompt_at = None
        self._reset_transfer_stats()

        self.log_line.emit(tr("downloader.starting", path=str(target_dir)))
        self.state_changed.emit(DownloadState.RUNNING)
        self._stdout_seen = False
        self._stop_output_watchdog()
        self._output_watchdog = QTimer(self)
        self._output_watchdog.setSingleShot(True)
        self._output_watchdog.timeout.connect(self._on_output_watchdog)
        self._output_watchdog.start(30_000)

        worker = DownloadWorker(self)
        worker.configure(
            str(exe),
            args,
            str(exe.parent),
            use_new_console=use_console_window,
        )
        worker.output_line.connect(self._on_worker_line)
        worker.finished_with_code.connect(self._on_worker_finished)
        self._worker = worker

        if use_console_window:
            self.log_line.emit(tr("downloader.console_mode"))
        else:
            self.log_line.emit(tr("downloader.integrated_mode"))

        worker.start()

    def send_stdin_line(self, text: str) -> bool:
        if not self.is_running() or self._worker is None:
            return False
        sent = self._worker.write_stdin(text)
        if not sent:
            return False
        if self._awaiting_password and sent:
            self._awaiting_password = False
            self.log_line.emit(tr("downloader.password_sent"))
            self.auth_submitted.emit()
        if self._awaiting_steam_guard and sent:
            self._awaiting_steam_guard = False
            self.log_line.emit(tr("downloader.guard_sent"))
            self.auth_submitted.emit()
        return sent

    def cancel(self) -> None:
        if not self.is_running():
            return
        self._cancel_requested = True
        self._awaiting_password = False
        self._awaiting_steam_guard = False
        self._pending_password = None
        self._stop_output_watchdog()
        if self._worker is not None:
            self._worker.kill_process()
        self.log_line.emit(tr("downloader.cancelled"))

    def shutdown(self, timeout_ms: int = 5000) -> None:
        worker = self._worker
        if worker is None:
            return
        if self.is_running() or worker.isRunning():
            self.cancel()
            worker.wait(timeout_ms)
        if self._worker is worker:
            self._worker = None

    def _stop_output_watchdog(self) -> None:
        if self._output_watchdog is not None:
            self._output_watchdog.stop()

    def _on_output_watchdog(self) -> None:
        if self._cancel_requested or not self.is_running():
            return
        if self._stdout_seen:
            return
        self.log_line.emit(tr("downloader.no_output_timeout"))

    def _on_worker_line(self, line: str) -> None:
        if not line:
            return
        self._stdout_seen = True
        self._stop_output_watchdog()
        self._handle_line(line)

    def _try_send_pending_password(self) -> bool:
        if not self._pending_password:
            return False
        if self.send_stdin_line(self._pending_password):
            self._pending_password = None
            return True
        return False

    def _on_worker_finished(self, exit_code: int) -> None:
        self._stop_output_watchdog()
        self._worker = None
        self._pending_password = None
        if self._cancel_requested:
            self._cancel_requested = False
            self.state_changed.emit(DownloadState.FINISHED_ERROR)
            self._current_version = None
            return
        self._reset_transfer_stats()
        if exit_code == 0:
            self.progress.emit(100)
            self.log_line.emit(tr("downloader.finished_ok"))
            self.state_changed.emit(DownloadState.FINISHED_OK)
        else:
            self.log_line.emit(tr("downloader.exit_code", code=exit_code))
            self.state_changed.emit(DownloadState.FINISHED_ERROR)
        self._current_version = None

    def _is_auth_prompt_line(self, line: str) -> bool:
        if STEAM_MOBILE_CONFIRM_PATTERN.search(line):
            return True
        if any(pattern.search(line) for pattern in STEAM_GUARD_CODE_PATTERNS):
            return True
        if any(pattern.search(line) for pattern in PASSWORD_PROMPT_PATTERNS):
            return True
        return False

    def _handle_line(self, line: str) -> None:
        if not (self._cancel_requested and self._is_auth_prompt_line(line)):
            self.log_line.emit(line)
        self._parse_progress(line)
        if self._integrated_mode:
            self._detect_prompts(line)

    def _reset_transfer_stats(self) -> None:
        self._transfer_done = 0
        self._transfer_total = 0
        self._speed_last_bytes = 0
        self._speed_last_at = None
        self._speed_ema = None

    def _emit_transfer_stats(self, percent: int) -> None:
        speed = self._speed_ema or 0.0
        self.transfer_stats.emit(
            DownloadTransferStats(
                percent=percent,
                done_bytes=self._transfer_done,
                total_bytes=self._transfer_total,
                speed_bytes_per_sec=speed,
            )
        )

    def _update_byte_progress(self, done: int, total: int) -> None:
        if total <= 0:
            return
        self._transfer_done = done
        self._transfer_total = total
        now = time.monotonic()
        if self._speed_last_at is not None and done >= self._speed_last_bytes:
            elapsed = now - self._speed_last_at
            if elapsed >= 0.12:
                instant = (done - self._speed_last_bytes) / elapsed
                if self._speed_ema is None:
                    self._speed_ema = instant
                else:
                    alpha = _SPEED_EMA_ALPHA
                    self._speed_ema = alpha * instant + (1 - alpha) * self._speed_ema
                self._speed_last_bytes = done
                self._speed_last_at = now
        else:
            self._speed_last_bytes = done
            self._speed_last_at = now
        percent = min(100, int(done * 100 / total))
        self.progress.emit(percent)
        self._emit_transfer_stats(percent)

    def _parse_progress(self, line: str) -> None:
        frac = DOWNLOADED_FRACTION.search(line)
        if frac:
            self._update_byte_progress(int(frac.group(1)), int(frac.group(2)))
            return
        match = PERCENT_PATTERN.search(line)
        if match:
            value = min(100, max(0, int(float(match.group(1)))))
            self.progress.emit(value)
            self._emit_transfer_stats(value)

    def _detect_prompts(self, line: str) -> None:
        if self._cancel_requested:
            return
        if self._worker is not None and not self._worker.is_busy():
            return
        if STEAM_MOBILE_CONFIRM_PATTERN.search(line):
            if not self._mobile_confirm_notified:
                self._mobile_confirm_notified = True
                self._mobile_prompt_at = time.monotonic()
                self.steam_mobile_confirm.emit()
            return
        if any(p.search(line) for p in STEAM_GUARD_CODE_PATTERNS):
            lowered = line.lower()
            if self._prefer_mobile_guard and self._mobile_confirm_notified and self._mobile_prompt_at:
                elapsed = time.monotonic() - self._mobile_prompt_at
                retry = "incorrect" in lowered or "previous 2-factor" in lowered
                if elapsed < 180 and not retry:
                    if not self._integrated_mode:
                        self.log_line.emit(tr("downloader.wait_mobile"))
                    return
            if "protected by steam guard" in lowered:
                return
            if not self._awaiting_steam_guard:
                self._awaiting_steam_guard = True
                self.steam_guard_required.emit()
            return
        if any(p.search(line) for p in PASSWORD_PROMPT_PATTERNS):
            if not self._awaiting_password:
                self._awaiting_password = True
            if self._try_send_pending_password():
                self._awaiting_password = False
                return
            self.password_required.emit()