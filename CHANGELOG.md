# Changelog

All notable changes to **Windscribe Switcher** will be documented in this file.

## [1.2.0] - 2026-12-17
- **Full Linux (64-bit) Support:** Added portable `windscribe-switcher-linux-x64.tar.gz` release builds (compiled on Ubuntu 22.04 for broad `glibc >= 2.35` distro compatibility) plus `./ws-switcher.sh` for running directly from Python source.
- **Linux CLI Discovery & `/proc` App Detection:** Automatically discovers `windscribe-cli` from `PATH`, `/usr/bin/windscribe-cli`, or `/opt/windscribe/windscribe-cli`, and checks `/proc` for `Windscribe` (ignoring `windscribe-helper` so closing the desktop app pauses checks just like Windows).
- **Linux Background Scheduling (`systemd --user` + `crontab` Fallback):** `install-task`, `uninstall-task`, and `status` now manage native `systemd --user` timers automatically and fall back cleanly to user `crontab` on non-systemd setups (e.g., WSL or minimal distros).
- **Linux Desktop Notifications (`notify-send`):** Sends native `libnotify` notifications (`-u critical` for CAPTCHA / action-required alerts) with silent log-only fallback on headless servers.
- **Unified Multi-Platform Releases:** GitHub Actions now builds both Windows ZIP and Linux `.tar.gz` archives in parallel with a single combined `SHA256SUMS.txt`.

## [1.1.0] - 2026-12-16
- **One-Key Open Releases in Browser:** Added `[1] Open in browser` directly inside `[6] Check Updates` so users can launch the GitHub Releases page in their default browser without copy-pasting.
- **Expanded & Deduplicated Trilingual FAQ (`EN`, `FA`, `ZH-CN`):** Consolidated security/privacy/SmartScreen answers into `FAQ`, added unlimited accounts, Windscribe Free (10 GB) support, closed-app & network-drop safety, normal login CAPTCHA verification, and update checks.
- **Obsidian & GitHub-Friendly Documentation:** Rewrote all three READMEs with zero layout HTML wrappers (`<div>`/`<p>`/`<img>`) and a clean collapsible `Advanced: CLI Commands & Manual Config` section.
- **Cleaner Portable ZIP:** Removed duplicate `README*.md` files from the Windows Release archive (keeping `ws-switcher.exe`, `ws-switcher-bg.exe`, `accounts.txt`, `settings.json`, and `LICENSE`).

## [1.0.0] - 2026-12-16
- **Interactive Double-Click Menu:** Launch `ws-switcher.exe` directly for a live dashboard with VPN status, visual quota bar, account list (up to 7 accounts + `+N more`), interactive account picker under `[3] Switch Account Now`, Enter-to-refresh, and one-key task install (`[1]`).
- **Built-In Settings Menu (`[4] Settings`):** Pick live Windscribe protocols/ports (`protocol:port`) and Free or All Country/Region locations directly from `windscribe-cli` with zero manual typing, toggle `Preserve Location`, and optionally reconnect immediately.
- **Automatic Quota & Account Failover:** Automatically switches accounts when data usage reaches the configurable threshold (`>= 95%`) or on account/login errors and unexpected logouts — while safely ignoring temporary network drops (`Internet: Unavailable`, `SSL error`, `No API connectivity`) and never auto-launching a closed Windscribe app.
- **High-Priority Full-Screen CAPTCHA Alerts:** Shows a high-priority Windows Toast (`scenario="alarm"`, `Windows Message Nudge`) if login pauses on a puzzle CAPTCHA, waiting up to 90 seconds so auto-reconnect completes once solved.
- **Firewall & Location Preservation:** Keeps Windscribe Firewall enabled across switches (`logout on`) and reconnects to the previous location (or configured `location` & `protocol`).
- **Silent 1-Minute Background Task:** One-command Windows Task Scheduler registration using windowless `ws-switcher-bg.exe` and clean event-only logging in `log.txt`.
- **Read-Only Update Checker:** Checks GitHub Releases every 12 hours (or via `check-update`) without downloading or modifying any files (disable via `"check_updates": false`).
- **Portable Windows Release:** Ready-to-edit `accounts.txt`, `settings.json`, trilingual docs (`EN`, `FA`, `ZH-CN`), and verifiable `SHA256SUMS.txt`.
