from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal, Slot

from core.game_detect import LaunchTarget
from core.launch_flow import LaunchFlowResult, execute_launch
from core.mod_paks import VersionModPaths
from core.steam_license import SteamInstallInfo


class LaunchFlowWorker(QObject):
    finished = Signal(object)

    def __init__(
        self,
        target: LaunchTarget,
        install_info: SteamInstallInfo,
        *,
        sync_mods: bool,
        mod_paths: VersionModPaths | None,
        pak_ids: set[str],
        game_paks_dir: Path | None,
        import_appdata_vault: bool,
        render_api: str,
        launch_args: str,
    ) -> None:
        super().__init__()
        self._target = target
        self._install_info = install_info
        self._sync_mods = sync_mods
        self._mod_paths = mod_paths
        self._pak_ids = pak_ids
        self._game_paks_dir = game_paks_dir
        self._import_appdata_vault = import_appdata_vault
        self._render_api = render_api
        self._launch_args = launch_args

    @Slot()
    def run(self) -> None:
        try:
            result = execute_launch(
                self._target,
                self._install_info,
                sync_mods=self._sync_mods,
                mod_paths=self._mod_paths,
                pak_ids=self._pak_ids,
                game_paks_dir=self._game_paks_dir,
                import_appdata_vault=self._import_appdata_vault,
                render_api=self._render_api,
                launch_args=self._launch_args,
            )
        except Exception as exc:
            result = LaunchFlowResult(ok=False, user_message=str(exc))
        self.finished.emit(result)