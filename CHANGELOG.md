# Changelog

All notable changes to **Windscribe Switcher** will be documented in this file.

## [Unreleased]
- Ship a ready-to-edit `accounts.txt` directly inside the Windows release ZIP (from `accounts.example.txt`).
- Add Windows Terminal preview screenshot (`docs/status-preview.svg`) to all READMEs.
- Add GitHub bug report issue template and expanded unit tests (urgent toast XML, CAPTCHA timeout fallback, comment-only `accounts.txt`).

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
