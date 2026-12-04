from __future__ import annotations

import threading
import asyncio
import logging
import time
import traceback
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal

from core.game_process import is_ready_or_not_running

logger = logging.getLogger(__name__)

LogCallback = Callable[[str], None]


class DiscordPresenceLogBridge(QObject):
    message = Signal(str)


_log_bridge: DiscordPresenceLogBridge | None = None


def attach_discord_log_bridge(bridge: DiscordPresenceLogBridge | None) -> None:
    global _log_bridge
    _log_bridge = bridge


DISCORD_APP_ID = "1576613081826590900"

DOWNLOAD_REXON_URL = "https://github.com/qqmans/rexon/releases"
REXON_DISCORD_URL = "https://discord.gg/JX9r46VEEq"

PRESENCE_BUTTONS = (
    {"label": "Download Rexon", "url": DOWNLOAD_REXON_URL},
    {"label": "Rexon Discord", "url": REXON_DISCORD_URL},
)

_GAME_WAIT_SECONDS = 600.0
_POLL_SECONDS = 1.0


def _emit(_log: LogCallback | None, message: str) -> None:
    logger.info(message)
    bridge = _log_bridge
    if bridge is not None:
        bridge.message.emit(message)


class DiscordPresenceController:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._enabled = True
        self._stop_event: threading.Event | None = None
        self._session_thread: threading.Thread | None = None
        self._session_id = 0

    def set_enabled(self, enabled: bool) -> None:
        with self._lock:
            self._enabled = enabled
            stop = self._stop_event
        if stop is not None:
            stop.set()

    def notify_game_launched(
        self,
        version_name: str,
        *,
        enabled: bool,
        log: LogCallback | None = None,
    ) -> None:
        _emit(log, f"Discord Rich Presence: notify_game_launched ({version_name!r})")
        if not enabled:
            _emit(log, "Discord Rich Presence: notify aborted — setting disabled")
            return
        text = version_name.strip()
        if not text:
            _emit(log, "Discord Rich Presence: notify aborted — empty version name")
            return

        with self._lock:
            if not self._enabled:
                _emit(
                    log,
                    "Discord Rich Presence: notify aborted — controller disabled",
                )
                return
            self._session_id += 1
            session_id = self._session_id
            if self._stop_event is not None:
                self._stop_event.set()
            stop = threading.Event()
            self._stop_event = stop

        _emit(log, "Discord Rich Presence: starting background session thread")
        thread = threading.Thread(
            target=self._run_session,
            args=(text, stop, log, session_id),
            name="discord-rich-presence",
            daemon=True,
        )
        with self._lock:
            self._session_thread = thread
        thread.start()

    def _wait_until_game_starts(self, stop: threading.Event) -> bool:
        deadline = time.monotonic() + _GAME_WAIT_SECONDS
        while not stop.is_set():
            if is_ready_or_not_running():
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(_POLL_SECONDS)
        return False

    def _run_session(
        self,
        version_name: str,
        stop: threading.Event,
        log: LogCallback | None,
        session_id: int,
    ) -> None:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        rpc = None
        should_clear = False
        presence_updated = False
        try:
            try:
                from pypresence import Presence
            except ImportError as exc:
                _emit(log, f"Discord Rich Presence: pypresence not installed ({exc})")
                return

            _emit(log, "Discord Rich Presence: connecting")
            rpc = Presence(DISCORD_APP_ID, loop=loop)
            rpc.connect()
            _emit(log, "Discord Rich Presence: connected")

            if not self._wait_until_game_starts(stop):
                _emit(log, "Discord Rich Presence: game process not detected in time")
                return

            rpc.update(
                details="Playing Ready or Not",
                state=f"Version: {version_name}",
                start=int(time.time()),
                large_image="ron_logo",
                large_text="Ready or Not",
                small_image="rexon_logo",
                small_text="Rexon launcher",
                buttons=list(PRESENCE_BUTTONS),
            )
            presence_updated = True
            _emit(log, "Discord Rich Presence: presence updated")

            clear_reason = self._wait_until_game_ends(stop, session_id)
            _emit(
                log,
                f"Discord Rich Presence: waiting ended ({clear_reason})",
            )
            should_clear = clear_reason in (
                "game_process_exited",
                "game_wait_timeout",
                "presence_disabled",
            )
            if should_clear:
                _emit(log, "Discord Rich Presence: clearing presence")
        except Exception:
            _emit(
                log,
                "Discord Rich Presence: session error:\n" + traceback.format_exc(),
            )
        finally:
            if rpc is not None:
                if should_clear and presence_updated:
                    try:
                        rpc.clear()  # type: ignore[union-attr]
                        _emit(log, "Discord Rich Presence: presence cleared")
                    except Exception as exc:
                        _emit(
                            log,
                            f"Discord Rich Presence: presence cleared failed ({exc})",
                        )
                self._close_rpc(rpc, log)
            try:
                loop.close()
            except Exception as exc:
                _emit(
                    log,
                    f"Discord Rich Presence: asyncio loop close failed ({exc})",
                )
            try:
                asyncio.set_event_loop(None)
            except Exception:
                pass

    def _wait_until_game_ends(self, stop: threading.Event, session_id: int) -> str:
        seen_running = False
        wait_deadline = time.monotonic() + _GAME_WAIT_SECONDS
        while not stop.is_set():
            if is_ready_or_not_running():
                seen_running = True
            elif seen_running:
                return "game_process_exited"
            elif time.monotonic() >= wait_deadline:
                return "game_wait_timeout"
            time.sleep(_POLL_SECONDS)
        with self._lock:
            if session_id != self._session_id:
                return "session_replaced"
        return "presence_disabled"

    @staticmethod
    def _close_rpc(rpc: object | None, log: LogCallback | None) -> None:
        if rpc is None:
            return
        try:
            rpc.close()  # type: ignore[union-attr]
            _emit(log, "Discord Rich Presence: close succeeded")
        except Exception as exc:
            _emit(log, f"Discord Rich Presence: close failed ({exc})")


_controller: DiscordPresenceController | None = None


def _controller_instance() -> DiscordPresenceController:
    global _controller
    if _controller is None:
        _controller = DiscordPresenceController()
    return _controller


def configure_presence(*, enabled: bool) -> None:
    _controller_instance().set_enabled(enabled)


def notify_game_launched(
    version_name: str,
    *,
    enabled: bool,
    log: LogCallback | None = None,
) -> None:
    _controller_instance().notify_game_launched(
        version_name,
        enabled=enabled,
        log=log,
    )