from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum, auto
from pathlib import Path

from core.depot_prompts import buffer_may_contain_depot_prompt
from core.downloader import APP_ID
from core.version_catalog import builtin_manifest_ids, load_builtin_versions
from core.version_store import insert_user_version, list_user_versions
RON_DEPOT_ID = "1144201"
STEAMDB_MANIFESTS_URL = "https://steamdb.info/depot/1144201/manifests/"
MANIFEST_PROBE_LOGIN_ID = 2

MANIFEST_ID_PATTERN = re.compile(r"^\d+$")
FILE_COUNT_PATTERN = re.compile(r"Total number of files\s*:\s*(\d+)", re.I)
BYTES_ON_DISK_PATTERN = re.compile(r"Total bytes on disk\s*:\s*(\d+)", re.I)

MANIFEST_NOT_FOUND_PATTERNS = (
    re.compile(r"unable to download manifest", re.I),
    re.compile(r"manifest.*not found", re.I),
    re.compile(r"no manifest", re.I),
    re.compile(r"invalid manifest", re.I),
    re.compile(r"failed to get manifest", re.I),
)

LOGIN_FAILURE_PATTERNS = (
    re.compile(r"invalid password", re.I),
    re.compile(r"account logon denied", re.I),
    re.compile(r"failed to authenticate", re.I),
    re.compile(r"login failure", re.I),
    re.compile(r"access denied", re.I),
    re.compile(r"no subscription", re.I),
)


class ManifestCheckFailureKind(Enum):
    LOGIN = auto()
    MANIFEST = auto()
    OUTPUT = auto()
    MISSING_EXE = auto()


@dataclass(frozen=True, slots=True)
class ManifestStats:
    file_count: int
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ManifestCheckResult:
    ok: bool
    stats: ManifestStats | None = None
    failure_kind: ManifestCheckFailureKind | None = None
    message_key: str = ""
    message_args: dict[str, object] | None = None


@dataclass(frozen=True, slots=True)
class UserVersionAddRequest:
    manifest_id: str
    name: str
    release_date: str
    size_bytes: int
    file_count: int


def normalize_manifest_id(raw: str) -> str | None:
    text = raw.strip()
    if not text or not MANIFEST_ID_PATTERN.fullmatch(text):
        return None
    return text


_INVALID_VERSION_CHARS = frozenset('\\/:*?"<>|')
_WINDOWS_RESERVED_NAMES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


def _is_windows_reserved_name(name: str) -> bool:
    token = name.split(".", 1)[0].strip().rstrip(". ").upper()
    return token in _WINDOWS_RESERVED_NAMES


def validate_version_name(raw: str) -> str | None:
    text = raw.strip()
    if not text:
        return None
    if text in (".", ".."):
        return None
    if text.endswith(".") or text.endswith(" "):
        return None
    if any(char in _INVALID_VERSION_CHARS for char in text):
        return None
    if _is_windows_reserved_name(text):
        return None
    return text


def build_manifest_probe_args(
    manifest_id: str,
    username: str,
    install_dir: Path,
) -> list[str]:
    return [
        "-app",
        APP_ID,
        "-depot",
        RON_DEPOT_ID,
        "-manifest",
        manifest_id,
        "-manifest-only",
        "-username",
        username,
        "-loginid",
        str(MANIFEST_PROBE_LOGIN_ID),
        "-dir",
        str(install_dir),
        "-remember-password",
    ]


def manifest_dump_path(install_dir: Path, manifest_id: str) -> Path:
    return install_dir / f"manifest_{RON_DEPOT_ID}_{manifest_id}.txt"


def parse_manifest_dump_text(text: str) -> ManifestStats | None:
    file_match = FILE_COUNT_PATTERN.search(text)
    size_match = BYTES_ON_DISK_PATTERN.search(text)
    if file_match is None or size_match is None:
        return None
    return ManifestStats(
        file_count=int(file_match.group(1)),
        size_bytes=int(size_match.group(1)),
    )


def _line_indicates_login_failure(line: str) -> bool:
    if any(pattern.search(line) for pattern in LOGIN_FAILURE_PATTERNS):
        return True
    return buffer_may_contain_depot_prompt(line)


def _line_indicates_manifest_failure(line: str) -> bool:
    return any(pattern.search(line) for pattern in MANIFEST_NOT_FOUND_PATTERNS)


