<div align="center">

# Windscribe Switcher

**English** | [فارسی](README.fa.md) | [简体中文](README.zh.md)

[![CI](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml/badge.svg)](https://github.com/alirezanick66/windscribe-switcher/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/alirezanick66/windscribe-switcher)](https://github.com/alirezanick66/windscribe-switcher/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Platform: Windows](https://img.shields.io/badge/Platform-Windows-0078D6.svg)](#roadmap)

Lightweight, portable, zero-dependency CLI tool for **automatically switching to a backup Windscribe VPN account** via `windscribe-cli`.

*Unofficial community tool — not affiliated with or endorsed by Windscribe.*

</div>

---

## Features

- **Automatic Data Quota Failover:** Switches to the next account in `accounts.txt` when usage reaches **`95%`** (configurable).
- **Account Error Detection:** Automatically switches on account/login errors, unexpected logouts, or `You are out of data` — while safely **ignoring temporary network drops** (`Internet: Unavailable`, `SSL error`, `No API connectivity`).
- **Respects Closed App:** Checks whether `Windscribe.exe` is running before calling `windscribe-cli`, so it never re-opens Windscribe after you close it.
- **Preserves Firewall & Location:** Keeps the Windscribe firewall active (`logout on`) when enabled, and reconnects automatically to your previous server (or configured fallback `location` & `protocol`).
- **CAPTCHA Alert:** If Windscribe prompts for a manual puzzle CAPTCHA during login, sends a Windows Toast notification after 12 seconds and waits up to 90 seconds so you can complete it and let auto-reconnect finish.
- **Anti-Bounce Cooldown:** Prevents infinite switching loops when accounts are exhausted or unavailable.
- **Silent 1-Minute Background Task:** One-command Windows Task Scheduler setup (`ws-switcher-bg.exe` or `pythonw.exe`) with zero flashing console windows.
- **Read-Only Update Check:** Checks GitHub Releases once every 12 hours (or manually via `check-update`) and notifies you with the download link — never downloads or modifies binaries automatically.

## Prerequisites

- **Windows 10 / 11** *(Linux & macOS support coming soon — see [Roadmap](#roadmap))*
- **Windscribe Desktop 2.25+** installed (`C:\Program Files\Windscribe\windscribe-cli.exe`)
- **Python 3.10+** *(only if running from source; not needed for the portable `.exe` release)*

## Quick Start

### Option 1: Portable Windows Release (No Python Required)
1. Download `windscribe-switcher-windows-x64.zip` from [GitHub Releases](https://github.com/alirezanick66/windscribe-switcher/releases) and extract it to any folder.
2. Copy `accounts.example.txt` to `accounts.txt` and add your Windscribe accounts in priority order (`username:password` — **use your username, not email**):
   ```text
   primary_username:primary_password
   backup_username:backup_password
   ```
   *(Lines starting with `#` are ignored — handy for temporarily disabling an account.)*
3. Register the silent 1-minute Windows Task Scheduler job:
   ```powershell
   .\ws-switcher.exe install-task
   ```

### Option 2: Run from Python Source (Zero Dependencies)
```powershell
git clone https://github.com/alirezanick66/windscribe-switcher.git
cd windscribe-switcher
copy accounts.example.txt accounts.txt
# Edit accounts.txt with your username:password lines
.\ws-switcher.cmd install-task
```

## Configuration (`settings.json`)

All settings live in a portable `settings.json` right next to the tool:

| Key | Default | Description |
|---|---|---|
| `threshold_percent` | `95` | Switch when data usage reaches this percentage |
| `protocol` | `"ikev2:500"` | Protocol (and optional `:port`) used on reconnect |
| `location` | `"best"` | Target location after switching |
| `preserve_location` | `true` | Try reconnecting to the previous location first (`false` = always use `location`) |
| `interval_minutes` | `1` | Task Scheduler check interval in minutes |
| `notifications` | `true` | Enable native Windows Toast notifications |
| `check_updates` | `true` | Read-only check against GitHub Releases every 12 hours |
| `skip_when_app_not_running` | `true` | Skip checks when `Windscribe.exe` is closed |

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

Use `.\ws-switcher.exe` (portable release) or `.\ws-switcher.cmd` (Python source):

| Command | Description |
|---|---|
| `status` | Show live Windscribe status, loaded accounts, remaining data, and scheduled task |
| `check [--dry-run]` | Run one check and switch if triggered (`--dry-run` simulates without switching) |
| `switch [username]` | Manually switch to the next account or a specific username |
| `set-active <username>` | Sync active account state if you switched manually in the Windscribe GUI |
| `logs [--lines 40]` | Display recent lines from `switcher.log` |
| `install-task` | Install or update the silent Windows Task Scheduler job |
| `uninstall-task` | Remove the Windows Task Scheduler job |
| `check-update` | Manually check GitHub Releases for a newer version |
| `test-notify` | Send a test Windows Toast notification |

## Security & Caveats

- **Local Credentials:** Passwords in `accounts.txt` are stored locally on your machine and passed to `windscribe-cli login` exclusively via `stdin` (never as command-line arguments or in logs). Keep `accounts.txt` private and never commit it to Git (it is in `.gitignore`).
- **Minimal Network Footprint:** The only outbound network request this tool makes is an optional, read-only `GET` to GitHub's public Releases API once every 12 hours (`check_updates: true`). No telemetry or user data is ever sent, and no files are ever downloaded automatically. Set `"check_updates": false` to make it 100% offline.
- **CAPTCHA:** Windscribe may occasionally show an interactive puzzle CAPTCHA (especially after rapid back-to-back logins). This tool does **not** bypass CAPTCHAs; it notifies you so you can solve it manually in the Windscribe window.
- **Windows Defender / SmartScreen:** Unsigned PyInstaller `.exe` builds can occasionally trigger antivirus false positives. Every release is built transparently by GitHub Actions with verifiable `SHA256SUMS.txt` hashes — or you can run directly from the zero-dependency Python source.

## Roadmap

- [x] **Windows** (Portable `.exe` + Python source + Task Scheduler + Toast notifications)
- [ ] **Linux** (`systemd` user timer / `cron` + `notify-send`) — *coming soon*
- [ ] **macOS** (`launchd` agent + `osascript` notifications) — *coming soon*
- [ ] Optional tunnel connectivity health checks

## License

Released under the [MIT License](LICENSE).
