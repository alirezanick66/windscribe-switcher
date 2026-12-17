# Windscribe Switcher

**English** | [فارسی](README.fa.md) | [简体中文](README.zh.md) | [Русский](README.ru.md)

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml) [![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases) [![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE) [![Platform: Windows & Linux](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-0078D6.svg)](#roadmap)

Portable Windows & Linux tool for **automatically switching between multiple Windscribe VPN accounts** via `windscribe-cli`.

> [!NOTE]
> Unofficial open-source community tool — not affiliated with or endorsed by Windscribe.

![ws-switcher.exe interactive menu preview](docs/menu-preview.svg)

---

## Features

- **Automatic Data Quota Switching:** Automatically switches to the next account in `accounts.txt` when data usage reaches **`95%`** (configurable).
- **Account Error Detection:** Switches automatically on account/login errors, unexpected logouts, or `You are out of data` — while ignoring temporary network drops (`Internet: Unavailable`, `SSL error`, `No API connectivity`).
- **Preserves Firewall & Location:** Keeps the Windscribe firewall active (`logout on`) when enabled, and reconnects automatically to your previous server (or configured `location` & `protocol`).
- **High-Priority CAPTCHA Alert:** When Windscribe displays a manual puzzle CAPTCHA during login, shows a high-priority desktop notification (full-screen Toast on Windows, `critical` `notify-send` alert on Linux) after 12 seconds and waits up to 90 seconds so auto-reconnect completes once solved.
- **Anti-Bounce Cooldown:** Prevents switching loops when accounts are exhausted or require attention.
- **Interactive Menu:** Launch `ws-switcher.exe` (Windows) or `./ws-switcher` (Linux) for a live dashboard with VPN status, quota bar, account picker, and built-in **`[4] Settings`** (pick live protocols/ports and locations directly from `windscribe-cli`, with optional immediate reconnect).
- **Silent 1-Minute Background Task:** One-key setup using Windows Task Scheduler (`ws-switcher-bg.exe` with zero flashing windows) or Linux `systemd --user` timer (with automatic `crontab` fallback).
- **Read-Only Update Check:** Checks GitHub Releases once every 12 hours (or via `[6] Check Updates`) and notifies you with the download link — never downloads or modifies files automatically.

## Prerequisites

- **Windows 10 / 11 (64-bit)** or **Linux (64-bit: Ubuntu 22.04+, Debian 12+, Fedora, Arch, Mint, Pop!_OS, openSUSE)**
- **Windscribe Desktop 2.25+** installed (`C:\Program Files\Windscribe\windscribe-cli.exe` on Windows, or `windscribe-cli` on Linux)
- *(Linux optional)* `notify-send` (`libnotify-bin` / `libnotify`) for desktop notifications

## Quick Start

### Windows

1. Download `windscribe-switcher-windows-x64.zip` from [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) and extract it to any folder.
2. Open `accounts.txt` and list your Windscribe accounts in priority order (`username:password` — **use your username, not email**):

```text
username1:password1
username2:password2
username3:password3
```

3. Double-click **`ws-switcher.exe`** and press **`1`** to install the silent 1-minute background check *(or run `.\ws-switcher.exe install-task` in PowerShell)*.

### Linux

1. Download `windscribe-switcher-linux-x64.tar.gz` from [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) and extract it:

```bash
mkdir -p ~/windscribe-switcher && tar -xzf windscribe-switcher-linux-x64.tar.gz -C ~/windscribe-switcher
cd ~/windscribe-switcher
```

2. Add your `username:password` lines to `accounts.txt` (**use your username, not email**).
3. Run **`./ws-switcher`** and press **`1`** to install the 1-minute background timer (`systemd --user`, or automatic `crontab` fallback).

Done! Open `ws-switcher` anytime to launch the interactive menu.

## Configuration (`settings.json`)

You can change **Protocol**, **Location**, and **Preserve Location** directly from the interactive menu (**`[4] Settings`**), or edit `settings.json` right next to `ws-switcher.exe`:

| Key | Default | Description |
| --- | --- | --- |
| `threshold_percent` | `95` | Switch when data usage reaches this percentage |
| `protocol` | `"ikev2:500"` | Protocol and port used on reconnect |
| `location` | `"best"` | Target location after switching |
| `preserve_location` | `true` | Try reconnecting to the previous location first (`false` = always use `location`) |
| `interval_minutes` | `1` | Task Scheduler check interval in minutes |
| `notifications` | `true` | Enable Windows Toast notifications |
| `check_updates` | `true` | Read-only check against GitHub Releases every 12 hours (`false` = 100% offline) |

## FAQ

- **How many accounts does Windscribe Switcher support?**
  **Unlimited.** Add as many `username:password` lines to `accounts.txt` as you want — all accounts are rotated automatically in priority order (the interactive menu displays up to 7 accounts plus `+N more`).
- **Does it work with Windscribe Free (10 GB) accounts?**
  Yes — it is built for multi-account setups including Free accounts, and `[4] Settings → Location` includes a dedicated **Free Locations** list loaded live from `windscribe-cli`.
- **Will it auto-launch Windscribe if I closed the app?**
  No. The background task checks whether Windscribe is running (`Windscribe.exe` on Windows, `Windscribe` via `/proc` on Linux — ignoring `windscribe-helper`) and stays idle while closed. *(On headless Linux servers using CLI-only Windscribe without a desktop GUI, set `"skip_when_app_not_running": false` in `settings.json`.)*
- **What happens if my internet disconnects temporarily?**
  Temporary network issues (`Internet: Unavailable`, `SSL error`, `No API connectivity`) are safely ignored — it will **not** log you out or switch accounts unnecessarily.
- **Why does Windscribe show a CAPTCHA puzzle when switching accounts?**
  This is Windscribe's normal built-in behavior to verify real user accounts during login. Windscribe Switcher does **not** bypass CAPTCHAs; after 12 seconds it sends a high-priority full-screen Windows alert (`Windows Message Nudge`) and waits up to 90 seconds so once you slide the puzzle, auto-reconnect finishes automatically.
- **How do I stay up to date with the latest version?**
  Simply open `ws-switcher.exe` and select **`[6] Check Updates`** in the menu. When `check_updates` is enabled (default), the background task also checks GitHub Releases automatically every 12 hours and notifies you with the download link.
- **Does this tool access or send my personal data anywhere?**
  **No — zero personal data is collected or transmitted.** Your `accounts.txt`, `settings.json`, `state.json`, and `log.txt` stay 100% local on your computer, and passwords are only piped locally to `windscribe-cli.exe` via `stdin` (never logged or sent over the network). Keep `accounts.txt` private. The only outbound network request is an optional, read-only `GET` to GitHub's public Releases API once every 12 hours to check the latest version — set `"check_updates": false` to run 100% offline. The entire project is open-source pure Python with zero third-party dependencies, so anyone can inspect every line.
- **Why does Windows Defender / SmartScreen sometimes flag `ws-switcher.exe`?**
  Unsigned PyInstaller `.exe` builds can occasionally trigger antivirus false positives. Every release is built transparently by GitHub Actions with verifiable `SHA256SUMS.txt` hashes — or you can run directly from the zero-dependency Python source.
- **How do I temporarily disable an account?**
  Add `#` at the start of its line in `accounts.txt`.
- **Do I need to restart anything after editing `accounts.txt` or `settings.json`?**
  No — both files are read fresh on every check cycle.
- **How do I keep my configuration when updating to a new release?**
  Keep your `accounts.txt` and `settings.json`, and extract the new release files over the rest of the folder.

<details>
<summary>Advanced: CLI Commands &amp; Manual Config</summary>

### CLI Commands

| Command | Description |
| --- | --- |
| `.\ws-switcher.exe status` | Show live Windscribe status, loaded accounts, remaining data, and task status |
| `.\ws-switcher.exe check [--dry-run]` | Run one check and switch if triggered (`--dry-run` simulates without switching) |
| `.\ws-switcher.exe switch [username]` | Manually switch to the next account or a specific username |
| `.\ws-switcher.exe set-active <username>` | Sync active account state if you switched manually inside the Windscribe app |
| `.\ws-switcher.exe logs [--lines 40]` | Display recent lines from `log.txt` |
| `.\ws-switcher.exe install-task` | Install or update the silent Windows Task Scheduler job |
| `.\ws-switcher.exe uninstall-task` | Remove the Windows Task Scheduler job |
| `.\ws-switcher.exe check-update` | Manually check GitHub Releases for a newer version |
| `.\ws-switcher.exe test-notify [--urgent]` | Test standard or full-screen high-priority Windows notifications |

Preview of `.\ws-switcher.exe status`:

![ws-switcher.exe status output preview](docs/status-preview.svg)

### Manual `protocol` Examples

Case-insensitive (`protocol:port` or `protocol`):

| Value | Description |
| --- | --- |
| `"wireguard:443"` | WireGuard (common ports: `443`, `80`, `53`, `123`, `1194`, `65142`) |
| `"ikev2:500"` | IKEv2 |
| `"udp:443"` | OpenVPN UDP |
| `"tcp:443"` | OpenVPN TCP |
| `"stealth:443"` | Anti-censorship Stealth |
| `"wstunnel:443"` | WebSocket tunnel |
| `""` | Use the default protocol configured in the Windscribe app |

List available ports for any protocol:

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" ports wireguard
```

### Manual `location` Examples

You can use `"best"`, a country name (`"Germany"`), 2-letter ISO code (`"DE"`), city (`"Frankfurt"`), or a specific server nickname:

```json
"location": "Sausage Party",
"preserve_location": false
```

*(Servers labeled `(Pro)` require a Pro plan.)* List all available locations:

```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

</details>

## Roadmap

- [x] **Windows** (10 / 11, 64-bit)
- [x] **Linux** (64-bit, `systemd --user` & `cron`)

## Development

Want to run directly from Python source (zero dependencies), run tests, or contribute? See [DEVELOPMENT.md](DEVELOPMENT.md).

## License

Released under the [MIT License](LICENSE).
