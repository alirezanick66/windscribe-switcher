# Changelog

All notable changes to **Windscribe Switcher** will be documented in this file.

## [1.0.0] - 2026-12-16
- **Interactive Double-Click Menu:** Launch `ws-switcher.exe` directly for a live dashboard with VPN status, visual quota bar, account list (up to 7 accounts + `+N more`), interactive account picker under `[3] Switch Account Now`, Enter-to-refresh, and one-key task install (`[1]`).
- **Built-In Settings Menu (`[4] Settings`):** Pick live Windscribe protocols/ports (`protocol:port`) and Free or All Country/Region locations directly from `windscribe-cli` with zero manual typing, toggle `Preserve Location`, and optionally reconnect immediately.
- **Automatic Quota & Account Failover:** Automatically switches accounts when data usage reaches the configurable threshold (`>= 95%`) or on account/login errors and unexpected logouts — while safely ignoring temporary network drops (`Internet: Unavailable`, `SSL error`, `No API connectivity`) and never auto-launching a closed Windscribe app.
- **High-Priority Full-Screen CAPTCHA Alerts:** Shows a high-priority Windows Toast (`scenario="alarm"`, `Windows Message Nudge`) if login pauses on a puzzle CAPTCHA, waiting up to 90 seconds so auto-reconnect completes once solved.
- **Firewall & Location Preservation:** Keeps Windscribe Firewall enabled across switches (`logout on`) and reconnects to the previous location (or configured `location` & `protocol`).
- **Silent 1-Minute Background Task:** One-command Windows Task Scheduler registration using windowless `ws-switcher-bg.exe` and clean event-only logging in `log.txt`.
- **Read-Only Update Checker:** Checks GitHub Releases every 12 hours (or via `check-update`) without downloading or modifying any files (disable via `"check_updates": false`).
- **Portable Windows Release:** Ready-to-edit `accounts.txt`, `settings.json`, trilingual docs (`EN`, `FA`, `ZH-CN`), and verifiable `SHA256SUMS.txt`.
