# Windscribe Switcher

[English](README.md) | [فارسی](README.fa.md) | [简体中文](README.zh.md) | **Русский**

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![Platform: Windows & Linux](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-0078D6.svg)](#дорожная-карта-roadmap)

Портативная утилита для Windows и Linux для **автоматического переключения между несколькими аккаунтами Windscribe VPN** через `windscribe-cli`.

> [!NOTE]
> Неофициальный open-source инструмент сообщества — не связан с компанией Windscribe и не одобрен ею.

![Предпросмотр интерактивного меню ws-switcher.exe](docs/menu-preview.svg)

---

## Возможности

- **Автопереключение по лимиту трафика:** автоматически переключается на следующий аккаунт из `accounts.txt`, когда расход трафика достигает **`95%`** (настраивается).
- **Обнаружение ошибок аккаунта:** автоматически переключается при ошибках входа, неожиданном выходе из аккаунта или `You are out of data`, при этом безопасно игнорирует временные обрывы сети (`Internet: Unavailable`, `SSL error`, `No API connectivity`).
- **Сохранение Firewall и локации:** сохраняет включённый брандмауэр Windscribe (`logout on`) и автоматически переподключается к предыдущему серверу (или заданным `location` и `protocol`).
- **Приоритетные уведомления CAPTCHA:** если при входе Windscribe показывает пазл CAPTCHA, через 12 секунд отображается приоритетное уведомление (полноэкранный Toast в Windows или `critical` `notify-send` в Linux) и программа ждёт до 90 секунд, чтобы после решения автоматически завершить переподключение.
- **Защита от зацикливания (Cooldown):** предотвращает бесконечные переключения между исчерпанными или проблемными аккаунтами.
- **Интерактивное меню:** запустите `ws-switcher.exe` (Windows) или `./ws-switcher` (Linux), чтобы увидеть статус VPN, шкалу трафика, список аккаунтов, выбор аккаунта для переключения и встроенный раздел **`[4] Settings`** (выбор протокола/порта и серверов напрямую из `windscribe-cli` с возможностью мгновенного переподключения).
- **Тихая фоновая проверка каждую минуту:** установка одной кнопкой через Планировщик заданий Windows (`ws-switcher-bg.exe` без всплывающего окна) или Linux `systemd --user` timer (с автоматическим откатом на `crontab`).
- **Безопасная проверка обновлений (только чтение):** проверяет GitHub Releases раз в 12 часов (или через `[6] Check Updates` в меню) и даёт ссылку на загрузку — файлы никогда не скачиваются и не изменяются автоматически.

## Требования

- **Windows 10 / 11 (64-bit)** или **Linux (64-bit: Ubuntu 22.04+, Debian 12+, Fedora, Arch, Mint, Pop!_OS, openSUSE)**
- Установленный **Windscribe Desktop 2.25+** (`C:\Program Files\Windscribe\windscribe-cli.exe` в Windows или `windscribe-cli` в Linux)
- *(Опционально для Linux)* `notify-send` (`libnotify-bin` / `libnotify`) для системных уведомлений

## Быстрый старт

### Windows

1. Скачайте `windscribe-switcher-windows-x64.zip` из [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) и распакуйте в любую папку.
2. Откройте `accounts.txt` и добавьте свои аккаунты Windscribe в порядке приоритета (`username:password` — **указывайте именно имя пользователя, а не email**):

```text
username1:password1
username2:password2
username3:password3
```

3. Дважды кликните на **`ws-switcher.exe`** и нажмите **`1`**, чтобы установить тихую ежеминутную фоновую задачу *(или выполните `.\ws-switcher.exe install-task` в PowerShell)*.

### Linux

1. Скачайте `windscribe-switcher-linux-x64.tar.gz` из [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) и распакуйте:

```bash
mkdir -p ~/windscribe-switcher && tar -xzf windscribe-switcher-linux-x64.tar.gz -C ~/windscribe-switcher
cd ~/windscribe-switcher
```

2. Добавьте строки `username:password` в `accounts.txt` (**указывайте имя пользователя, а не email**).
3. Запустите **`./ws-switcher`** и нажмите **`1`**, чтобы установить ежеминутный фоновый таймер (`systemd --user` или автоматический откат на `crontab`).

Готово! В любой момент запускайте `ws-switcher` для интерактивного меню.

## Настройки (`settings.json`)

Вы можете менять **Protocol**, **Location** и **Preserve Location** прямо из интерактивного меню (**`[4] Settings`**) или вручную отредактировать файл `settings.json` рядом с `ws-switcher.exe`:

| Параметр | По умолчанию | Описание |
| --- | --- | --- |
| `threshold_percent` | `95` | Процент использованного трафика для автопереключения |
| `protocol` | `"ikev2:500"` | Протокол и порт для переподключения |
| `location` | `"best"` | Целевая локация после переключения |
| `preserve_location` | `true` | Сначала пытается переподключиться к предыдущему серверу (`false` = всегда использовать `location`) |
| `interval_minutes` | `1` | Интервал проверки в Планировщике заданий (в минутах) |
| `notifications` | `true` | Включить уведомления Windows Toast |
| `check_updates` | `true` | Проверка новых версий на GitHub Releases раз в 12 часов (`false` = 100% офлайн) |

## Частые вопросы (FAQ)

- **Сколько аккаунтов поддерживает Windscribe Switcher?**
  **Неограниченно.** Добавляйте сколько угодно строк `username:password` в `accounts.txt` — переключение идёт по очереди по всему списку (в меню отображается до 7 аккаунтов плюс `+N more`).
- **Работает ли программа с бесплатными аккаунтами Windscribe (10 ГБ)?**
  Да — утилита создана в том числе для бесплатных аккаунтов, а в `[4] Settings → Location` есть отдельный список **Free Locations**, загружаемый напрямую из `windscribe-cli`.
- **Запустит ли программа Windscribe сама, если я закрыл приложение?**
  Нет. Фоновая задача проверяет, запущено ли приложение (`Windscribe.exe` в Windows или процесс `Windscribe` через `/proc` в Linux — игнорируя `windscribe-helper`), и пропускает проверку, если оно закрыто. *(На headless-серверах Linux с CLI-версией Windscribe без GUI укажите `"skip_when_app_not_running": false` в `settings.json`.)*
- **Что произойдёт при временном обрыве интернета?**
  Временные сбои сети (`Internet: Unavailable`, `SSL error`, `No API connectivity`) безопасно игнорируются — программа **не** выйдет из аккаунта и не сделает ложное переключение.
- **Почему при переключении аккаунтов Windscribe показывает CAPTCHA?**
  Это стандартное встроенное поведение самого Windscribe для проверки подлинности аккаунтов при входе. Windscribe Switcher **не** обходит CAPTCHA: через 12 секунд появляется приоритетное уведомление поверх всех окон (`Windows Message Nudge`) и программа ждёт до 90 секунд, чтобы после решения пазла автоматически завершить подключение.
- **Как узнать о выходе новой версии?**
  Просто откройте `ws-switcher.exe` и выберите **`[6] Check Updates`** в меню (и нажмите `1`, чтобы открыть страницу релизов в браузере). При включённом `check_updates` (по умолчанию) фоновая задача также проверяет GitHub Releases раз в 12 часов и присылает уведомление со ссылкой.
- **Имеет ли программа доступ к моим личным данным и отправляет ли что-то в сеть?**
  **Нет — никакие личные данные не собираются и не отправляются.** Файлы `accounts.txt`, `settings.json`, `state.json` и `log.txt` хранятся на 100% локально, а пароли передаются только локально в `windscribe-cli.exe` через `stdin` (никогда не попадают в логи и не отправляются в сеть; храните `accounts.txt` в секрете). Единственный внешний запрос — необязательный `GET` только для чтения к публичному GitHub Releases API раз в 12 часов для проверки новой версии (можно отключить через `"check_updates": false` для 100% офлайн-режима). Весь код открыт и написан на чистом Python без сторонних зависимостей.
- **Почему Windows Defender или SmartScreen иногда предупреждают о `ws-switcher.exe`?**
  Неподписанные платным сертификатом `.exe`-сборки PyInstaller иногда вызывают ложные срабатывания антивирусов. Каждый релиз прозрачно собирается на серверах GitHub Actions с проверяемыми хешами `SHA256SUMS.txt` — также вы всегда можете запускать программу напрямую из исходного кода Python.
- **Как временно отключить один из аккаунтов?**
  Поставьте `#` в начале его строки в `accounts.txt`.
- **Нужно ли что-то перезапускать после редактирования `accounts.txt` или `settings.json`?**
  Нет — оба файла считываются заново на каждом цикле проверки.
- **Как сохранить настройки при обновлении на новую версию?**
  Сохраните свои `accounts.txt` и `settings.json`, а остальные файлы из нового архива распакуйте поверх.

<details>
<summary>Дополнительно: команды CLI и примеры ручной настройки</summary>

### Команды CLI

| Команда | Описание |
| --- | --- |
| `.\ws-switcher.exe status` | Показать текущий статус Windscribe, список аккаунтов, остаток трафика и статус задачи |
| `.\ws-switcher.exe check [--dry-run]` | Выполнить одну проверку (`--dry-run` — симуляция без переключения) |
| `.\ws-switcher.exe switch [username]` | Вручную переключиться на следующий аккаунт или указанный логин |
| `.\ws-switcher.exe set-active <username>` | Синхронизировать активный аккаунт, если вы сменили его вручную в приложении Windscribe |
| `.\ws-switcher.exe logs [--lines 40]` | Показать последние строки `log.txt` |
| `.\ws-switcher.exe install-task` | Установить или обновить тихую задачу в Планировщике заданий Windows |
| `.\ws-switcher.exe uninstall-task` | Удалить задачу из Планировщика заданий Windows |
| `.\ws-switcher.exe check-update` | Вручную проверить наличие новой версии на GitHub Releases |
| `.\ws-switcher.exe test-notify [--urgent]` | Проверить обычное или полноэкранное приоритетное уведомление Windows |

Пример вывода `.\ws-switcher.exe status`:

![Предпросмотр вывода ws-switcher.exe status](docs/status-preview.svg)

### Примеры ручной настройки `protocol`

Регистр не важен (`protocol:port` или `protocol`):

| Значение | Описание |
| --- | --- |
| `"wireguard:443"` | WireGuard (популярные порты: `443`, `80`, `53`, `123`, `1194`, `65142`) |
| `"ikev2:500"` | IKEv2 |
| `"udp:443"` | OpenVPN UDP |
| `"tcp:443"` | OpenVPN TCP |
| `"stealth:443"` | Антицензурный протокол Stealth |
| `"wstunnel:443"` | WebSocket-туннель |
| `""` | Использовать протокол по умолчанию из настроек приложения Windscribe |

Посмотреть доступные порты для любого протокола:

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" ports wireguard
```

### Примеры ручной настройки `location`

Можно указать `"best"`, название страны (`"Germany"`), двухбуквенный ISO-код (`"DE"`), город (`"Frankfurt"`) или имя конкретного сервера (Nickname):

```json
"location": "Sausage Party",
"preserve_location": false
```

*(Серверы с пометкой `(Pro)` требуют Pro-подписку.)* Показать все доступные локации:

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

</details>

## Дорожная карта (Roadmap)

- [x] **Windows** (10 / 11, 64-bit)
- [x] **Linux** (64-bit, `systemd --user` и `cron`)

## Разработка и запуск из исходников

Хотите запускать напрямую из исходного кода Python (без сторонних зависимостей), прогонять тесты или внести вклад? См. [DEVELOPMENT.md](DEVELOPMENT.md).

## Лицензия

Распространяется под лицензией [MIT License](LICENSE).
