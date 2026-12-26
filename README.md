# Gem

Панель для Dota 2 прямо в игре: статистика игроков, помощник в пиках, билды в магазине и скины, которые видишь только ты. Windows, macOS, Linux.

![Настройки Gem](.github/panel.png)

*[English below](#english)*

## Поставить

Закрой Доту. Steam закрывать не нужно: установщик сам перезапустит его, чтобы вписать параметры запуска.

**Windows:** скачай [Gem-Setup.exe](https://github.com/tellaboutme/dota-gem/releases/latest/download/Gem-Setup.exe) и запусти. Файл не подписан платным сертификатом, поэтому Windows может предупредить: «Подробнее» → «Выполнить в любом случае».

**macOS и Linux:** вставь в терминал

```sh
curl -fsSL https://raw.githubusercontent.com/tellaboutme/dota-gem/main/install.sh | bash
```

Потом запускай Доту в Steam как обычно. Панель открывается клавишей Insert (на Маке `]`) или кнопкой Gem в главном меню.

Установщик сам находит Steam и Доту в любой библиотеке. Скачивается 70–80 МБ.

## Обновления

Когда выходит новая версия, на шестерёнке в панели появляется точка, а в настройках кнопка «Обновить». Скачивается только то, что изменилось, а ставится, когда ты закроешь Доту. Скины и настройки остаются. Если новая версия у тебя не запустилась, вернётся прежняя.

После большого патча Доты панели могут выключиться, чтобы не сломать меню. Когда выйдет подходящая версия, Gem спросит, ставить ли её.

## Удалить

**Windows:** «Параметры» → «Приложения» → Gem for Dota 2.
**macOS и Linux:** `curl -fsSL https://raw.githubusercontent.com/tellaboutme/dota-gem/main/install.sh | bash -s uninstall`

Файлы Доты и параметры запуска станут такими, какими были.

## Что он делает с игрой

- Кладёт свои файлы в отдельную папку языка (`game/dota_dutch` или папка твоего языка), файл настроек Game State Integration в `cfg` и параметры `-language` и `-gamestateintegration` в Steam. Сами файлы Доты не меняет, кроме гайдов предметов, а их возвращает при удалении.
- Добавляет в список твоих сеток героев сетки «D2PT …» от Dota2ProTracker. Свои сетки остаются, а эти уходят при удалении.
- Только читает и рисует. Не нажимает за тебя, не читает память игры, не обходит закрытые профили.
- Скины видишь только ты, в инвентаре они не появляются.
- Работают три маленькие программы на твоём компьютере (`127.0.0.1`). Статистику они берут у OpenDota, билды и пики у Dota2ProTracker. Для этого уходят номера аккаунтов игроков матча, больше ничего. Автору Gem не отправляется ничего.
- Это неофициальный мод. Valve его не одобряла и может изменить правила в любой момент: ставишь на свой риск.

---

## English

An in-game panel for Dota 2: player statistics, a draft helper, item builds in the shop, and skins that only you see. Windows, macOS, Linux.

**Install.** Close Dota. Windows: run [Gem-Setup.exe](https://github.com/tellaboutme/dota-gem/releases/latest/download/Gem-Setup.exe) (it has no paid certificate, so Windows may warn you). macOS and Linux:

```sh
curl -fsSL https://raw.githubusercontent.com/tellaboutme/dota-gem/main/install.sh | bash
```

Then start Dota from Steam as usual. The panel opens with Insert (`]` on a Mac) or with the Gem button in the main menu. English is in the settings.

**Updates.** A dot on the gear means a new version; press Update in the settings. Only what has changed is downloaded, it goes in when Dota is closed, and the old version comes back if the new one does not start.

**Remove.** Windows: Settings → Apps. macOS and Linux: the same command with `| bash -s uninstall` at the end. The game's files and launch options become what they were.

**What it touches.** Its own files in a language folder of Dota, a Game State Integration config, the item guides (put back on removal), hero grids named "D2PT …" (taken out on removal) and Steam's launch options. It reads and draws only: no input for you, no memory reading, no way round private profiles. Account numbers of the players in your match go to OpenDota, builds come from Dota2ProTracker, nothing goes to the author. This is an unofficial mod that Valve has not approved: use it at your own risk.

## For developers

| Folder | What |
|---|---|
| `app/` | installer, updater, releases |
| `panel/` | the panel, the overlay, the skins |
| `shop/`, `draft/` | builds in the shop, the helper on the pick screen |
| `lowpoly/` | the optional LowPoly map |

A release is built on Linux from an installed Dota and [Minify](https://github.com/Egezenn/dota2-minify): `app/release.py build`, then `app/local.sh` runs its whole life in a sealed box, then `app/release.py publish`. Every list of packs is signed with Ed25519, and the program installs nothing without that signature. `app/smoke.py` runs on GitHub for every release on all three systems.

Dota 2 belongs to Valve. This project is not connected with Valve, OpenDota or Dota2ProTracker.
