"""Read-only GitHub Releases update checker (notify-only, never downloads or modifies binaries)."""

from __future__ import annotations

import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from . import GITHUB_REPO, __version__
from .config import AppState, Settings
from .notify import Notifier

_NUM_RE = re.compile(r"\d+")


@dataclass
class ReleaseInfo:
    tag: str
    version: str
    url: str


def parse_semver(version_text: str) -> tuple[int, ...]:
    """Extract numeric version tuple from strings like 'v1.2.3' or '1.0.0-beta1'."""
    cleaned = (version_text or "").strip().lstrip("vV")
    core = cleaned.split("-", 1)[0]
    nums = [int(m) for m in _NUM_RE.findall(core)]
    return tuple(nums) if nums else (0,)


def is_newer_version(latest: str, current: str = __version__) -> bool:
    """Return True if `latest` is strictly newer than `current`."""
    a = parse_semver(latest)
    b = parse_semver(current)
    max_len = max(len(a), len(b))
    a_pad = a + (0,) * (max_len - len(a))
    b_pad = b + (0,) * (max_len - len(b))
    return a_pad > b_pad


def fetch_latest_release(
    repo: str = GITHUB_REPO,
    timeout: float = 5.0,
) -> Optional[ReleaseInfo]:
    """Perform a read-only GET against GitHub's latest release API.

    Sends no user data or telemetry. Returns None silently on offline/rate-limit/404 errors.
    """
    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        api_url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"windscribe-switcher/{__version__}",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return None
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError):
        return None

    tag = str(data.get("tag_name") or "").strip()
    html_url = str(data.get("html_url") or f"https://github.com/{repo}/releases").strip()
    if not tag:
        return None
    return ReleaseInfo(tag=tag, version=tag.lstrip("vV"), url=html_url)


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def check_for_update_if_due(
    *,
    settings: Settings,
    state: AppState,
    notifier: Notifier,
    logger: logging.Logger,
    now: datetime,
    current_version: str = __version__,
    fetcher: Callable[[], Optional[ReleaseInfo]] = fetch_latest_release,
) -> Optional[ReleaseInfo]:
    """Check GitHub Releases at most once every `update_check_interval_hours` (default 12h).

    Notifies the user once per new release tag with the browser download URL.
    """
    if not settings.check_updates:
        return None

    interval_hours = max(1.0, float(settings.update_check_interval_hours))
    last_dt = _parse_iso(state.last_update_check)
    if last_dt is not None and (now - last_dt) < timedelta(hours=interval_hours):
        return None

    state.last_update_check = now.isoformat(timespec="seconds")
    release = fetcher()
    if release is None:
        logger.debug("Update check skipped or unavailable (offline / no public release).")
        return None

    state.latest_known_version = release.tag
    if not is_newer_version(release.version, current_version):
        logger.debug("Windscribe Switcher is up to date (current=%s, latest=%s).", current_version, release.tag)
        return None

    notify_key = f"update:{release.tag}"
    if notify_key not in state.notified_keys:
        logger.info("New Windscribe Switcher update available: %s -> %s (%s)", current_version, release.tag, release.url)
        notifier.send(
            f"Windscribe Switcher {release.tag} Available",
            f"Current: v{current_version}. Download in browser:\n{release.url}",
        )
        state.notified_keys[notify_key] = now.isoformat(timespec="seconds")

    return release
