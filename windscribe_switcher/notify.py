"""Native desktop notifications: Windows WinRT Toast and Linux libnotify (`notify-send`)."""

from __future__ import annotations

import base64
import logging
import os
import shutil
import subprocess
import sys
from typing import Mapping
from xml.sax.saxutils import escape

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Registered built-in AUMID on Windows 10/11 that displays toast notifications without extra setup
_POWERSHELL_AUMID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"


def _build_linux_notify_cmd(
    title: str,
    message: str,
    *,
    urgent: bool = False,
    notify_send_bin: str = "notify-send",
) -> list[str]:
    """Build a `notify-send` command with critical urgency for urgent CAPTCHA/exhausted alerts."""
    urgency = "critical" if urgent else "normal"
    return [
        notify_send_bin,
        "-a",
        "Windscribe Switcher",
        "-u",
        urgency,
        title,
        message,
    ]


def _has_linux_display_session(env: Mapping[str, str] | None = None) -> bool:
    source = env if env is not None else os.environ
    return bool(
        source.get("DISPLAY")
        or source.get("WAYLAND_DISPLAY")
        or source.get("DBUS_SESSION_BUS_ADDRESS")
    )


def _build_toast_ps_script(title: str, message: str, *, urgent: bool = False) -> str:
    safe_title = escape(title)
    safe_message = escape(message)

    if urgent:
        # `scenario="alarm"` + High priority lets urgent alerts (e.g. CAPTCHA) break through
        # Windows Focus Assist ("Alarms only" during full-screen mode) and remain visible.
        # Silence the default alarm loop and play the clean Windows Message Nudge sound once.
        xml_doc = (
            "<toast scenario='alarm'>"
            "<visual><binding template='ToastGeneric'>"
            f"<text>{safe_title}</text>"
            f"<text>{safe_message}</text>"
            "</binding></visual>"
            "<audio silent='true' />"
            "<actions>"
            "<action content='OK' arguments='dismiss' activationType='system' />"
            "</actions>"
            "</toast>"
        )
        priority_line = "$toast.Priority = [Windows.UI.Notifications.ToastNotificationPriority]::High\n"
        sound_line = (
            "$wav = Join-Path $env:WINDIR 'Media\\Windows Message Nudge.wav'\n"
            "if (Test-Path $wav) { (New-Object System.Media.SoundPlayer $wav).PlaySync() }\n"
        )
    else:
        xml_doc = (
            "<toast duration='long'>"
            "<visual><binding template='ToastGeneric'>"
            f"<text>{safe_title}</text>"
            f"<text>{safe_message}</text>"
            "</binding></visual>"
            "</toast>"
        )
        priority_line = ""
        sound_line = ""

    # Pass XML via UTF-8 Base64 inside PowerShell to avoid quoting/Unicode issues
    b64_xml = base64.b64encode(xml_doc.encode("utf-8")).decode("ascii")
    return (
        "$ErrorActionPreference = 'Stop'\n"
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null\n"
        "[Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime] | Out-Null\n"
        f"$xmlText = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String('{b64_xml}'))\n"
        "$xml = New-Object Windows.Data.Xml.Dom.XmlDocument\n"
        "$xml.LoadXml($xmlText)\n"
        "$toast = [Windows.UI.Notifications.ToastNotification]::new($xml)\n"
        f"{priority_line}"
        f"$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{_POWERSHELL_AUMID}')\n"
        "$notifier.Show($toast)\n"
        f"{sound_line}"
    )


class Notifier:
    """Sends native desktop notifications (Windows Toast / Linux notify-send)."""

    def __init__(self, enabled: bool = True, logger: logging.Logger | None = None) -> None:
        self.enabled = enabled
        self.logger = logger

    def _send_linux(self, title: str, message: str, *, urgent: bool = False) -> bool:
        notify_bin = shutil.which("notify-send")
        if not notify_bin or not _has_linux_display_session():
            if self.logger:
                self.logger.info(
                    "Notification (Linux headless / notify-send unavailable): %s - %s",
                    title,
                    message,
                )
            return False

        cmd = _build_linux_notify_cmd(title, message, urgent=urgent, notify_send_bin=notify_bin)
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=10,
            )
            if proc.returncode != 0:
                if self.logger:
                    self.logger.warning(
                        "Linux notify-send failed (exit %s): %s",
                        proc.returncode,
                        (proc.stderr or proc.stdout).strip(),
                    )
                return False
            return True
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            if self.logger:
                self.logger.warning("Linux notify-send error: %s", exc)
            return False

    def send(self, title: str, message: str, *, urgent: bool = False) -> bool:
        if not self.enabled:
            return False
        if sys.platform.startswith("linux"):
            return self._send_linux(title, message, urgent=urgent)
        if os.name != "nt":
            if self.logger:
                self.logger.info("Notification (unsupported OS): %s - %s", title, message)
            return False

        script = _build_toast_ps_script(title, message, urgent=urgent)
        encoded = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
        try:
            proc = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-WindowStyle",
                    "Hidden",
                    "-EncodedCommand",
                    encoded,
                ],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=_CREATE_NO_WINDOW,
            )
            if proc.returncode != 0:
                if self.logger:
                    self.logger.warning(
                        "Windows Toast notification failed (exit %s): %s",
                        proc.returncode,
                        (proc.stderr or proc.stdout).strip(),
                    )
                return False
            return True
        except Exception as exc:  # pragma: no cover - defensive runtime guard
            if self.logger:
                self.logger.warning("Windows Toast notification error: %s", exc)
            return False
