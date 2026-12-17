"""Subprocess wrapper for windscribe-cli.exe."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, Optional

from .parser import WindscribeStatus, contains_any, parse_status_output

DEFAULT_WINDOWS_CLI = r"C:\Program Files\Windscribe\windscribe-cli.exe"
DEFAULT_LINUX_CLI_PATHS: tuple[str, ...] = (
    "/usr/bin/windscribe-cli",
    "/usr/local/bin/windscribe-cli",
    "/opt/windscribe/windscribe-cli",
)
DEFAULT_WINDSCRIBE_PROCESS = "Windscribe.exe"
DEFAULT_LINUX_WINDSCRIBE_PROCESSES: tuple[str, ...] = ("windscribe",)
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


if os.name == "nt":
    from ctypes import wintypes
    _TH32CS_SNAPPROCESS = 0x00000002
    _INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    class _PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ProcessID", wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
            ("th32ModuleID", wintypes.DWORD),
            ("cntThreads", wintypes.DWORD),
            ("th32ParentProcessID", wintypes.DWORD),
            ("pcPriClassBase", wintypes.LONG),
            ("dwFlags", wintypes.DWORD),
            ("szExeFile", wintypes.WCHAR * 260),
        ]

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    _kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    _kernel32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    _kernel32.Process32FirstW.restype = wintypes.BOOL
    _kernel32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PROCESSENTRY32W)]
    _kernel32.Process32NextW.restype = wintypes.BOOL
    _kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    _kernel32.CloseHandle.restype = wintypes.BOOL


def _is_linux_process_running(
    target_names: tuple[str, ...] = DEFAULT_LINUX_WINDSCRIBE_PROCESSES,
    *,
    proc_root: Path = Path("/proc"),
) -> bool:
    """Check Linux `/proc` for a running process matching any exact executable basename.

    Intentionally matches exact process basenames (e.g. `Windscribe` / `windscribe`) and
    ignores `windscribe-helper`, `windscribe-cli`, `windscribe-switcher`, and `ws-switcher`
    so closing the Windscribe desktop app still pauses background checks cleanly.
    """
    targets = {name.lower() for name in target_names}
    if not proc_root.is_dir():
        return True  # Fail-open only if /proc is unavailable
    try:
        entries = list(proc_root.iterdir())
    except OSError:
        return True

    for pid_dir in entries:
        if not pid_dir.name.isdigit():
            continue
        try:
            comm = (pid_dir / "comm").read_text(encoding="utf-8", errors="ignore").strip().lower()
            if comm in targets:
                return True
        except OSError:
            pass
        try:
            raw_cmd = (pid_dir / "cmdline").read_bytes()
            if raw_cmd:
                argv0 = raw_cmd.split(b"\x00", 1)[0].decode("utf-8", errors="ignore").strip()
                if argv0:
                    base = Path(argv0).name.lower()
                    if base in targets:
                        return True
        except OSError:
            pass
    return False


def is_process_running(process_name: str = DEFAULT_WINDSCRIBE_PROCESS) -> bool:
    """Return True if a process with the exact executable name is currently running."""
    if os.name != "nt":
        if sys.platform.startswith("linux"):
            target = process_name[:-4] if process_name.lower().endswith(".exe") else process_name
            return _is_linux_process_running((target,))
        return True
    target = process_name.lower()
    snapshot = _kernel32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
    if not snapshot or snapshot == _INVALID_HANDLE_VALUE:
        return True  # Fail-open only if snapshot fails unexpectedly
    try:
        entry = _PROCESSENTRY32W()
        entry.dwSize = ctypes.sizeof(_PROCESSENTRY32W)
        if not _kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
            return False
        while True:
            if entry.szExeFile.lower() == target:
                return True
            if not _kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                return False
    finally:
        _kernel32.CloseHandle(snapshot)


@dataclass
class CommandResult:
    returncode: int
    stdout: str
    stderr: str

    @property
    def combined(self) -> str:
        parts = [p.strip() for p in (self.stdout, self.stderr) if p and p.strip()]
        return "\n".join(parts)

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@dataclass
class LocationEntry:
    region: str
    city: str
    nickname: str
    is_pro: bool
    raw: str

    @property
    def display_label(self) -> str:
        pro_tag = " (Pro)" if self.is_pro else ""
        if self.city and self.city != self.nickname:
            return f"{self.region} - {self.city} - {self.nickname}{pro_tag}"
        return f"{self.region} - {self.nickname}{pro_tag}"

    @property
    def short_label(self) -> str:
        pro_tag = " (Pro)" if self.is_pro else ""
        if self.city and self.city != self.nickname:
            return f"{self.city} - {self.nickname}{pro_tag}"
        return f"{self.nickname}{pro_tag}"


_LOC_META_RE = re.compile(r"\s*\((?:pro|\d+(?:\.\d+)?\s*[gm]bps)\)", re.IGNORECASE)


def parse_ports_output(output: str) -> list[str]:
    """Parse `windscribe-cli ports <protocol>` output like '443, 80, 53, 123, 1194, 65142'."""
    ports: list[str] = []
    for token in re.split(r"[\s,]+", output or ""):
        token = token.strip()
        if token.isdigit() and token not in ports:
            ports.append(token)
    return ports


def parse_locations_output(output: str) -> list[LocationEntry]:
    """Parse `windscribe-cli locations` lines into structured LocationEntry items.

    Skips the synthetic 'Best Location' row (handled explicitly as 'best').
    """
    entries: list[LocationEntry] = []
    for raw_line in (output or "").splitlines():
        line = raw_line.strip()
        if not line or " - " not in line:
            continue
        if line.lower().startswith("best location"):
            continue
        is_pro = "(pro)" in line.lower()
        cleaned = _LOC_META_RE.sub("", line).strip()
        parts = [p.strip() for p in cleaned.split(" - ") if p.strip()]
        if len(parts) >= 3:
            region = parts[0]
            city = parts[1]
            nickname = " - ".join(parts[2:])
        elif len(parts) == 2:
            region = parts[0]
            city = parts[1]
            nickname = parts[1]
        else:
            continue
        entries.append(
            LocationEntry(
                region=region,
                city=city,
                nickname=nickname,
                is_pro=is_pro,
                raw=line,
            )
        )
    return entries


def find_windscribe_cli(
    configured_path: Optional[str] = None,
    *,
    platform_name: Optional[str] = None,
) -> str:
    """Resolve the path to windscribe-cli executable across Windows and Linux."""
    plat = platform_name or sys.platform
    if configured_path and os.path.isfile(configured_path):
        return configured_path
    found = shutil.which("windscribe-cli") or shutil.which("windscribe-cli.exe")
    if found:
        return found
    if plat.startswith("win"):
        if os.path.isfile(DEFAULT_WINDOWS_CLI):
            return DEFAULT_WINDOWS_CLI
        return configured_path or DEFAULT_WINDOWS_CLI
    for candidate in DEFAULT_LINUX_CLI_PATHS:
        if os.path.isfile(candidate):
            return candidate
    return "windscribe-cli"


class WindscribeCLI:
    """Wrapper around windscribe-cli with safe stdin auth and busy retries."""

    def __init__(
        self,
        cli_path: Optional[str] = None,
        busy_retries: int = 3,
        busy_delay_sec: float = 3.0,
        app_process_name: str = DEFAULT_WINDSCRIBE_PROCESS,
    ) -> None:
        self.cli_path = find_windscribe_cli(cli_path)
        self.busy_retries = busy_retries
        self.busy_delay_sec = busy_delay_sec
        self.app_process_name = app_process_name

    def is_app_running(self) -> bool:
        """Check whether the Windscribe GUI app process is running (without auto-starting it)."""
        return is_process_running(self.app_process_name)

    def _run(
        self,
        args: list[str],
        *,
        stdin_text: Optional[str] = None,
        timeout: int = 60,
    ) -> CommandResult:
        cmd = [self.cli_path, *args]
        last_result: Optional[CommandResult] = None

        for attempt in range(self.busy_retries + 1):
            try:
                proc = subprocess.run(
                    cmd,
                    input=stdin_text,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=timeout,
                    creationflags=_CREATE_NO_WINDOW,
                )
            except FileNotFoundError:
                return CommandResult(
                    returncode=127,
                    stdout="",
                    stderr=f"windscribe-cli not found at: {self.cli_path}",
                )
            except subprocess.TimeoutExpired as exc:
                return CommandResult(
                    returncode=124,
                    stdout=(exc.stdout or "") if isinstance(exc.stdout, str) else "",
                    stderr=f"windscribe-cli timed out after {timeout}s for command: {' '.join(args)}",
                )

            result = CommandResult(proc.returncode, proc.stdout or "", proc.stderr or "")
            last_result = result
            if result.ok:
                return result

            if (
                attempt < self.busy_retries
                and contains_any(result.combined, ("windscribe cli is already running",))
            ):
                time.sleep(self.busy_delay_sec)
                continue
            return result

        assert last_result is not None
        return last_result

    def status(self) -> tuple[CommandResult, Optional[WindscribeStatus]]:
        res = self._run(["status"], timeout=25)
        if not res.ok and not res.stdout.strip():
            return res, None
        parsed = parse_status_output(res.stdout)
        return res, parsed

    def logout(self, keep_firewall: bool = False) -> CommandResult:
        args = ["logout", "on"] if keep_firewall else ["logout"]
        return self._run(args, timeout=30)

    def login(
        self,
        username: str,
        password: str,
        *,
        timeout: int = 90,
        slow_threshold_sec: float = 12.0,
        on_slow_login: Optional[Callable[[], None]] = None,
    ) -> CommandResult:
        """Log in via stdin so password never appears in process command-line arguments.

        On Windows GUI builds, if Windscribe prompts for a Puzzle CAPTCHA, `windscribe-cli login`
        prints 'Logging in' and waits for the user to solve the puzzle in the app window.
        When `on_slow_login` is provided, it is triggered after `slow_threshold_sec` so the user
        gets an immediate Toast notification and can complete the puzzle within `timeout` seconds.
        """
        stdin_payload = f"{username}\n{password}\n"

        cmd = [self.cli_path, "login"]
        try:
            proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding="utf-8",
                errors="replace",
                creationflags=_CREATE_NO_WINDOW,
            )
        except FileNotFoundError:
            return CommandResult(
                returncode=127,
                stdout="",
                stderr=f"windscribe-cli not found at: {self.cli_path}",
            )

        stdout_chunks: list[str] = []
        stderr_chunks: list[str] = []

        def _drain(stream, bucket: list[str]) -> None:
            if stream is None:
                return
            try:
                for line in stream:
                    bucket.append(line)
            finally:
                try:
                    stream.close()
                except OSError:
                    pass

        t_out = threading.Thread(target=_drain, args=(proc.stdout, stdout_chunks), daemon=True)
        t_err = threading.Thread(target=_drain, args=(proc.stderr, stderr_chunks), daemon=True)
        t_out.start()
        t_err.start()

        try:
            if proc.stdin is not None:
                proc.stdin.write(stdin_payload)
                proc.stdin.flush()
                proc.stdin.close()
        except OSError:
            pass

        started = time.monotonic()
        notified_slow = False
        timed_out = False

        while proc.poll() is None:
            elapsed = time.monotonic() - started
            if not notified_slow and on_slow_login is not None and elapsed >= slow_threshold_sec:
                notified_slow = True
                try:
                    on_slow_login()
                except Exception:
                    pass
            if elapsed >= timeout:
                timed_out = True
                try:
                    proc.kill()
                except OSError:
                    pass
                break
            time.sleep(0.5)

        t_out.join(timeout=2.0)
        t_err.join(timeout=2.0)
        stdout_text = "".join(stdout_chunks)
        stderr_text = "".join(stderr_chunks)

        if timed_out:
            hint = (
                "windscribe-cli login timed out (possible CAPTCHA puzzle waiting in Windscribe GUI)"
                if "logging in" in stdout_text.lower()
                else f"windscribe-cli timed out after {timeout}s for command: login"
            )
            extra = f"{stderr_text}\n{hint}".strip() if stderr_text.strip() else hint
            return CommandResult(returncode=124, stdout=stdout_text, stderr=extra)

        return CommandResult(returncode=proc.returncode or 0, stdout=stdout_text, stderr=stderr_text)

    def connect(
        self,
        location: Optional[str] = None,
        protocol: Optional[str] = None,
        timeout: int = 60,
    ) -> CommandResult:
        args = ["connect"]
        if location:
            args.append(location)
        if protocol:
            args.append(protocol)
        return self._run(args, timeout=timeout)

    def ports(self, protocol: str, timeout: int = 15) -> tuple[CommandResult, list[str]]:
        res = self._run(["ports", protocol], timeout=timeout)
        if not res.ok:
            return res, []
        return res, parse_ports_output(res.stdout)

    def locations(self, timeout: int = 20) -> tuple[CommandResult, list[LocationEntry]]:
        res = self._run(["locations"], timeout=timeout)
        if not res.ok:
            return res, []
        return res, parse_locations_output(res.stdout)
