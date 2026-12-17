"""Cross-platform background task scheduling: Windows Task Scheduler, Linux systemd --user, and Linux crontab."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from .config import resolve_app_root

DEFAULT_TASK_NAME = "WindscribeSwitcher"
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
CRON_MARKER_PREFIX = "# windscribe-switcher"


def resolve_pythonw_executable() -> str:
    """Return pythonw.exe next to current Python interpreter on Windows (falls back to sys.executable)."""
    exe = Path(sys.executable)
    if os.name == "nt":
        pythonw = exe.with_name("pythonw.exe")
        if pythonw.is_file():
            return str(pythonw)
    return str(exe)


def resolve_background_command(*, platform_name: str | None = None) -> tuple[str, str]:
    """Return (executable, arguments) for silent background execution.

    Windows frozen EXE mode prefers `ws-switcher-bg.exe` (windowless) next to the running EXE.
    Linux frozen mode uses the `ws-switcher` binary directly (no console popup on Linux).
    Source mode uses `pythonw.exe` (Windows) or `sys.executable` (Linux) with `-m windscribe_switcher check`.
    """
    plat = platform_name or sys.platform
    if getattr(sys, "frozen", False):
        exe_path = Path(sys.executable).resolve()
        if plat.startswith("win"):
            bg_exe = exe_path.with_name("ws-switcher-bg.exe")
            target = bg_exe if bg_exe.is_file() else exe_path
            return str(target), "check"
        return str(exe_path), "check"
    if plat.startswith("win"):
        return resolve_pythonw_executable(), "-m windscribe_switcher check"
    return str(Path(sys.executable).resolve()), "-m windscribe_switcher check"


# ---------------------------------------------------------------------------
# Windows Task Scheduler helpers
# ---------------------------------------------------------------------------


def build_task_xml(
    *,
    interval_minutes: int,
    command_exe: str,
    working_dir: str,
    user_id: str,
    arguments: str = "-m windscribe_switcher check",
) -> str:
    """Build a Windows Task Scheduler 1.2 XML definition (UTF-16 compatible)."""
    start_boundary = (datetime.now() + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%S")

    return f"""<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Periodically checks Windscribe VPN account quota and status and switches to backup account on failure.</Description>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <Repetition>
        <Interval>PT{int(interval_minutes)}M</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
      <StartBoundary>{escape(start_boundary)}</StartBoundary>
      <Enabled>true</Enabled>
    </TimeTrigger>
    <LogonTrigger>
      <Enabled>true</Enabled>
      <UserId>{escape(user_id)}</UserId>
      <Delay>PT1M</Delay>
    </LogonTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>{escape(user_id)}</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <AllowHardTerminate>true</AllowHardTerminate>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>false</RunOnlyIfNetworkAvailable>
    <IdleSettings>
      <StopOnIdleEnd>false</StopOnIdleEnd>
      <RestartOnIdle>false</RestartOnIdle>
    </IdleSettings>
    <AllowStartOnDemand>true</AllowStartOnDemand>
    <Enabled>true</Enabled>
    <Hidden>false</Hidden>
    <RunOnlyIfIdle>false</RunOnlyIfIdle>
    <WakeToRun>false</WakeToRun>
    <ExecutionTimeLimit>PT5M</ExecutionTimeLimit>
    <Priority>7</Priority>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>{escape(command_exe)}</Command>
      <Arguments>{escape(arguments)}</Arguments>
      <WorkingDirectory>{escape(working_dir)}</WorkingDirectory>
    </Exec>
  </Actions>
