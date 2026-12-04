from __future__ import annotations

import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from core.manifest_probe import (
    ManifestCheckFailureKind,
    ManifestCheckResult,
    analyze_manifest_probe_output,
    build_manifest_probe_args,
    cleanup_manifest_probe_workdir,
    create_manifest_probe_workdir,
    run_manifest_probe_subprocess,
)


class ManifestProbeThread(QThread):
    finished = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._exe = Path()
        self._username = ""
        self._manifest_id = ""
        self._cancel = threading.Event()

    def configure(self, *, exe: Path, username: str, manifest_id: str) -> None:
        self._exe = exe
        self._username = username.strip()
        self._manifest_id = manifest_id.strip()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> None:
        work_dir = create_manifest_probe_workdir()
        try:
            if self._cancel.is_set():
                return
            if not self._exe.is_file():
                self.finished.emit(
                    ManifestCheckResult(
                        ok=False,
                        failure_kind=ManifestCheckFailureKind.MISSING_EXE,
                        message_key="downloader.missing_exe",
                        message_args={"path": str(self._exe)},
                    )
                )
                return
            args = build_manifest_probe_args(
                self._manifest_id,
                self._username,
                work_dir,
            )
            code, lines = run_manifest_probe_subprocess(
                self._exe,
                args,
                cwd=self._exe.parent,
                cancel_event=self._cancel,
            )
            if self._cancel.is_set():
                return
            result = analyze_manifest_probe_output(
                exit_code=code,
                lines=lines,
                work_dir=work_dir,
                manifest_id=self._manifest_id,
            )
            self.finished.emit(result)
        finally:
            cleanup_manifest_probe_workdir(work_dir)