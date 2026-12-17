# Development & Running from Source

`windscribe-switcher` is written using **pure Python standard library** (zero third-party runtime dependencies).

## Prerequisites

- **Windows 10 / 11 (64-bit)** or **Linux (64-bit)**
- **Python 3.10+**
- **Windscribe Desktop 2.25+** (`C:\Program Files\Windscribe\windscribe-cli.exe` on Windows, or `windscribe-cli` in `PATH` / `/opt/windscribe/windscribe-cli` on Linux)

## Running from Python Source

### Windows (PowerShell)

```powershell
git clone https://github.com/alirezanick66/windscribe-switcher.git
cd windscribe-switcher
copy accounts.example.txt accounts.txt
# Edit accounts.txt with your username:password lines
.\ws-switcher.cmd
```

On Windows, `install-task` registers `pythonw.exe -m windscribe_switcher check` in Windows Task Scheduler (completely silent, no console popup).

### Linux (Bash)

```bash
git clone https://github.com/alirezanick66/windscribe-switcher.git
cd windscribe-switcher
cp accounts.example.txt accounts.txt
# Edit accounts.txt with your username:password lines
chmod +x ws-switcher.sh
./ws-switcher.sh
```

On Linux, `install-task` installs a `systemd --user` timer (`windscribe-switcher.timer`) and automatically falls back to user `crontab` if `systemd --user` is not active.

## Project Structure

```text
windscribe-switcher/
├── windscribe_switcher/
│   ├── __init__.py       # Version and GitHub repository metadata
│   ├── __main__.py       # `python -m windscribe_switcher` entry point
│   ├── cli.py            # CLI argument parser and commands
│   ├── config.py         # Portable accounts.txt, settings.json, state.json, log.txt, lockfile
│   ├── engine.py         # Multi-account switching logic, cooldowns, reconnect fallback
│   ├── menu.py           # Interactive Modern Card console menu (double-click / terminal launch)
│   ├── notify.py         # Native desktop notifications (Windows WinRT Toast & Linux notify-send)
│   ├── parser.py         # `windscribe-cli status` parsing and error classification
│   ├── scheduler.py      # Background scheduler (Windows Task Scheduler, Linux systemd --user & crontab)
│   ├── updater.py        # Read-only GitHub Releases update checker (12h throttle)
│   └── windscribe.py     # `windscribe-cli` subprocess wrapper & process check (Win32 / Linux /proc)
├── tests/
│   └── test_switcher.py  # Offline cross-platform unit test suite
├── entrypoint.py         # PyInstaller entry point for Windows & Linux portable builds
├── ws-switcher.cmd       # Windows batch wrapper for Python source execution
├── ws-switcher.sh        # Linux shell wrapper for Python source execution
└── .github/workflows/    # CI tests and automated Windows & Linux Release pipelines
```

## Running Tests

```bash
python -m compileall -q windscribe_switcher tests entrypoint.py
python -m unittest discover -s tests -v
```

## Building Portable Binaries Locally

### Windows

```powershell
pip install pyinstaller
pyinstaller --onedir --console --name ws-switcher --noconfirm entrypoint.py
pyinstaller --onedir --noconsole --name ws-switcher-bg --noconfirm entrypoint.py
copy dist\ws-switcher-bg\ws-switcher-bg.exe dist\ws-switcher\ws-switcher-bg.exe
```

### Linux

```bash
pip install pyinstaller
pyinstaller --onedir --console --name ws-switcher --noconfirm entrypoint.py
./dist/ws-switcher/ws-switcher --version
```

## Contributing

1. Fork the repository and create a feature branch.
2. Add or update unit tests in `tests/test_switcher.py`.
3. Ensure `python -m unittest discover -s tests -v` passes before opening a Pull Request.
