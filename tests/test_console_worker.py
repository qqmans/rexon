from __future__ import annotations

import sys
import time

from core.console_worker import DownloadWorker

_PROMPT_SCRIPT = """
import sys
sys.stdout.write('Enter account password for "x": ')
sys.stdout.flush()
line = sys.stdin.readline()
print("GOT_LEN=" + str(len(line.strip())), flush=True)
"""

_SPLIT_PROMPT_SCRIPT = """
import sys
import time
sys.stdout.write("Enter account pass")
sys.stdout.flush()
time.sleep(0.05)
sys.stdout.write('word for "x": ')
sys.stdout.flush()
line = sys.stdin.readline()
print("GOT_LEN=" + str(len(line.strip())), flush=True)
"""


def _spin_until(qapp, predicate, timeout: float) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        qapp.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def test_password_prompt_without_newline(qapp, tmp_path) -> None:
    lines: list[str] = []
    worker = DownloadWorker()
    worker.output_line.connect(lines.append)
    worker.configure(
        sys.executable,
        ["-c", _PROMPT_SCRIPT],
        str(tmp_path),
        use_new_console=False,
    )
    worker.start()

    assert _spin_until(
        qapp,
        lambda: any("Enter account password" in line for line in lines),
        1.0,
    )
    assert worker.write_stdin("secret")
    assert _spin_until(
        qapp,
        lambda: any("GOT_LEN=6" in line for line in lines),
        2.0,
    )
    worker.wait(5000)


def test_password_prompt_split_across_chunks(qapp, tmp_path) -> None:
    lines: list[str] = []
    worker = DownloadWorker()
    worker.output_line.connect(lines.append)
    worker.configure(
        sys.executable,
        ["-c", _SPLIT_PROMPT_SCRIPT],
        str(tmp_path),
        use_new_console=False,
    )
    worker.start()

    assert _spin_until(
        qapp,
        lambda: any("Enter account password" in line for line in lines),
        2.0,
    )
    assert worker.write_stdin("secret")
    assert _spin_until(
        qapp,
        lambda: any("GOT_LEN=6" in line for line in lines),
        2.0,
    )
    worker.wait(5000)