</Task>
"""


def _current_windows_user() -> str:
    domain = os.environ.get("USERDOMAIN", "")
    user = os.environ.get("USERNAME", "")
    if domain and user:
        return f"{domain}\\{user}"
    return user


# ---------------------------------------------------------------------------
# Linux systemd --user & crontab helpers
# ---------------------------------------------------------------------------


def _linux_unit_base(task_name: str) -> str:
    if task_name == DEFAULT_TASK_NAME:
        return "windscribe-switcher"
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", task_name.strip()).strip("-").lower()
    return slug or "windscribe-switcher"


def _linux_cron_marker(task_name: str) -> str:
    unit = _linux_unit_base(task_name)
    if unit == "windscribe-switcher":
        return CRON_MARKER_PREFIX
    return f"{CRON_MARKER_PREFIX}:{unit}"


def _systemd_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def build_systemd_service(
    *,
    command_exe: str,
    arguments: str,
    working_dir: str,
) -> str:
    """Build a Linux `systemd --user` oneshot service unit."""
    exec_line = f"{_systemd_quote(command_exe)} {arguments}".strip()
    return (
        "[Unit]\n"
        "Description=Windscribe Switcher automatic account check\n"
        "\n"
        "[Service]\n"
        "Type=oneshot\n"
        f"WorkingDirectory={_systemd_quote(working_dir)}\n"
        f"ExecStart={exec_line}\n"
    )


def build_systemd_timer(
    *,
    interval_minutes: int,
    service_name: str = "windscribe-switcher.service",
) -> str:
    """Build a Linux `systemd --user` timer unit."""
    mins = max(1, int(interval_minutes))
    return (
        "[Unit]\n"
        "Description=Run Windscribe Switcher check periodically\n"
        "\n"
        "[Timer]\n"
        "OnBootSec=1min\n"
        f"OnUnitActiveSec={mins}min\n"
        "AccuracySec=15s\n"
        f"Unit={service_name}\n"
        "\n"
        "[Install]\n"
        "WantedBy=timers.target\n"
    )


def build_cron_schedule(interval_minutes: int) -> str:
    """Convert an interval in minutes (1..1440) into a standard 5-field cron schedule."""
    mins = max(1, min(1440, int(interval_minutes)))
    if mins == 1:
        return "* * * * *"
    if mins < 60:
        return f"*/{mins} * * * *"
    if mins == 60:
        return "0 * * * *"
    if mins >= 1440:
        return "0 0 * * *"
    hours = max(1, min(23, mins // 60))
    return f"0 */{hours} * * *"


def upsert_cron_entry(
    existing_crontab: str,
    *,
    interval_minutes: int,
    command_exe: str,
    arguments: str,
    working_dir: str,
    marker: str = CRON_MARKER_PREFIX,
) -> str:
    """Insert or replace the tagged Windscribe Switcher line in a user crontab."""
    cleaned_lines = [
        line for line in existing_crontab.splitlines() if marker not in line
    ]
    schedule = build_cron_schedule(interval_minutes)
    cmd = f"cd {shlex.quote(working_dir)} && {shlex.quote(command_exe)} {arguments}".strip()
    entry = f"{schedule} {cmd} >/dev/null 2>&1 {marker}"
    cleaned_lines.append(entry)
    return "\n".join(cleaned_lines).strip() + "\n"


def remove_cron_entry(
    existing_crontab: str,
    *,
    marker: str = CRON_MARKER_PREFIX,
) -> tuple[str, bool]:
    """Remove tagged Windscribe Switcher lines from a user crontab."""
    lines = existing_crontab.splitlines()
    kept = [line for line in lines if marker not in line]
    removed = len(kept) != len(lines)
    updated = ("\n".join(kept).strip() + "\n") if kept else ""
    return updated, removed


def _systemd_user_dir() -> Path:
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else (Path.home() / ".config")
    return base / "systemd" / "user"


def _is_systemd_user_available() -> bool:
    if not shutil.which("systemctl"):
        return False
    try:
        proc = subprocess.run(
            ["systemctl", "--user", "show-environment"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.returncode == 0
    except OSError:
        return False


def _read_user_crontab() -> tuple[bool, str]:
    if not shutil.which("crontab"):
        return False, ""
    try:
        proc = subprocess.run(["crontab", "-l"], capture_output=True, text=True, timeout=10)
    except OSError:
        return False, ""
    if proc.returncode == 0:
        return True, proc.stdout
    combined = (proc.stdout + "\n" + proc.stderr).lower()
    if "no crontab" in combined:
        return True, ""
    return False, (proc.stderr or proc.stdout).strip()


def _write_user_crontab(content: str) -> tuple[bool, str]:
    if not shutil.which("crontab"):
        return False, "crontab command not found."
    try:
        if not content.strip():
            proc = subprocess.run(["crontab", "-r"], capture_output=True, text=True, timeout=10)
            if proc.returncode == 0 or "no crontab" in (proc.stderr or "").lower():
                return True, ""
            return False, (proc.stderr or proc.stdout).strip()
        proc = subprocess.run(
            ["crontab", "-"],
            input=content,
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode == 0:
            return True, ""
        return False, (proc.stderr or proc.stdout).strip()
    except OSError as exc:
        return False, str(exc)


def _install_linux_task(task_name: str, interval_minutes: int) -> tuple[bool, str]:
    command_exe, arguments = resolve_background_command()
    working_dir = str(resolve_app_root())
    unit = _linux_unit_base(task_name)
    marker = _linux_cron_marker(task_name)

    if _is_systemd_user_available():
        unit_dir = _systemd_user_dir()
        unit_dir.mkdir(parents=True, exist_ok=True)
        service_name = f"{unit}.service"
        timer_name = f"{unit}.timer"
        (unit_dir / service_name).write_text(
            build_systemd_service(
                command_exe=command_exe,
                arguments=arguments,
                working_dir=working_dir,
            ),
            encoding="utf-8",
        )
        (unit_dir / timer_name).write_text(
            build_systemd_timer(
                interval_minutes=interval_minutes,
                service_name=service_name,
            ),
            encoding="utf-8",
        )
        # Clean any stale cron entry so background checks never double-run
        ok_cron, existing_cron = _read_user_crontab()
        if ok_cron and marker in existing_cron:
            updated_cron, _ = remove_cron_entry(existing_cron, marker=marker)
            _write_user_crontab(updated_cron)

        subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, text=True, timeout=10)
        proc = subprocess.run(
            ["systemctl", "--user", "enable", "--now", timer_name],
            capture_output=True,
            text=True,
            timeout=15,
        )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode == 0:
            runner = Path(command_exe).name
            return True, f"systemd user timer '{timer_name}' installed (every {interval_minutes} min, via {runner})."
        return False, f"Failed to enable systemd timer '{timer_name}': {output}"

    ok_read, existing_or_err = _read_user_crontab()
    if ok_read:
        updated = upsert_cron_entry(
            existing_or_err,
            interval_minutes=interval_minutes,
            command_exe=command_exe,
            arguments=arguments,
            working_dir=working_dir,
            marker=marker,
        )
        ok_write, write_err = _write_user_crontab(updated)
        if ok_write:
            runner = Path(command_exe).name
            return True, f"Crontab task installed (every {interval_minutes} min, via {runner})."
        return False, f"Failed to write user crontab: {write_err}"

    return False, "Neither 'systemctl --user' nor 'crontab' is available to schedule background checks."


def _uninstall_linux_task(task_name: str) -> tuple[bool, str]:
    unit = _linux_unit_base(task_name)
    marker = _linux_cron_marker(task_name)
    removed_parts: list[str] = []

    unit_dir = _systemd_user_dir()
    service_path = unit_dir / f"{unit}.service"
    timer_path = unit_dir / f"{unit}.timer"
    if _is_systemd_user_available():
        subprocess.run(
            ["systemctl", "--user", "disable", "--now", f"{unit}.timer"],
            capture_output=True,
            text=True,
            timeout=15,
        )
    had_unit = False
    for path in (timer_path, service_path):
        if path.exists():
            try:
                path.unlink()
                had_unit = True
            except OSError:
                pass
    if had_unit:
        if _is_systemd_user_available():
            subprocess.run(["systemctl", "--user", "daemon-reload"], capture_output=True, text=True, timeout=10)
        removed_parts.append(f"systemd timer '{unit}.timer'")

    ok_read, existing = _read_user_crontab()
    if ok_read:
        updated, had_cron = remove_cron_entry(existing, marker=marker)
        if had_cron:
            ok_write, err = _write_user_crontab(updated)
            if not ok_write:
                return False, f"Failed to remove crontab entry: {err}"
            removed_parts.append("crontab entry")

    if removed_parts:
        return True, f"Removed background task ({', '.join(removed_parts)})."
    return False, f"Background task '{task_name}' is not installed."


def _query_linux_task_status(task_name: str) -> tuple[bool, str]:
    unit = _linux_unit_base(task_name)
    marker = _linux_cron_marker(task_name)
    unit_dir = _systemd_user_dir()
    timer_path = unit_dir / f"{unit}.timer"
    service_path = unit_dir / f"{unit}.service"

    if timer_path.exists():
        status_label = "Disabled"
        if _is_systemd_user_available():
            proc = subprocess.run(
                ["systemctl", "--user", "is-active", f"{unit}.timer"],
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode == 0 and proc.stdout.strip() == "active":
                status_label = "Ready"
        exec_line = ""
        if service_path.exists():
            for line in service_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("ExecStart="):
                    exec_line = line.split("=", 1)[1].strip()
                    break
        lines = [
            "Backend:      systemd --user",
            f"Unit:         {unit}.timer",
            f"Status:       {status_label}",
        ]
        if exec_line:
            lines.append(f"Task To Run:  {exec_line}")
        return True, "\n".join(lines)

    ok_read, existing = _read_user_crontab()
    if ok_read:
        for line in existing.splitlines():
            if marker in line:
                return True, f"Backend:      crontab\nStatus:       Ready\nEntry:        {line.strip()}"

    return False, f"Background task '{task_name}' is not installed."


# ---------------------------------------------------------------------------
# Public cross-platform API
# ---------------------------------------------------------------------------


def install_task(
    *,
    task_name: str = DEFAULT_TASK_NAME,
    interval_minutes: int = 1,
) -> tuple[bool, str]:
    if interval_minutes < 1 or interval_minutes > 1440:
        return False, "Interval must be between 1 and 1440 minutes."
    if sys.platform.startswith("linux"):
        return _install_linux_task(task_name, interval_minutes)
    if os.name != "nt":
        return False, "Background task scheduling is currently supported on Windows and Linux."

    command_exe, arguments = resolve_background_command()
    working_dir = str(resolve_app_root())
    user_id = _current_windows_user()
    xml_text = build_task_xml(
        interval_minutes=interval_minutes,
        command_exe=command_exe,
        arguments=arguments,
        working_dir=working_dir,
        user_id=user_id,
    )

    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            suffix=".xml",
            encoding="utf-16",
            delete=False,
        ) as fh:
            fh.write(xml_text)
            tmp_path = fh.name

        proc = subprocess.run(
            ["schtasks.exe", "/Create", "/TN", task_name, "/XML", tmp_path, "/F"],
            capture_output=True,
            text=True,
            timeout=20,
            creationflags=_CREATE_NO_WINDOW,
        )
        output = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode == 0:
            runner = Path(command_exe).name
            return True, f"Scheduled task '{task_name}' installed (every {interval_minutes} min, silent via {runner})."
        return False, f"Failed to install scheduled task (exit {proc.returncode}): {output}"
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def uninstall_task(task_name: str = DEFAULT_TASK_NAME) -> tuple[bool, str]:
    if sys.platform.startswith("linux"):
        return _uninstall_linux_task(task_name)
    if os.name != "nt":
        return False, "Background task scheduling is currently supported on Windows and Linux."
    proc = subprocess.run(
        ["schtasks.exe", "/Delete", "/TN", task_name, "/F"],
        capture_output=True,
        text=True,
        timeout=20,
        creationflags=_CREATE_NO_WINDOW,
    )
    output = (proc.stdout + "\n" + proc.stderr).strip()
    if proc.returncode == 0:
        return True, f"Scheduled task '{task_name}' removed."
    return False, f"Could not remove scheduled task '{task_name}': {output}"


def query_task_status(task_name: str = DEFAULT_TASK_NAME) -> tuple[bool, str]:
    if sys.platform.startswith("linux"):
        return _query_linux_task_status(task_name)
    if os.name != "nt":
        return False, "Background task scheduling is currently supported on Windows and Linux."
    proc = subprocess.run(
        ["schtasks.exe", "/Query", "/TN", task_name, "/FO", "LIST", "/V"],
        capture_output=True,
        text=True,
        timeout=20,
        creationflags=_CREATE_NO_WINDOW,
    )
    if proc.returncode != 0:
        return False, f"Scheduled task '{task_name}' is not installed."
    wanted = ("TaskName", "Status", "Next Run Time", "Last Run Time", "Last Result", "Task To Run")
    lines = []
    seen_keys: set[str] = set()
    for line in proc.stdout.splitlines():
        if ":" in line:
            key = line.split(":", 1)[0].strip()
            if key in wanted and key not in seen_keys:
                seen_keys.add(key)
                lines.append(line.strip())
    return True, "\n".join(lines) if lines else proc.stdout.strip()
