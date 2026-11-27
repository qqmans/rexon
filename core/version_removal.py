from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from pathlib import Path

from core.game_process import is_ready_or_not_running
from core.installs import delete_version_folder, version_directory
from core.version_catalog import is_builtin_version
from core.version_store import delete_user_version, hide_manifest, is_user_version
from core.versions import GameVersion


class RemovalBlockReason(Enum):
    DOWNLOADING = auto()
    GAME_RUNNING = auto()


@dataclass(frozen=True, slots=True)
class RemovalResult:
    ok: bool
    message_key: str = ""
    message_args: dict[str, object] | None = None


class RemoveScope(Enum):
    LIST_ONLY = auto()
    LIST_AND_FILES = auto()


def version_folder_for_removal(install_root: Path, version_name: str) -> Path:
    root = install_root.resolve()
    folder = version_directory(root, version_name).resolve()
    if folder == root:
        raise ValueError("version folder must not be the install root")
    try:
        folder.relative_to(root)
    except ValueError as exc:
        raise ValueError("version folder must be inside the install root") from exc
    return folder


def delete_version_files(install_root: Path, version_name: str) -> bool:
    folder = version_folder_for_removal(install_root, version_name)
    if not folder.is_dir():
        return False
    delete_version_folder(folder)
    return True


def removal_blocked(
    *,
    target_root: Path,
    downloading_root: Path | None,
    downloader_running: bool,
    last_launch_root: Path | None,
) -> RemovalBlockReason | None:
    if downloader_running and downloading_root is not None:
        if target_root.resolve() == downloading_root.resolve():
            return RemovalBlockReason.DOWNLOADING
    if is_ready_or_not_running() and last_launch_root is not None:
        if target_root.resolve() == last_launch_root.resolve():
            return RemovalBlockReason.GAME_RUNNING
    return None


def remove_version_from_catalog(
    version: GameVersion,
    *,
    builtin: list[GameVersion],
    scope: RemoveScope,
    install_root: Path,
    db_path: Path | None,
) -> RemovalResult:
    if scope == RemoveScope.LIST_AND_FILES:
        try:
            files_deleted = delete_version_files(install_root, version.name)
        except (OSError, ValueError) as exc:
            return RemovalResult(
                ok=False,
                message_key="remove.files_failed",
                message_args={"error": str(exc)},
            )
        if files_deleted:
            return RemovalResult(ok=True, message_key="remove.deleted_files_ok")
        return RemovalResult(ok=True, message_key="remove.no_files_on_disk")

    if is_builtin_version(version.manifest_id, builtin):
        hide_manifest(version.manifest_id, db_path)
        return RemovalResult(ok=True, message_key="remove.hidden_ok")

    if is_user_version(version.manifest_id, db_path):
        delete_user_version(version.manifest_id, db_path)
        return RemovalResult(ok=True, message_key="remove.deleted_ok")

    hide_manifest(version.manifest_id, db_path)
    return RemovalResult(ok=True, message_key="remove.hidden_ok")