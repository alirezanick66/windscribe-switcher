# Changelog

All notable changes to **Windscribe Switcher** will be documented in this file.

## [1.1.0] - 2026-12-16
- Add Modern Card Hybrid interactive console menu (`menu.py`) when launching `ws-switcher.exe` with no arguments (double-click friendly, live quota bar, up to 7 accounts + `+N more`, empty `accounts.txt` warning, `[1] Install Auto-Task` first, dynamic check interval, and Enter-to-refresh).
- Add interactive account picker under `[4] Switch Account Now` (press Enter for next available or choose a specific account by number/username), allow manual switch into a single configured account when `active_account` is unset, and suppress unnecessary urgent alarm toasts on failed manual switches.
- Hide expired cooldown labels in the interactive dashboard once their `retry_after` time has passed, and use Windows 10 `conhost`-safe prompt symbols.
- Add `docs/menu-preview.svg` to all READMEs (`EN`, `FA`, `ZH-CN`) and update automated GitHub Release notes for the new double-click workflow.

## [1.0.2] - 2026-12-16
- Ship a ready-to-edit `accounts.txt` directly inside the Windows release ZIP (generated from `accounts.example.txt`).
- Silence repetitive per-minute `OK` heartbeat lines in `switcher.log` (moved to `DEBUG`) so `ws-switcher logs` highlights actual switches, CAPTCHA alerts, and errors.
- Trim unused Python stdlib modules (`tkinter`, `sqlite3`, `unittest`, `pydoc`, etc.) from the Windows portable `.exe` build for a smaller release archive.
- Add exact Windows Terminal status preview (`docs/status-preview.svg`) to all READMEs, plus GitHub bug report template and 3 new unit tests.

## [1.0.1] - 2026-12-16
- Upgrade urgent alerts (CAPTCHA / all accounts exhausted) to high-priority Windows Toast notifications (`scenario="alarm"`, `ToastNotificationPriority.High`) so they appear even in full-screen mode, with the short `Windows Message Nudge` sound.
- Add `ws-switcher test-notify --urgent` flag.
- Fix `Data usage` parser for plural `bytes` unit (e.g., `0 bytes / 10.00 GB`).
- Polish trilingual READMEs (`EN`, `FA`, `ZH-CN`) and move developer / Python source instructions to `DEVELOPMENT.md`.

## [1.0.0] - 2026-12-16
- Initial public-ready Windows release (`ws-switcher.exe` + windowless `ws-switcher-bg.exe` via GitHub Actions + `SHA256SUMS.txt`).
- Automatic multi-account switching on configurable data quota (`>= 95%`) and account/login errors while ignoring temporary network drops (`SSL error`, `No API connectivity`, `Internet: Unavailable`).
- Read-only GitHub Releases update checker (manual `check-update` and passive 12-hour check).
- Trilingual documentation (`README.md`, `README.fa.md`, `README.zh.md`) and MIT License.