def analyze_manifest_probe_output(
    *,
    exit_code: int,
    lines: list[str],
    work_dir: Path,
    manifest_id: str,
) -> ManifestCheckResult:
    if exit_code == -1:
        return ManifestCheckResult(
            ok=False,
            failure_kind=ManifestCheckFailureKind.OUTPUT,
            message_key="add_version.probe_timeout",
        )
    for line in lines:
        if _line_indicates_login_failure(line):
            return ManifestCheckResult(
                ok=False,
                failure_kind=ManifestCheckFailureKind.LOGIN,
                message_key="add_version.check_failed_login",
            )
        if _line_indicates_manifest_failure(line):
            return ManifestCheckResult(
                ok=False,
                failure_kind=ManifestCheckFailureKind.MANIFEST,
                message_key="add_version.check_failed_manifest",
            )

    dump = manifest_dump_path(work_dir, manifest_id)
    if dump.is_file():
        stats = parse_manifest_dump_text(dump.read_text(encoding="utf-8", errors="replace"))
        if stats is not None:
            return ManifestCheckResult(ok=True, stats=stats)

    combined = "\n".join(lines)
    stats = parse_manifest_dump_text(combined)
    if stats is not None:
        return ManifestCheckResult(ok=True, stats=stats)

    if exit_code != 0:
        return ManifestCheckResult(
            ok=False,
            failure_kind=ManifestCheckFailureKind.MANIFEST,
            message_key="add_version.check_failed_manifest",
        )

    return ManifestCheckResult(
        ok=False,
        failure_kind=ManifestCheckFailureKind.OUTPUT,
        message_key="add_version.check_failed_output",
    )


_MANIFEST_PROBE_TIMEOUT_SEC = 180.0
_POST_KILL_WAIT_SEC = 5.0


def _kill_probe_process(proc: subprocess.Popen[bytes]) -> None:
    proc.kill()
    try:
        proc.communicate(timeout=_POST_KILL_WAIT_SEC)
    except subprocess.TimeoutExpired:
        pass


def _start_probe_stdout_reader(
    proc: subprocess.Popen[bytes],
) -> tuple[list[str], threading.Thread]:
    lines: list[str] = []

    def _reader() -> None:
        stream = proc.stdout
        if stream is None:
            return
        for raw in iter(stream.readline, b""):
            line = raw.decode("utf-8", errors="replace").rstrip("\r")
            if line.strip():
                lines.append(line)

    thread = threading.Thread(target=_reader, name="manifest-probe-stdout", daemon=True)
    thread.start()
    return lines, thread


def run_manifest_probe_subprocess(
    exe: Path,
    args: list[str],
    *,
    cwd: Path,
    cancel_event: threading.Event | None = None,
) -> tuple[int, list[str]]:
    proc = subprocess.Popen(
        [str(exe), *args],
        cwd=str(cwd),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    lines, reader = _start_probe_stdout_reader(proc)
    deadline = time.monotonic() + _MANIFEST_PROBE_TIMEOUT_SEC
    while proc.poll() is None:
        if cancel_event is not None and cancel_event.is_set():
            _kill_probe_process(proc)
            reader.join(timeout=_POST_KILL_WAIT_SEC)
            return -2, []
        if time.monotonic() >= deadline:
            _kill_probe_process(proc)
            reader.join(timeout=_POST_KILL_WAIT_SEC)
            return -1, []
        time.sleep(0.25)
    reader.join(timeout=_POST_KILL_WAIT_SEC)
    code = proc.returncode if proc.returncode is not None else 0
    return code, lines


def create_manifest_probe_workdir() -> Path:
    return Path(tempfile.mkdtemp(prefix="rexon-manifest-"))


def cleanup_manifest_probe_workdir(work_dir: Path) -> None:
    if work_dir.is_dir():
        shutil.rmtree(work_dir, ignore_errors=True)


def collect_manifest_ids_from_catalog(
    versions_json: Path,
    db_path: Path | None,
) -> set[str]:
    ids: set[str] = set()
    if versions_json.is_file():
        builtin = load_builtin_versions(versions_json)
        ids |= builtin_manifest_ids(builtin)
    for version in list_user_versions(db_path):
        ids.add(version.manifest_id)
    return ids


def is_duplicate_manifest_id(
    manifest_id: str,
    *,
    versions_json: Path,
    db_path: Path | None,
) -> bool:
    return manifest_id in collect_manifest_ids_from_catalog(versions_json, db_path)


def save_user_added_version(
    request: UserVersionAddRequest,
    *,
    db_path: Path | None,
) -> None:
    added_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    insert_user_version(
        name=request.name,
        manifest_id=request.manifest_id,
        release_date=request.release_date,
        depot_id=RON_DEPOT_ID,
        size_bytes=request.size_bytes,
        file_count=request.file_count,
        added_at=added_at,
        notes="",
        db_path=db_path,
    )

