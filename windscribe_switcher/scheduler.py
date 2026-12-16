"""Windows Task Scheduler registration for silent background checks."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from xml.sax.saxutils import escape

from .config import resolve_app_root

DEFAULT_TASK_NAME = "WindscribeSwitcher"
_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def resolve_pythonw_executable() -> str:
    """Return pythonw.exe next to current Python interpreter (falls back to sys.executable)."""
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    if pythonw.is_file():
        return str(pythonw)
    return str(exe)


def resolve_background_command() -> tuple[str, str]:
    """Return (executable, arguments) for silent Task Scheduler execution.

    In frozen EXE mode, prefers `ws-switcher-bg.exe` (windowless) next to the running EXE.
    In Python source mode, uses `pythonw.exe -m windscribe_switcher check`.
    """
    if getattr(sys, "frozen", False):
        exe_path = Path(sys.executable).resolve()
        bg_exe = exe_path.with_name("ws-switcher-bg.exe")
        target = bg_exe if bg_exe.is_file() else exe_path
        return str(target), "check"
    return resolve_pythonw_executable(), "-m windscribe_switcher check"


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


def install_task(
    *,
    task_name: str = DEFAULT_TASK_NAME,
    interval_minutes: int = 1,
) -> tuple[bool, str]:
    if os.name != "nt":
        return False, "Windows Task Scheduler is only available on Windows."
    if interval_minutes < 1 or interval_minutes > 1440:
        return False, "Interval must be between 1 and 1440 minutes."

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
    if os.name != "nt":
        return False, "Windows Task Scheduler is only available on Windows."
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
    if os.name != "nt":
        return False, "Windows Task Scheduler is only available on Windows."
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
