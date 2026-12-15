"""Native Windows Toast notifications using built-in Windows PowerShell 5.1 WinRT."""

from __future__ import annotations

import base64
import logging
import os
import subprocess
from xml.sax.saxutils import escape

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
# Registered built-in AUMID on Windows 10/11 that displays toast notifications without extra setup
_POWERSHELL_AUMID = r"{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe"


def _build_toast_ps_script(title: str, message: str) -> str:
    safe_title = escape(title)
    safe_message = escape(message)
    xml_doc = (
        "<toast>"
        "<visual><binding template='ToastGeneric'>"
        f"<text>{safe_title}</text>"
        f"<text>{safe_message}</text>"
        "</binding></visual>"
        "</toast>"
    )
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
        f"$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('{_POWERSHELL_AUMID}')\n"
        "$notifier.Show($toast)\n"
    )


class Notifier:
    """Sends Windows Toast notifications (with optional disable switch)."""

    def __init__(self, enabled: bool = True, logger: logging.Logger | None = None) -> None:
        self.enabled = enabled
        self.logger = logger

    def send(self, title: str, message: str) -> bool:
        if not self.enabled:
            return False
        if os.name != "nt":
            if self.logger:
                self.logger.info("Notification (non-Windows): %s - %s", title, message)
            return False

        script = _build_toast_ps_script(title, message)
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
