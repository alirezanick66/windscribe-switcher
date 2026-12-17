"""Portable configuration (accounts.txt, settings.json), state, logging, and locking."""

from __future__ import annotations

import json
import logging
import os
import sys
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Any, Iterator, Optional


def resolve_app_root() -> Path:
    """Return project root in source mode, or the executable directory in frozen EXE mode."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


PROJECT_ROOT = resolve_app_root()


@dataclass
class Account:
    username: str
    password: str


def default_windscribe_cli_path() -> str:
    """Return the default windscribe-cli path for the current OS (empty triggers PATH discovery)."""
    if os.name == "nt":
        return r"C:\Program Files\Windscribe\windscribe-cli.exe"
    return ""


@dataclass
class Settings:
    threshold_percent: float = 95.0
    protocol: str = "ikev2:500"
    location: str = "best"
    preserve_location: bool = True
    interval_minutes: int = 1
    notifications: bool = True
    failover_on_logged_out: bool = True
    skip_when_app_not_running: bool = True
    auto_connect_after_switch: bool = True
    recheck_delay_seconds: int = 5
    data_cooldown_hours: float = 24.0
    error_cooldown_hours: float = 6.0
    check_updates: bool = True
    update_check_interval_hours: float = 12.0
    windscribe_cli_path: str = field(default_factory=default_windscribe_cli_path)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Settings":
        known = set(cls.__dataclass_fields__.keys())
        kwargs = {k: v for k, v in data.items() if k in known}
        return cls(**kwargs)


@dataclass
class FailedAccountInfo:
    reason: str
    category: str
    since: str
    retry_after: str
    needs_manual_action: bool = False


@dataclass
class AppState:
    active_account: Optional[str] = None
    last_check: Optional[str] = None
    last_switch: Optional[dict[str, Any]] = None
    consecutive_ipc_errors: int = 0
    failed_accounts: dict[str, FailedAccountInfo] = field(default_factory=dict)
    notified_keys: dict[str, str] = field(default_factory=dict)
    last_update_check: Optional[str] = None
    latest_known_version: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppState":
        failed: dict[str, FailedAccountInfo] = {}
        for username, info in (data.get("failed_accounts") or {}).items():
            failed[username] = FailedAccountInfo(
                reason=info.get("reason", ""),
                category=info.get("category", "unknown_error"),
                since=info.get("since", ""),
                retry_after=info.get("retry_after", ""),
                needs_manual_action=bool(info.get("needs_manual_action", False)),
            )
        return cls(
            active_account=data.get("active_account"),
            last_check=data.get("last_check"),
            last_switch=data.get("last_switch"),
            consecutive_ipc_errors=int(data.get("consecutive_ipc_errors", 0)),
            failed_accounts=failed,
            notified_keys=dict(data.get("notified_keys") or {}),
            last_update_check=data.get("last_update_check"),
            latest_known_version=data.get("latest_known_version"),
        )


def parse_accounts_text(text: str) -> list[Account]:
    """Parse accounts.txt lines of `username:password`. Blank lines and `#` comments are skipped."""
    accounts: list[Account] = []
    seen: set[str] = set()
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or ":" not in raw_line:
            continue
        user_part, pass_part = raw_line.split(":", 1)
        username = user_part.strip()
        password = pass_part.rstrip("\r\n")
        if not username or not password or username in seen:
            continue
        seen.add(username)
        accounts.append(Account(username=username, password=password))
    return accounts


class Storage:
    """Portable storage located inside the project folder (or a custom directory)."""

    def __init__(self, data_dir: Optional[Path] = None) -> None:
        self.data_dir = Path(data_dir) if data_dir else PROJECT_ROOT
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.accounts_path = self.data_dir / "accounts.txt"
        self.settings_path = self.data_dir / "settings.json"
        self.state_path = self.data_dir / "state.json"
        self.log_path = self.data_dir / "log.txt"
        self.lock_path = self.data_dir / "switcher.lock"

    def load_accounts(self) -> list[Account]:
        if not self.accounts_path.exists():
            return []
        text = self.accounts_path.read_text(encoding="utf-8-sig")
        return parse_accounts_text(text)

    def load_settings(self) -> Settings:
        if not self.settings_path.exists():
            return Settings()
        raw = json.loads(self.settings_path.read_text(encoding="utf-8-sig"))
        return Settings.from_dict(raw)

    def save_settings(self, settings: Settings) -> None:
        self._atomic_write(self.settings_path, json.dumps(settings.to_dict(), indent=2, ensure_ascii=False) + "\n")

    def load_state(self) -> AppState:
        if not self.state_path.exists():
            return AppState()
        try:
            raw = json.loads(self.state_path.read_text(encoding="utf-8"))
            return AppState.from_dict(raw)
        except (json.JSONDecodeError, OSError):
            return AppState()

    def save_state(self, state: AppState) -> None:
        self._atomic_write(self.state_path, json.dumps(state.to_dict(), indent=2, ensure_ascii=False) + "\n")

    @staticmethod
    def _atomic_write(path: Path, text: str) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)

    def create_logger(self, verbose: bool = False) -> logging.Logger:
        logger = logging.getLogger(f"windscribe_switcher.{self.data_dir}")
        logger.setLevel(logging.DEBUG if verbose else logging.INFO)
        logger.propagate = False
        if not logger.handlers:
            file_handler = RotatingFileHandler(
                self.log_path,
                maxBytes=1_000_000,
                backupCount=3,
                encoding="utf-8",
            )
            file_handler.setFormatter(
                logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")
            )
            logger.addHandler(file_handler)
        return logger

    @contextmanager
    def acquire_lock(self) -> Iterator[bool]:
        """Acquire a non-blocking exclusive OS file lock to prevent overlapping runs."""
        fh = open(self.lock_path, "a+b")
        locked = False
        try:
            if os.name == "nt":
                import msvcrt

                fh.seek(0)
                if fh.tell() == 0:
                    fh.write(b"0")
                    fh.flush()
                fh.seek(0)
                try:
                    msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                    locked = True
                except OSError:
                    locked = False
            else:
                import fcntl

                try:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    locked = True
                except OSError:
                    locked = False
            yield locked
        finally:
            if locked:
                try:
                    if os.name == "nt":
                        import msvcrt

                        fh.seek(0)
                        msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        import fcntl

                        fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
            fh.close()
