# Development & Running from Source

`windscribe-switcher` is written using **pure Python standard library** (zero third-party runtime dependencies).

## Prerequisites

- **Windows 10 / 11 (64-bit)**
- **Python 3.10+**
- **Windscribe Desktop 2.25+** (`C:\Program Files\Windscribe\windscribe-cli.exe`)

## Running from Python Source

```powershell
git clone https://github.com/alirezanick66/windscribe-switcher.git
cd windscribe-switcher
copy accounts.example.txt accounts.txt
# Edit accounts.txt with your username:password lines
.\ws-switcher.cmd status
.\ws-switcher.cmd install-task
```

When running from source, `install-task` automatically registers `pythonw.exe -m windscribe_switcher check` in Windows Task Scheduler (completely silent, no console popup).

## Project Structure

```text
windscribe-switcher/
├── windscribe_switcher/
│   ├── __init__.py       # Version and GitHub repository metadata
│   ├── __main__.py       # `python -m windscribe_switcher` entry point
│   ├── cli.py            # CLI argument parser and commands
│   ├── config.py         # Portable accounts.txt, settings.json, state.json, logging, lockfile
│   ├── engine.py         # Multi-account switching logic, cooldowns, reconnect fallback
│   ├── menu.py           # Interactive Modern Card console menu (double-click launch)
│   ├── notify.py         # Native Windows Toast notifications (including full-screen urgent alerts)
│   ├── parser.py         # `windscribe-cli status` parsing and error classification
│   ├── scheduler.py      # Windows Task Scheduler XML generation and registration
│   ├── updater.py        # Read-only GitHub Releases update checker (12h throttle)
│   └── windscribe.py     # `windscribe-cli.exe` subprocess wrapper and Win32 process check
├── tests/
│   └── test_switcher.py  # Offline unit test suite
├── entrypoint.py         # PyInstaller entry point for Windows EXE builds
├── ws-switcher.cmd       # Windows batch wrapper for Python source execution
└── .github/workflows/    # CI tests and automated Windows Release EXE pipeline
```

## Running Tests

```powershell
python -m compileall -q windscribe_switcher tests entrypoint.py
python -m unittest discover -s tests -v
```

## Building Portable Windows `.exe` Locally

```powershell
pip install pyinstaller
pyinstaller --onedir --console --name ws-switcher --noconfirm entrypoint.py
pyinstaller --onedir --noconsole --name ws-switcher-bg --noconfirm entrypoint.py
copy dist\ws-switcher-bg\ws-switcher-bg.exe dist\ws-switcher\ws-switcher-bg.exe
```

## Contributing

1. Fork the repository and create a feature branch.
2. Add or update unit tests in `tests/test_switcher.py`.
3. Ensure `python -m unittest discover -s tests -v` passes before opening a Pull Request.
