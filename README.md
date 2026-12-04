# Rexon | Ready or Not Launcher

Rexon is a free, independent launcher for Ready or Not for downloading older game versions, managing mods, and switching between installations.

Built by a player, for the community.

**[Join the Discord community](https://discord.gg/JX9r46VEEq)**

*If Rexon is useful to you, a ⭐ on the repo helps others find it.*

## Features

- Download older game versions through Steam using DepotDownloader.
- Keep multiple game versions installed at once.
- Launch the game with DirectX 11 or DirectX 12.
- Install, enable and disable mods.
- Create custom game profiles.
- Back up and restore game configuration files.
- Track download progress and disk usage.
- English and Russian language support.

## Screenshots

![Versions](docs/screenshots/versions.png)
![Download](docs/screenshots/download.png)
![Mods](docs/screenshots/mods.png)
![Settings](docs/screenshots/settings.png)

## Download

Get the latest version from [GitHub Releases](https://github.com/qqmans/rexon/releases) or [Nexus](https://www.nexusmods.com/readyornot/mods/9435?tab=description)

1. Unzip the archive to any folder.
2. Run `Rexon.exe`.

Windows may show a SmartScreen warning because the app is not signed. Click **More info → Run anyway**.

## Requirements

- Windows 10 or 11.
- Ready or Not owned on **Steam**. The Epic Games Store version is not supported.
- **25+ GB of free disk space per game version** on the drive you pick on first launch (default suggestion: `RoN_versions` on the fixed disk with the most free space).

## Compatibility

Older game versions are intended for single-player and modding. They will most likely not work on official servers, and Rexon does not bypass anti-cheat systems.

## Steam account and privacy

Game downloads are handled through DepotDownloader using your own Steam account. Your Steam password is never stored by Rexon.

Saved sign-in sessions can be cleared through **Settings → Forget Steam login**.

Launcher settings are stored in `%APPDATA%\RoNLauncher`, separately from your game files.

Never share your Steam credentials or authentication files with anyone.

## Troubleshooting

- **A** `.rar` **mod won't install.** Install [UnRAR](https://www.rarlab.com/rar_add.htm) so `unrar.exe` is in your `PATH`, or repack the mod as `.zip`.
- **Antivirus flags the launcher.** This is a false positive common for unsigned apps built with PyInstaller. The full source code is available in this repository.
- **Anything else.** Ask in the [Discord server](https://discord.gg/JX9r46VEEq).

## Running from source

**Requirements:** Windows and Python 3.12+.

1. Clone or download this repository.
2. Install the dependencies:

```bash
pip install -r requirements.txt
```

3. Run the launcher (DepotDownloader is downloaded on first depot download):

```bash
python main.py
```

## Community and feedback

Rexon is a personal, non-commercial project that I develop in my spare time.

If you encounter a bug, need help or have an idea for a new feature, visit the Discord server. If you enjoy using Rexon, a star on GitHub or an endorsement on Nexus Mods helps the project.

## Credits

- [DepotDownloader](https://github.com/SteamRE/DepotDownloader) (GPL-2.0): on first depot download Rexon fetches it from the [official GitHub release](https://github.com/SteamRE/DepotDownloader/releases) (pinned version, checksum verified) into `%APPDATA%\RoNLauncher\tools\DepotDownloader\`. It is not bundled in Rexon archives or this repository.
- [PySide6](https://doc.qt.io/qtforpython/)

## Disclaimer

Rexon is an unofficial, independent and non-commercial project. It is not affiliated with or endorsed by VOID Interactive or Valve Corporation. Ready or Not is a trademark of its respective owners.

Rexon does not distribute game files. All downloads come from Steam through your own account. Buy the game to support the developers.

## License

MIT, see [LICENSE](LICENSE).

---

## На русском

Rexon: бесплатный неофициальный лаунчер для Ready or Not. Скачивание старых версий игры, моды, профили и запуск с DX11/DX12.

- Нужна купленная игра в **Steam**. Версия из Epic Games не поддерживается.
- Каждая версия занимает **25+ ГБ**.
- Старые версии работают только в одиночной игре и с модами. На официальных серверах, скорее всего, не заработают.
- Пароль Steam лаунчер не хранит.

Вопросы и баги пиши в [Discord](https://discord.gg/JX9r46VEEq).
