from __future__ import annotations

import codecs
import queue
import subprocess
import threading

from PySide6.QtCore import QThread, Signal

from core.depot_prompts import buffer_may_contain_depot_prompt


class DownloadWorker(QThread):
    output_line = Signal(str)
    finished_with_code = Signal(int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._proc: subprocess.Popen[bytes] | None = None
        self._executable = ""
        self._args: list[str] = []
        self._cwd = ""
        self._use_new_console = False
        self._line_buffer = ""
        self._partial_prompt_emitted = False
        self._stdin_queue: queue.Queue[str | None] = queue.Queue()
        self._stdout_decoder: codecs.IncrementalDecoder | None = None

    def configure(
        self,
        executable: str,
        args: list[str],
        cwd: str,
        *,
        use_new_console: bool,
    ) -> None:
        self._executable = executable
        self._args = args
        self._cwd = cwd
        self._use_new_console = use_new_console
        self._line_buffer = ""
        self._partial_prompt_emitted = False
        self._stdout_decoder = None
        while not self._stdin_queue.empty():
            try:
                self._stdin_queue.get_nowait()
            except queue.Empty:
                break

    def _reset_stdout_decoder(self) -> None:
        self._stdout_decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")

    def _decode_stdout_bytes(self, chunk: bytes, *, final: bool = False) -> str:
        if self._stdout_decoder is None:
            self._reset_stdout_decoder()
        return self._stdout_decoder.decode(chunk, final=final)

    def _feed_stdout_bytes(self, chunk: bytes) -> None:
        text = self._decode_stdout_bytes(chunk)
        if text:
            self._feed_stdout_chunk(text)

    def _feed_stdout_chunk(self, chunk: str) -> None:
        self._line_buffer += chunk
        while "\n" in self._line_buffer:
            line, self._line_buffer = self._line_buffer.split("\n", 1)
            self.output_line.emit(line.rstrip("\r"))
            self._partial_prompt_emitted = False
        if self._line_buffer and not self._partial_prompt_emitted:
            if buffer_may_contain_depot_prompt(self._line_buffer):
                self.output_line.emit(self._line_buffer.rstrip("\r"))
                self._partial_prompt_emitted = True

    def _drain_stdout(self) -> None:
        if self._proc is None or self._proc.stdout is None:
            return
        while True:
            chunk = self._proc.stdout.read(4096)
            if not chunk:
                break
            self._feed_stdout_bytes(chunk)
        remainder = self._decode_stdout_bytes(b"", final=True)
        if remainder:
            self._feed_stdout_chunk(remainder)
        if self._line_buffer.strip():
            self.output_line.emit(self._line_buffer.rstrip("\r"))
            self._line_buffer = ""
            self._partial_prompt_emitted = False

    def _stdout_pump(self) -> None:
        if self._proc is None or self._proc.stdout is None:
            return
        while self._proc.poll() is None:
            try:
                chunk = self._proc.stdout.read(4096)
            except OSError:
                break
            if chunk:
                self._feed_stdout_bytes(chunk)
            elif self._proc.poll() is not None:
                break
        self._drain_stdout()

    def _write_stdin_now(self, text: str) -> bool:
        if self._proc is None or self._proc.stdin is None:
            return False
        if self._proc.poll() is not None:
            return False
        payload = text.rstrip("\r\n")
        if not payload:
            return False
        try:
            self._proc.stdin.write((payload + "\n").encode("utf-8"))
            self._proc.stdin.flush()
        except OSError:
            return False
        return True

    def _flush_stdin_queue(self) -> None:
        while True:
            try:
                item = self._stdin_queue.get_nowait()
            except queue.Empty:
                break
            if item is None:
                continue
            self._write_stdin_now(item)

    def run(self) -> None:
        code = -1
        pump: threading.Thread | None = None
        try:
            if self._use_new_console:
                self._proc = subprocess.Popen(
                    [self._executable, *self._args],
                    cwd=self._cwd,
                    creationflags=subprocess.CREATE_NEW_CONSOLE,
                )
                code = self._proc.wait()
            else:
                self._reset_stdout_decoder()
                self._proc = subprocess.Popen(
                    [self._executable, *self._args],
                    cwd=self._cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.PIPE,
                    bufsize=0,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                pump = threading.Thread(target=self._stdout_pump, daemon=True)
                pump.start()
                while self._proc.poll() is None:
                    try:
                        pending = self._stdin_queue.get(timeout=0.05)
                    except queue.Empty:
                        continue
                    if pending is not None:
                        self._write_stdin_now(pending)
                self._flush_stdin_queue()
                code = self._proc.wait()
                if pump.is_alive():
                    pump.join(timeout=2.0)
        except Exception as exc:
            code = -1
            self.output_line.emit(str(exc))
        finally:
            if pump is not None and pump.is_alive():
                pump.join(timeout=1.0)
        self.finished_with_code.emit(code)

    def write_stdin(self, text: str) -> bool:
        if not text or not text.strip():
            return False
        self._stdin_queue.put(text)
        return True

    def kill_process(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            self._proc.kill()

    def is_busy(self) -> bool:
        if self._proc is None:
            return self.isRunning()
        return self._proc.poll() is None


ConsoleDownloadWorker = DownloadWorker