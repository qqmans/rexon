# Changelog

## v1.2.0

- Check for Rexon updates on startup (GitHub Releases); banner when a newer tag is available.
- Optional Discord Rich Presence while the game is running (settings toggle).
- News tab removed from the UI (Steam news code remains in the repo but is not loaded).
- Community block (free launcher notice, Discord, GitHub repo link) in the sidebar footer, not in Settings.
- Startup: cancelling the versions-folder dialog exits without game detection, disk scans, or update check; cleaner shutdown (Discord presence, workers).
- Add-version manifest probe: cooperative cancel kills DepotDownloader; stdout drained to avoid pipe deadlock.
- Copy and i18n polish (RU/EN); assorted stability fixes from v1.1.x.

## v1.1.0

- DepotDownloader 3.4.0 is no longer bundled: Rexon downloads it from the official GitHub release on first use, verifies SHA-256, and installs it under `%APPDATA%\RoNLauncher\tools\DepotDownloader\`.
- Settings: show DepotDownloader path and **Re-download**.
- User-added depot versions (manifest check), remove/hide versions, settings layout and version list polish.

## v1.0.0: first public release

- Version list from `versions.json`; download via DepotDownloader with integrated log or optional console window.
- Steam login, password prompt, Steam Guard code, and Steam mobile confirmation.
- Launch depot installs with DirectX 11 or DirectX 12; optional launch from detected Steam library copy.
- Delete downloaded versions; disk free/total display and cached folder sizes.
- Profiles: version, render API, launch arguments, enabled mods.
- Mods: enable/disable `.pak` files; install from `.zip`, `.7z`, `.rar`, `.pak` (drag & drop).
- Config backup and restore (`Engine.ini`, `GameUserSettings.ini`), up to 10 backups.
- Official Steam news feed for Ready or Not.
- Russian and English UI; dark theme; persisted window and UI state (SQLite).
- Steam session housekeeping: mobile guard option, stable login id, “Forget Steam login”.