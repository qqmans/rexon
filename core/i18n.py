from __future__ import annotations

from PySide6.QtCore import QObject, Signal

LOCALE_RU = "ru"
LOCALE_EN = "en"
DEFAULT_LOCALE = LOCALE_RU
SUPPORTED_LOCALES = (LOCALE_RU, LOCALE_EN)


def normalize_locale(raw: str | None) -> str:
    if not raw:
        return DEFAULT_LOCALE
    text = raw.strip().casefold()
    if text in ("ru", "rus", "russian", "рус", "русский"):
        return LOCALE_RU
    if text in ("en", "eng", "english", "англ", "английский"):
        return LOCALE_EN
    return DEFAULT_LOCALE


_STRINGS: dict[str, dict[str, str]] = {
    LOCALE_RU: {
        "app.title": "Rexon",
        "nav.versions": "Версии",
        "nav.mods": "Моды",
        "nav.profiles": "Профили",
        "nav.news": "Новости",
        "nav.backups": "Бэкапы",
        "nav.settings": "Настройки",
        "main.license_pending": "Лицензия: …",
        "main.recheck_license": "Проверить",
        "main.refresh_detection": "Обновить",
        "main.game_detecting": "Поиск установки…",
        "main.profile_none": "Профиль: —",
        "main.profile_named": "Профиль: {name}",
        "main.profile_no_active": "Профиль: без профиля",
        "main.version_label": "Версия:",
        "main.render_label": "Рендер:",
        "main.render_dx12": "DirectX 12",
        "main.render_dx11": "DirectX 11",
        "main.cancel": "Отмена",
        "main.download_speed_idle": "—",
        "main.download_wait_steam_app": (
            "Ожидание подтверждения в приложении Steam... ({seconds} с)"
        ),
        "main.download_fetching_manifest": "Получение манифеста... ({seconds} с)",
        "main.log_show": "Показать лог",
        "main.log_hide": "Скрыть лог",
        "main.play": "ИГРАТЬ",
        "main.launching": "Запуск…",
        "main.error_log": "Ошибка: {message}",
        "main.combo_steam": "Steam — основная",
        "main.license_checking": "Проверка лицензии Steam…",
        "main.license_ok": "Лицензия Steam: OK · {summary}",
        "main.license_fail": "Лицензия: {message}",
        "main.no_license_title": "Нет лицензии Steam",
        "main.no_license_body": "{message}\n\nДействие «{action}» запрещено.",
        "action.launch": "Запуск",
        "action.download": "Загрузка",
        "action.delete": "Удаление",
        "launch.game_running": (
            "Игра ещё запущена (или завершается после вылета EOS).\n"
            "Дождись закрытия в диспетчере задач, иначе моды не трогаем."
        ),
        "launch.missing_exe": "ReadyOrNot.exe не найден в выбранной depot-папке.",
        "launch.backup_failed": "Автобэкап конфигов: {error}",
        "launch.backup_removed": "Конфиг: удалён старый бэкап {backup_id}",
        "launch.backup_ok": "Автобэкап конфигов: {backup_id} ({files})",
        "launch.mods_path_missing": "Не удалось определить папку модов.",
        "launch.mods_for_target": "Моды: только для «{title}» → {path}",
        "launch.started_exe": "Запуск: {exe}",
        "launch.exe_not_found": "Исполняемый файл не найден: {path}",
        "config.localappdata_missing": "Переменная LOCALAPPDATA не задана",
        "game.manifest_line": "Manifest: {manifest_id}",
        "delete.wait_download": "Дождись окончания загрузки.",
        "delete.title": "Удалить версию",
        "delete.confirm": "Удалить папку?\n{path}\n({size})",
        "delete.size_pending": "вычисляется…",
        "delete.log_ok": "Версия удалена.",
        "backup.fail": "Не удалось создать бэкап — см. лог.",
        "backup.title": "Бэкап",
        "backup.restore_title": "Восстановление",
        "backup.close_game": "Закрой игру перед восстановлением конфигов.",
        "backup.restore_confirm": "Восстановить конфиг из бэкапа?\n{backup_id}",
        "profile.duplicate": "Профиль с таким именем уже есть.",
        "profile.select_first": "Выбери профиль в списке.",
        "profile.delete_title": "Удалить профиль",
        "profile.delete_confirm": "Удалить профиль «{name}»?",
        "profile.title": "Профиль",
        "download.need_login": "Нужен логин Steam.",
        "download.need_password_mobile": (
            "Во встроенном режиме для подтверждения в телефоне введи пароль."
        ),
        "download.need_password_or_session": (
            "Введи пароль — при запросе DepotDownloader он будет отправлен в stdin."
        ),
        "download.low_space_title": "Мало места на диске",
        "download.low_space_body": (
            "Свободно только {free} (рекомендуем ≥ {recommended}).\nПродолжить загрузку?"
        ),
        "download.pick_depot": "Выбери depot-версию (не Steam).",
        "download.title": "Загрузка",
        "download.steam_mobile_hint": (
            "Подтверди вход в приложении Steam на телефоне. Код вводить не нужно."
        ),
        "download.steam_mobile_log": ">>> Подтверди вход в приложении Steam (ожидание…)",
        "settings.title": "Настройки",
        "settings.steam_login": "Логин Steam:",
        "settings.steam_login_ph": "Логин для загрузки depot",
        "settings.steam_game_path": "Папка / exe Steam-сборки:",
        "settings.steam_game_path_ph": "Пусто — авто (steamapps/common…)",
        "settings.browse_game": "Обзор…",
        "settings.browse_steam_dialog": "Папка игры",
        "settings.browse_steam_exe": "ReadyOrNot.exe",
        "settings.install_root": "Папка версий:",
        "settings.browse": "Обзор…",
        "settings.language": "Язык:",
        "settings.lang.ru": "Русский",
        "settings.lang.en": "English",
        "settings.depot_section": "Загрузка depot (DepotDownloader)",
        "settings.depot_path": "Путь DepotDownloader:",
        "settings.depot_redownload": "Загрузить снова",
        "settings.mobile_guard": "Подтверждать вход в приложении Steam (без кода)",
        "depot_bootstrap.dialog_title": "DepotDownloader",
        "depot_bootstrap.progress": "Загрузка DepotDownloader…",
        "depot_bootstrap.retry": "Повторить",
        "depot_bootstrap.cancel": "Отмена",
        "depot_bootstrap.network": "Нет сети или загрузка не удалась. {error}",
        "depot_bootstrap.hash_mismatch": (
            "Контрольная сумма архива не совпадает — файл повреждён или подменён."
        ),
        "depot_bootstrap.extract_failed": (
            "Не удалось распаковать DepotDownloader из архива."
        ),
        "settings.console_window": (
            "Отдельное окно консоли (если Steam Guard не пускает во встроенном режиме)"
        ),
        "settings.save": "Сохранить путь и логин",
        "settings.reset_ui": "Сбросить настройки интерфейса",
        "settings.forget_steam": "Забыть вход Steam",
        "settings.forget_steam_confirm": (
            "Удалить сохранённый логин и данные сессии DepotDownloader?"
        ),
        "settings.forget_steam_done": (
            "Сохранённый логин и данные сессии DepotDownloader удалены."
        ),
        "settings.forget_steam_not_found": "Сохранённый вход не найден",
        "settings.forget_steam_removed": "Удалён вход DepotDownloader: {path}",
        "settings.exe_filter": "ReadyOrNot.exe (*.exe);;Все файлы (*.*)",
        "settings.browse_dialog": "Папка версий",
        "settings.community_line1": "Лаунчер бесплатный и некоммерческий.",
        "settings.community_line2": "Лучшая поддержка — доброе слово в нашем Discord.",
        "settings.community_line3": "Приятной игры!",
        "settings.community_discord_tooltip": "Открыть Discord-сервер",
        "card.steam_title": "Steam — основная сборка",
        "card.steam_branch": "Актуальная ветка Steam",
        "card.steam_notes": "Запуск через steam -applaunch или exe из библиотеки.",
        "card.installed": "Установлено",
        "card.no_license": "Нет лицензии",
        "card.build_date": "Дата сборки: {date} · depot {depot}",
        "card.no_description": "Без описания.",
        "card.partial": "Частично",
        "card.not_downloaded": "Не скачано",
        "card.downloading": "Скачивается",
        "card.downloading_speed": "Скачивается · {speed}",
        "card.size_pending": "Размер: вычисляется…",
        "card.size_value": "Размер: {size}",
        "card.download": "Скачать",
        "card.open_folder": "Открыть папку",
        "card.delete": "Удалить",
        "card.remove": "Удалить",
        "card.restore": "Вернуть в список",
        "remove.dialog_title": "Удалить версию",
        "remove.dialog_body": "«{name}»",
        "remove.dialog_body_not_downloaded": "«{name}»",
        "remove.action_list_only": "Удалить из списка",
        "remove.action_list_and_files": "Удалить",
        "remove.no_files_on_disk": "Готово.",
        "remove.deleted_files_ok": "Готово.",
        "remove.blocked_download": "Дождитесь окончания загрузки этой версии.",
        "remove.blocked_game": "Закройте игру, запущенную из этой папки, и повторите.",
        "remove.hidden_ok": "Готово.",
        "remove.deleted_ok": "Готово.",
        "remove.files_failed": "Не удалось удалить файлы: {error}",
        "remove.restored_ok": "Версия снова в списке.",
        "settings.steam_status_section": "Статус Steam",
        "versions.add_version": "Добавить версию",
        "versions_info.button": "Инфо",
        "versions_info.title": "Как добавить версии",
        "versions_info.close": "Закрыть",
        "versions_info.body": (
            "<ul>"
            "<li>Откройте <a href=\"{steamdb_url}\">страницу манифестов SteamDB</a> "
            "для depot 1144201. Войдите в SteamDB через Steam, чтобы видеть полную историю.</li>"
            "<li>Скопируйте Manifest ID нужной сборки (длинное число).</li>"
            "<li>В Rexon нажмите «Добавить версию», вставьте Manifest ID, укажите название и дату из SteamDB.</li>"
            "<li>Нажмите «Проверить»: Rexon проверит манифест через ваш Steam и покажет размер. Затем «Сохранить».</li>"
            "<li>Старые версии работают только в одиночной игре и с модами. "
            "На официальных серверах (EAC) зайти не получится.</li>"
            "<li>Чтобы убрать версию, нажмите «Удалить» на её карточке.</li>"
            "</ul>"
        ),
        "add_version.dialog_title": "Добавить версию",
        "add_version.manifest_id": "Manifest ID",
        "add_version.manifest_ph": "Только цифры",
        "add_version.name": "Название",
        "add_version.release_date": "Дата сборки",
        "add_version.use_release_date": "Указать дату",
        "add_version.steamdb_link": "Найти Manifest ID на SteamDB",
        "add_version.check": "Проверить",
        "add_version.save": "Сохранить",
        "add_version.cancel": "Отмена",
        "add_version.invalid_manifest_id": "Manifest ID должен состоять только из цифр.",
        "add_version.name_required": "Укажите название версии.",
        "add_version.username_required": "Сначала сохраните логин Steam в настройках.",
        "add_version.check_required": "Сначала нажмите «Проверить» и дождитесь успешного результата.",
        "add_version.duplicate": "Этот Manifest ID уже есть в списке.",
        "add_version.checking": "Проверка манифеста…",
        "add_version.check_ok": "Манифест найден: {count} файлов, {size}",
        "add_version.check_failed_login": "Вход в Steam не удался. Проверьте логин и сессию DepotDownloader.",
        "add_version.check_failed_manifest": "Манифест не найден или недоступен.",
        "add_version.check_failed_output": "Не удалось разобрать ответ DepotDownloader.",
        "add_version.saved_ok": "Версия добавлена в список.",
        "add_version.blocked_download": "Дождитесь окончания текущей загрузки.",
        "card.custom": "custom",
        "settings.show_hidden_versions": "Показывать скрытые версии",
        "news.header": "Ready or Not — новости Steam",
        "news.refresh": "Обновить",
        "news.idle": "Открой вкладку или нажми «Обновить».",
        "news.hint": "Клик по новости — открыть полную запись в браузере.",
        "news.loading": "Загрузка…",
        "news.empty": "Новостей нет.",
        "news.loaded": "Загружено: {count}.",
        "news.no_photo": "Нет фото",
        "news.parse_not_object": "Новости Steam: ожидался объект JSON",
        "news.parse_missing_appnews": "Новости Steam: нет блока appnews",
        "news.parse_missing_items": "Новости Steam: нет newsitems",
        "news.fetch_error": "Новости Steam: {reason}",
        "news.invalid_json": "Новости Steam: неверный JSON",
        "profiles.title": "Профили запуска",
        "profiles.hint": (
            "Профиль задаёт версию, рендер, аргументы и набор модов. "
            "Активный профиль отображается вверху окна."
        ),
        "profiles.create": "Создать",
        "profiles.edit": "Изменить",
        "profiles.delete": "Удалить",
        "profiles.none_item": "— без профиля —",
        "profiles.item_tooltip": "Версия: {version}\nРендер: {render}\nМодов: {mods}",
        "backups.title": "Бэкапы конфигов игры",
        "backups.hint": (
            "Конфиги из %LOCALAPPDATA%\\ReadyOrNot\\Saved\\Config\\Windows "
            "сохраняются в AppData лаунчера. Перед запуском делается автобэкап."
        ),
        "backups.create": "Создать бэкап",
        "backups.restore": "Восстановить…",
        "mods.drop_hint": (
            "Перетащите сюда .zip, .7z, .rar или .pak\n"
            "или нажмите «Установить из файла…»"
        ),
        "mods.pick_version": "Версия: выбери сборку на вкладке «Версии».",
        "mods.no_selection": (
            "Версия: ничего не выбрано. Выбери Steam или depot на вкладке «Версии»."
        ),
        "mods.version_named": "Версия: {title}",
        "mods.install_file": "Установить из файла…",
        "mods.refresh": "Обновить",
        "mods.open_folder": "Папка ~mods",
        "mods.file_filter": "Моды (*.zip *.7z *.rar *.pak)",
        "mods.title": "Моды",
        "mods.pick_version_first": "Сначала выбери версию игры на вкладке «Версии».",
        "mods.install_busy": "Установка уже идёт…",
        "mods.install_fail": "Ошибка установки.",
        "mods.overwrite_title": "Перезаписать?",
        "mods.overwrite_body": "Уже есть в ~mods:\n{names}\n\nЗаменить?",
        "mods.installed": "Установлено: {names}",
        "mods.nothing_installed": "Ничего не установлено.",
        "mods.install_dialog_title": "Установка мода",
        "dialog.install_root_title": "Папка для версий игры",
        "dialog.install_root_body": (
            "Выберите, где хранить скачанные версии игры (каждая — 25+ ГБ)."
        ),
        "main.install_root_drive_missing": (
            "Диск для сохранённой папки версий недоступен. Выберите папку снова."
        ),
        "dialog.steam_login_title": "Вход Steam",
        "dialog.login": "Логин:",
        "dialog.login_ph": "Логин Steam",
        "dialog.password": "Пароль:",
        "dialog.password_ph": "Не сохраняется лаунчером",
        "dialog.steam_guard_title": "Steam Guard",
        "dialog.code": "Код:",
        "dialog.profile_edit": "Профиль",
        "dialog.profile_new": "Новый профиль",
        "dialog.name": "Имя:",
        "dialog.name_ph": "Название профиля",
        "dialog.version": "Версия:",
        "dialog.render": "Renderer:",
        "dialog.args": "Аргументы:",
        "dialog.args_ph": "Доп. аргументы exe (не моды)",
        "dialog.mods_folder": "Папка модов",
        "dialog.mods_filter_ph": "Фильтр по имени…",
        "dialog.all_on": "Все",
        "dialog.all_off": "Ничего",
        "dialog.mods_section": "Моды (~mods):",
        "dialog.mods_missing_target": (
            "Версия не найдена — сначала установи depot или Steam-сборку."
        ),
        "dialog.mods_paths": "~mods: {mods}\n_disabled_mods: {disabled} · {count} .pak",
        "restore.title": "Восстановить конфиг",
        "restore.pick": "Выбери бэкап (%APPDATA%\\RoNLauncher\\backups):",
        "restore.button": "Восстановить",
        "restore.none": "Нет сохранённых бэкапов",
        "disk.unknown": "Свободно на диске: неизвестно",
        "disk.summary": "Свободно: {free}  ·  Всего: {total}",
        "disk.status": "{root} · {summary}",
        "game.not_found": "Игра на ПК не обнаружена.",
        "game.steam_found": "Steam: найдена ({exe})",
        "game.steam_folder_no_exe": "Steam: папка есть, exe не найден",
        "game.custom_path_ok": "Игра: указанный путь · {path}",
        "game.custom_path_invalid": "Указанный путь к игре не найден или без exe",
        "game.steam_manifest_found": "Steam: manifest · {exe}",
        "game.steam_common_found": "Steam: common · {exe}",
        "game.steam_not_found_in_libraries": "Steam найден, RoN не обнаружен в библиотеках",
        "game.depot_with_exe": "Depot-версии с exe: {count}",
        "game.depot_folder_no_exe": "Depot-папки без exe: {count}",
        "game.steam_main_title": "★ Steam — Ready Or Not (основная)",
        "license.steam_missing": "Клиент Steam не найден на этом ПК",
        "license.steam_version_exe": "Steam-версия: {exe}",
        "license.no_appid": (
            "В библиотеке Steam нет лицензии AppID {appid} (Ready or Not). "
            "Купи игру в Steam — иначе лаунчер заблокирован."
        ),
        "license.installed_no_exe": (
            "Игра в библиотеке Steam, папка: {dir} (exe не найден — можно обновить установку)."
        ),
        "license.not_installed": (
            "Игра в библиотеке Steam, но не установлена локально — лицензия есть."
        ),
        "downloader.already_running": "Загрузка уже выполняется.",
        "downloader.missing_exe": "DepotDownloader не найден: {path}",
        "downloader.starting": "Старт загрузки в {path}",
        "downloader.password_sent": "Пароль отправлен (не в командной строке).",
        "downloader.guard_sent": "Код Steam Guard отправлен.",
        "downloader.cancelled": "Загрузка отменена.",
        "downloader.finished_ok": "Загрузка успешно завершена.",
        "downloader.exit_code": "DepotDownloader завершился с кодом {code}.",
        "downloader.console_mode": (
            "Открывается отдельное окно консоли (лог и прогресс — там). "
            "Для вывода в лаунчере сними эту галочку."
        ),
        "downloader.integrated_mode": "Лог и прогресс — в этом окне.",
        "downloader.wait_mobile": "Ожидание подтверждения в приложении Steam…",
        "downloader.no_output_timeout": (
            "За 30 с от DepotDownloader не было вывода — процесс мог зависнуть."
        ),
        "folder.not_found": "Папка не найдена: {path}",
        "vbs.python_missing": "Не найден {pythonw}",
    },
    LOCALE_EN: {
        "app.title": "Rexon",
        "nav.versions": "Versions",
        "nav.mods": "Mods",
        "nav.profiles": "Profiles",
        "nav.news": "News",
        "nav.backups": "Backups",
        "nav.settings": "Settings",
        "main.license_pending": "License: …",
        "main.recheck_license": "Recheck",
        "main.refresh_detection": "Refresh",
        "main.game_detecting": "Looking for install…",
        "main.profile_none": "Profile: —",
        "main.profile_named": "Profile: {name}",
        "main.profile_no_active": "Profile: none",
        "main.version_label": "Version:",
        "main.render_label": "Renderer:",
        "main.render_dx12": "DirectX 12",
        "main.render_dx11": "DirectX 11",
        "main.cancel": "Cancel",
        "main.download_speed_idle": "—",
        "main.download_wait_steam_app": (
            "Waiting for confirmation in the Steam app... ({seconds} s)"
        ),
        "main.download_fetching_manifest": "Fetching manifest... ({seconds} s)",
        "main.log_show": "Show log",
        "main.log_hide": "Hide log",
        "main.play": "PLAY",
        "main.launching": "Launching…",
        "main.error_log": "Error: {message}",
        "main.combo_steam": "Steam — main",
        "main.license_checking": "Checking Steam license…",
        "main.license_ok": "Steam license: OK · {summary}",
        "main.license_fail": "License: {message}",
        "main.no_license_title": "No Steam license",
        "main.no_license_body": "{message}\n\nAction «{action}» is blocked.",
        "action.launch": "Launch",
        "action.download": "Download",
        "action.delete": "Delete",
        "launch.game_running": (
            "The game is still running (or shutting down after an EOS crash).\n"
            "Close it in Task Manager before changing mods."
        ),
        "launch.missing_exe": "ReadyOrNot.exe was not found in the selected depot folder.",
        "launch.backup_failed": "Config auto-backup: {error}",
        "launch.backup_removed": "Config: removed old backup {backup_id}",
        "launch.backup_ok": "Config auto-backup: {backup_id} ({files})",
        "launch.mods_path_missing": "Could not resolve mods folder.",
        "launch.mods_for_target": "Mods: for «{title}» only → {path}",
        "launch.started_exe": "Launched: {exe}",
        "launch.exe_not_found": "Executable not found: {path}",
        "config.localappdata_missing": "LOCALAPPDATA is not set",
        "game.manifest_line": "Manifest: {manifest_id}",
        "delete.wait_download": "Wait for the download to finish.",
        "delete.title": "Delete version",
        "delete.confirm": "Delete this folder?\n{path}\n({size})",
        "delete.size_pending": "calculating…",
        "delete.log_ok": "Version deleted.",
        "backup.fail": "Could not create backup — see log.",
        "backup.title": "Backup",
        "backup.restore_title": "Restore",
        "backup.close_game": "Close the game before restoring configs.",
        "backup.restore_confirm": "Restore config from backup?\n{backup_id}",
        "profile.duplicate": "A profile with this name already exists.",
        "profile.select_first": "Select a profile in the list.",
        "profile.delete_title": "Delete profile",
        "profile.delete_confirm": "Delete profile «{name}»?",
        "profile.title": "Profile",
        "download.need_login": "Steam login is required.",
        "download.need_password_mobile": (
            "In integrated mode, enter your password to confirm on the phone."
        ),
        "download.need_password_or_session": (
            "Enter a password — DepotDownloader will receive it via stdin when prompted."
        ),
        "download.low_space_title": "Low disk space",
        "download.low_space_body": (
            "Only {free} free (recommended ≥ {recommended}).\nContinue download?"
        ),
        "download.pick_depot": "Select a depot version (not Steam).",
        "download.title": "Download",
        "download.steam_mobile_hint": (
            "Confirm sign-in in the Steam mobile app. No code required."
        ),
        "download.steam_mobile_log": ">>> Confirm sign-in in the Steam app (waiting…)",
        "settings.title": "Settings",
        "settings.steam_login": "Steam login:",
        "settings.steam_login_ph": "Login for depot download",
        "settings.steam_game_path": "Steam build folder / exe:",
        "settings.steam_game_path_ph": "Empty — auto (steamapps/common…)",
        "settings.browse_game": "Browse…",
        "settings.browse_steam_dialog": "Game folder",
        "settings.browse_steam_exe": "ReadyOrNot.exe",
        "settings.install_root": "Versions folder:",
        "settings.browse": "Browse…",
        "settings.language": "Language:",
        "settings.lang.ru": "Русский",
        "settings.lang.en": "English",
        "settings.depot_section": "Depot download (DepotDownloader)",
        "settings.depot_path": "DepotDownloader path:",
        "settings.depot_redownload": "Re-download",
        "settings.mobile_guard": "Confirm sign-in in Steam app (no code)",
        "depot_bootstrap.dialog_title": "DepotDownloader",
        "depot_bootstrap.progress": "Downloading DepotDownloader…",
        "depot_bootstrap.retry": "Retry",
        "depot_bootstrap.cancel": "Cancel",
        "depot_bootstrap.network": "No network or download failed. {error}",
        "depot_bootstrap.hash_mismatch": (
            "Archive checksum does not match — file may be corrupt or tampered with."
        ),
        "depot_bootstrap.extract_failed": (
            "Could not extract DepotDownloader from the archive."
        ),
        "settings.console_window": (
            "Separate console window (if Steam Guard fails in integrated mode)"
        ),
        "settings.save": "Save path and login",
        "settings.reset_ui": "Reset UI settings",
        "settings.forget_steam": "Forget Steam sign-in",
        "settings.forget_steam_confirm": (
            "Remove the saved login and DepotDownloader session data?"
        ),
        "settings.forget_steam_done": (
            "Saved login and DepotDownloader session data were removed."
        ),
        "settings.forget_steam_not_found": "No saved sign-in was found",
        "settings.forget_steam_removed": "Removed DepotDownloader sign-in: {path}",
        "settings.exe_filter": "ReadyOrNot.exe (*.exe);;All files (*.*)",
        "settings.browse_dialog": "Versions folder",
        "settings.community_line1": "This launcher is free and non-commercial.",
        "settings.community_line2": "The best way to support us — kind words on our Discord.",
        "settings.community_line3": "Enjoy the game!",
        "settings.community_discord_tooltip": "Open Discord server",
        "card.steam_title": "Steam — main build",
        "card.steam_branch": "Current Steam branch",
        "card.steam_notes": "Launch via steam -applaunch or library exe.",
        "card.installed": "Installed",
        "card.no_license": "No license",
        "card.build_date": "Build date: {date} · depot {depot}",
        "card.no_description": "No description.",
        "card.partial": "Partial",
        "card.not_downloaded": "Not downloaded",
        "card.downloading": "Downloading",
        "card.downloading_speed": "Downloading · {speed}",
        "card.size_pending": "Size: calculating…",
        "card.size_value": "Size: {size}",
        "card.download": "Download",
        "card.open_folder": "Open folder",
        "card.delete": "Delete",
        "card.remove": "Remove",
        "card.restore": "Restore to list",
        "remove.dialog_title": "Remove version",
        "remove.dialog_body": "«{name}»",
        "remove.dialog_body_not_downloaded": "«{name}»",
        "remove.action_list_only": "Remove from list",
        "remove.action_list_and_files": "Delete",
        "remove.no_files_on_disk": "Done.",
        "remove.deleted_files_ok": "Done.",
        "remove.blocked_download": "Wait until this version finishes downloading.",
        "remove.blocked_game": "Close the game running from this folder and try again.",
        "remove.hidden_ok": "Done.",
        "remove.deleted_ok": "Done.",
        "remove.files_failed": "Could not delete files: {error}",
        "remove.restored_ok": "Version is visible in the list again.",
        "settings.steam_status_section": "Steam status",
        "versions.add_version": "Add version",
        "versions_info.button": "Info",
        "versions_info.title": "How to add versions",
        "versions_info.close": "Close",
        "versions_info.body": (
            "<ul>"
            "<li>Open the <a href=\"{steamdb_url}\">SteamDB manifests page</a> "
            "for depot 1144201. Sign in to SteamDB with Steam to see the full history.</li>"
            "<li>Copy the Manifest ID of the build you want (the long number).</li>"
            "<li>In Rexon, click Add version, paste the Manifest ID, enter a name and the date from SteamDB.</li>"
            "<li>Click Check: Rexon verifies the manifest with your Steam account and shows its size. Then click Save.</li>"
            "<li>Older versions work only in singleplayer and with mods. "
            "Official servers (EAC) will not let you in.</li>"
            "<li>To remove a version, use Remove on its card.</li>"
            "</ul>"
        ),
        "add_version.dialog_title": "Add version",
        "add_version.manifest_id": "Manifest ID",
        "add_version.manifest_ph": "Digits only",
        "add_version.name": "Name",
        "add_version.release_date": "Release date",
        "add_version.use_release_date": "Set release date",
        "add_version.steamdb_link": "Find Manifest IDs on SteamDB",
        "add_version.check": "Check",
        "add_version.save": "Save",
        "add_version.cancel": "Cancel",
        "add_version.invalid_manifest_id": "Manifest ID must contain digits only.",
        "add_version.name_required": "Enter a version name.",
        "add_version.username_required": "Save your Steam login in Settings first.",
        "add_version.check_required": "Run Check and wait for a successful result before saving.",
        "add_version.duplicate": "This Manifest ID is already in the list.",
        "add_version.checking": "Checking manifest…",
        "add_version.check_ok": "Manifest found: {count} files, {size}",
        "add_version.check_failed_login": "Steam sign-in failed. Check login and DepotDownloader session.",
        "add_version.check_failed_manifest": "Manifest was not found or is not accessible.",
        "add_version.check_failed_output": "Could not parse DepotDownloader output.",
        "add_version.saved_ok": "Version added to the list.",
        "add_version.blocked_download": "Wait until the current download finishes.",
        "card.custom": "custom",
        "settings.show_hidden_versions": "Show hidden versions",
        "news.header": "Ready or Not — Steam news",
        "news.refresh": "Refresh",
        "news.idle": "Open this tab or click Refresh.",
        "news.hint": "Click a news item to open the full post in your browser.",
        "news.loading": "Loading…",
        "news.empty": "No news.",
        "news.loaded": "Loaded: {count}.",
        "news.no_photo": "No image",
        "news.parse_not_object": "Steam news: expected JSON object",
        "news.parse_missing_appnews": "Steam news: missing appnews",
        "news.parse_missing_items": "Steam news: missing newsitems",
        "news.fetch_error": "Steam news: {reason}",
        "news.invalid_json": "Steam news: invalid JSON",
        "profiles.title": "Launch profiles",
        "profiles.hint": (
            "A profile sets version, renderer, arguments, and mod set. "
            "The active profile is shown at the top of the window."
        ),
        "profiles.create": "Create",
        "profiles.edit": "Edit",
        "profiles.delete": "Delete",
        "profiles.none_item": "— no profile —",
        "profiles.item_tooltip": "Version: {version}\nRenderer: {render}\nMods: {mods}",
        "backups.title": "Game config backups",
        "backups.hint": (
            "Configs from %LOCALAPPDATA%\\ReadyOrNot\\Saved\\Config\\Windows "
            "are stored in the launcher AppData. An auto-backup runs before launch."
        ),
        "backups.create": "Create backup",
        "backups.restore": "Restore…",
        "mods.drop_hint": (
            "Drop .zip, .7z, .rar, or .pak here\n"
            "or click Install from file…"
        ),
        "mods.pick_version": "Version: pick a build on the Versions tab.",
        "mods.no_selection": (
            "Version: nothing selected. Pick Steam or a depot on the Versions tab."
        ),
        "mods.version_named": "Version: {title}",
        "mods.install_file": "Install from file…",
        "mods.refresh": "Refresh",
        "mods.open_folder": "~mods folder",
        "mods.file_filter": "Mods (*.zip *.7z *.rar *.pak)",
        "mods.title": "Mods",
        "mods.pick_version_first": "Select a game version on the Versions tab first.",
        "mods.install_busy": "Installation already in progress…",
        "mods.install_fail": "Installation failed.",
        "mods.overwrite_title": "Overwrite?",
        "mods.overwrite_body": "Already in ~mods:\n{names}\n\nReplace?",
        "mods.installed": "Installed: {names}",
        "mods.nothing_installed": "Nothing was installed.",
        "mods.install_dialog_title": "Install mod",
        "dialog.install_root_title": "Game versions folder",
        "dialog.install_root_body": (
            "Choose where downloaded game versions are stored (25+ GB each)."
        ),
        "main.install_root_drive_missing": (
            "The saved versions folder is on a drive that is not available. "
            "Please choose a folder again."
        ),
        "dialog.steam_login_title": "Steam sign-in",
        "dialog.login": "Login:",
        "dialog.login_ph": "Steam login",
        "dialog.password": "Password:",
        "dialog.password_ph": "Not stored by the launcher",
        "dialog.steam_guard_title": "Steam Guard",
        "dialog.code": "Code:",
        "dialog.profile_edit": "Profile",
        "dialog.profile_new": "New profile",
        "dialog.name": "Name:",
        "dialog.name_ph": "Profile name",
        "dialog.version": "Version:",
        "dialog.render": "Renderer:",
        "dialog.args": "Arguments:",
        "dialog.args_ph": "Extra exe args (not mods)",
        "dialog.mods_folder": "Mods folder",
        "dialog.mods_filter_ph": "Filter by name…",
        "dialog.all_on": "All",
        "dialog.all_off": "None",
        "dialog.mods_section": "Mods (~mods):",
        "dialog.mods_missing_target": (
            "Version not found — install a depot or Steam build first."
        ),
        "dialog.mods_paths": "~mods: {mods}\n_disabled_mods: {disabled} · {count} .pak",
        "restore.title": "Restore config",
        "restore.pick": "Pick a backup (%APPDATA%\\RoNLauncher\\backups):",
        "restore.button": "Restore",
        "restore.none": "No saved backups",
        "disk.unknown": "Free disk space: unknown",
        "disk.summary": "Free: {free}  ·  Total: {total}",
        "disk.status": "{root} · {summary}",
        "game.not_found": "Game not detected on this PC.",
        "game.steam_found": "Steam: found ({exe})",
        "game.steam_folder_no_exe": "Steam: folder found, exe missing",
        "game.custom_path_ok": "Game: custom path · {path}",
        "game.custom_path_invalid": "Custom game path not found or missing exe",
        "game.steam_manifest_found": "Steam: manifest · {exe}",
        "game.steam_common_found": "Steam: common · {exe}",
        "game.steam_not_found_in_libraries": "Steam found, RoN not detected in libraries",
        "game.depot_with_exe": "Depot versions with exe: {count}",
        "game.depot_folder_no_exe": "Depot folders without exe: {count}",
        "game.steam_main_title": "★ Steam — Ready Or Not (main)",
        "license.steam_missing": "Steam client not found on this PC",
        "license.steam_version_exe": "Steam build: {exe}",
        "license.no_appid": (
            "Your Steam library has no license for AppID {appid} (Ready or Not). "
            "Buy the game on Steam — otherwise the launcher is blocked."
        ),
        "license.installed_no_exe": (
            "Game in Steam library, folder: {dir} (exe not found — try updating install)."
        ),
        "license.not_installed": (
            "Game is in your Steam library but not installed locally — license OK."
        ),
        "downloader.already_running": "Download already in progress.",
        "downloader.missing_exe": "DepotDownloader not found: {path}",
        "downloader.starting": "Starting download to {path}",
        "downloader.password_sent": "Password sent (not on command line).",
        "downloader.guard_sent": "Steam Guard code sent.",
        "downloader.cancelled": "Download cancelled.",
        "downloader.finished_ok": "Download finished successfully.",
        "downloader.exit_code": "DepotDownloader exited with code {code}.",
        "downloader.console_mode": (
            "Opening a separate console window (log and progress there). "
            "Uncheck this to show output in the launcher."
        ),
        "downloader.integrated_mode": "Log and progress — in this window.",
        "downloader.wait_mobile": "Waiting for confirmation in the Steam app…",
        "downloader.no_output_timeout": (
            "No output from DepotDownloader for 30 seconds — the process may be stuck."
        ),
        "folder.not_found": "Folder not found: {path}",
        "vbs.python_missing": "Not found: {pythonw}",
    },
}


class I18nState(QObject):
    locale_changed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self._locale = DEFAULT_LOCALE

    def locale(self) -> str:
        return self._locale

    def set_locale(self, locale: str) -> None:
        normalized = normalize_locale(locale)
        if normalized == self._locale:
            return
        self._locale = normalized
        self.locale_changed.emit(normalized)


_i18n = I18nState()


def locale() -> str:
    return _i18n.locale()


def set_locale(locale_value: str) -> None:
    _i18n.set_locale(locale_value)


def locale_changed_signal() -> Signal:
    return _i18n.locale_changed


def tr(key: str, **kwargs: object) -> str:
    table = _STRINGS.get(_i18n.locale(), _STRINGS[DEFAULT_LOCALE])
    template = table.get(key)
    if template is None:
        template = _STRINGS[DEFAULT_LOCALE].get(key, key)
    if not kwargs:
        return template
    try:
        return template.format(**kwargs)
    except (KeyError, ValueError):
        return template