<div align="center">

# Windscribe Switcher

**English** | [فارسی](README.fa.md) | [简体中文](README.zh.md)

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows%2010%2F11-0078D6.svg)](#roadmap)

Portable Windows tool for **automatically switching between multiple Windscribe VPN accounts** via `windscribe-cli`.

*Unofficial community tool — not affiliated with or endorsed by Windscribe.*

</div>

---

## Features

- **Automatic Data Quota Switching:** Automatically switches to the next account in `accounts.txt` when data usage reaches **`95%`** (configurable).
- **Account Error Detection:** Switches automatically on account/login errors, unexpected logouts, or `You are out of data` — while ignoring temporary network drops (`Internet: Unavailable`, `SSL error`, `No API connectivity`).
- **Preserves Firewall & Location:** Keeps the Windscribe firewall active (`logout on`) when enabled, and reconnects automatically to your previous server (or configured `location` & `protocol`).
- **High-Priority CAPTCHA Alert:** If Windscribe prompts for a manual puzzle CAPTCHA during login, displays a high-priority Windows notification (visible even in full-screen mode) after 12 seconds and waits up to 90 seconds so auto-reconnect completes once solved.
- **Anti-Bounce Cooldown:** Prevents switching loops when accounts are exhausted or require attention.
- **Interactive Double-Click Menu:** Double-click `ws-switcher.exe` for a live dashboard with VPN status, quota bar, account picker, and built-in **Settings** (pick live protocols/ports and locations directly from `windscribe-cli`, with optional immediate reconnect).
- **Silent 1-Minute Background Task:** One-command Windows Task Scheduler setup using a windowless background binary (`ws-switcher-bg.exe`) with zero flashing console windows.
- **Read-Only Update Check:** Checks GitHub Releases once every 12 hours (or manually via `check-update`) and notifies you with the download link — never downloads or modifies files automatically.

## Prerequisites

- **Windows 10 / 11 (64-bit)**
- **Windscribe Desktop 2.25+** installed (`C:\Program Files\Windscribe\windscribe-cli.exe`)

## Quick Start

1. Download `windscribe-switcher-windows-x64.zip` from [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) and extract it to any folder.
2. Open `accounts.txt` and list your Windscribe accounts in priority order (`username:password` — **use your username, not email**):
   ```text
   username1:password1
   username2:password2
   username3:password3
   ```
3. Double-click **`ws-switcher.exe`** and press **`1`** to install the silent 1-minute background check *(or run `.\ws-switcher.exe install-task` in PowerShell)*.

Done! You can double-click `ws-switcher.exe` anytime for the interactive menu, or run `.\ws-switcher.exe status` from PowerShell:

<p align="center">
  <img src="docs/menu-preview.svg" alt="ws-switcher.exe interactive menu preview" width="700">
</p>

<details>
<summary>View detailed <code>ws-switcher.exe status</code> CLI output</summary>
<p align="center">
  <img src="docs/status-preview.svg" alt="ws-switcher.exe status output preview" width="760">
</p>
</details>

## Configuration (`settings.json`)

You can change **Protocol**, **Location**, and **Preserve Location** directly from the interactive menu (`[4] Settings`), or edit `settings.json` right next to `ws-switcher.exe`:

| Key | Default | Description |
|---|---|---|
| `threshold_percent` | `95` | Switch when data usage reaches this percentage |
| `protocol` | `"ikev2:500"` | Protocol (and optional `:port`) used on reconnect |
| `location` | `"best"` | Target location after switching |
| `preserve_location` | `true` | Try reconnecting to the previous location first (`false` = always use `location`) |
| `interval_minutes` | `1` | Task Scheduler check interval in minutes |
| `notifications` | `true` | Enable Windows Toast notifications |
| `check_updates` | `true` | Read-only check against GitHub Releases every 12 hours (`false` = 100% offline) |

### `protocol` Examples
Case-insensitive; port is optional (`protocol` or `protocol:port`):

| Value | Description |
|---|---|
| `"wireguard"` / `"wireguard:443"` | WireGuard (common ports: `443`, `80`, `53`, `123`, `1194`, `65142`) |
| `"ikev2"` / `"ikev2:500"` | IKEv2 |
| `"udp"` / `"udp:443"` | OpenVPN UDP |
| `"tcp"` / `"tcp:443"` | OpenVPN TCP |
| `"stealth"` / `"stealth:443"` | Anti-censorship Stealth |
| `"wstunnel"` / `"wstunnel:443"` | WebSocket tunnel |
| `""` | Use the default protocol configured in the Windscribe app |

List available ports for any protocol:
```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" ports wireguard
```

### `location` Examples
You can use `"best"`, a country name (`"Germany"`), 2-letter ISO code (`"DE"`), city (`"Frankfurt"`), or a specific server nickname:

Suppose Germany lists:
```text
Germany - Frankfurt - Sausage Party (10 Gbps)
Germany - Frankfurt - Wurstchen (10 Gbps)
```
To always connect specifically to `Sausage Party` after switching:
```json
"location": "Sausage Party",
"preserve_location": false
```
*(Servers labeled `(Pro)` require a Pro plan.)* List all available locations:
```powershell
& "C:\Program Files\Windscribe\windscribe-cli.exe" locations
```

## CLI Commands

| Command | Description |
|---|---|
| `.\ws-switcher.exe status` | Show live Windscribe status, loaded accounts, remaining data, and task status |
| `.\ws-switcher.exe check [--dry-run]` | Run one check and switch if triggered (`--dry-run` simulates without switching) |
| `.\ws-switcher.exe switch [username]` | Manually switch to the next account or a specific username |
| `.\ws-switcher.exe set-active <username>` | Sync active account state if you switched manually in the Windscribe app |
| `.\ws-switcher.exe logs [--lines 40]` | Display recent lines from `log.txt` |
| `.\ws-switcher.exe install-task` | Install or update the silent Windows Task Scheduler job |
| `.\ws-switcher.exe uninstall-task` | Remove the Windows Task Scheduler job |
| `.\ws-switcher.exe check-update` | Manually check GitHub Releases for a newer version |
| `.\ws-switcher.exe test-notify [--urgent]` | Test standard or full-screen high-priority Windows notifications |

## FAQ

- **How do I temporarily disable an account?**
  Add `#` at the start of its line in `accounts.txt`.
- **Do I need to restart anything after editing `accounts.txt` or `settings.json`?**
  No — both files are read fresh on every check cycle.
- **How do I keep my configuration when updating to a new release?**
  Keep your `accounts.txt` and `settings.json`, and extract the new release files over the rest of the folder.

## Security & Caveats

- **Local Credentials:** Passwords in `accounts.txt` stay locally on your machine and are passed to `windscribe-cli login` exclusively via `stdin` (never as command-line arguments or in logs). Keep `accounts.txt` private.
- **Minimal Network Footprint:** The only outbound request this tool makes is an optional, read-only `GET` to GitHub's public Releases API once every 12 hours (`check_updates: true`). No telemetry is sent, and no files are downloaded automatically. Set `"check_updates": false` to run 100% offline.
- **CAPTCHA:** Windscribe may occasionally show an interactive puzzle CAPTCHA (especially after rapid back-to-back logins). This tool does **not** bypass CAPTCHAs; it alerts you so you can solve it manually in the Windscribe window.
- **Windows Defender / SmartScreen:** Unsigned PyInstaller `.exe` builds can occasionally trigger antivirus false positives. Every release is built transparently by GitHub Actions with verifiable `SHA256SUMS.txt` hashes — or you can run directly from Python source.

## Roadmap

- [x] **Windows** (10 / 11, 64-bit)
- [ ] **Linux** *(coming soon)*
- [ ] **macOS** *(coming soon)*

## Development

Want to run directly from Python source (zero dependencies), run tests, or contribute? See [DEVELOPMENT.md](DEVELOPMENT.md).

## License

Released under the [MIT License](LICENSE).
