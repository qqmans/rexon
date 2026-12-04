from __future__ import annotations

import subprocess
import sys
import time

READY_OR_NOT_IMAGE_NAMES = (
    "ReadyOrNot.exe",
    "ReadyOrNotSteam-Win64-Shipping.exe",
)


def _windows_process_images() -> set[str]:
    result = subprocess.run(
        ["tasklist", "/FO", "CSV", "/NH"],
        capture_output=True,
        text=True,
        encoding="oem",
        errors="replace",
        check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    names: set[str] = set()
    for line in result.stdout.splitlines():
        if not line.strip():
            continue
        image = line.split(",", 1)[0].strip().strip('"')
        if image:
            names.add(image)
    return names


def is_ready_or_not_running() -> bool:
    if sys.platform != "win32":
        return False
    running = _windows_process_images()
    return any(name in running for name in READY_OR_NOT_IMAGE_NAMES)


def wait_until_game_stopped(timeout_seconds: float = 30.0) -> bool:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        if not is_ready_or_not_running():
            return True
        time.sleep(0.5)
    return not is_ready_or_not_running()