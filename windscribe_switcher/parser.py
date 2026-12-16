"""Parsing and classification of windscribe-cli status and command outputs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

_UNIT_TO_MB = {
    "b": 1.0 / (1024.0 * 1024.0),
    "byte": 1.0 / (1024.0 * 1024.0),
    "bytes": 1.0 / (1024.0 * 1024.0),
    "kb": 1.0 / 1024.0,
    "kib": 1.0 / 1024.0,
    "mb": 1.0,
    "mib": 1.0,
    "gb": 1024.0,
    "gib": 1024.0,
    "tb": 1024.0 * 1024.0,
    "tib": 1024.0 * 1024.0,
}

_SIZE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([a-zA-Z]+)\s*$")

# Known account/quota error substrings from windscribe-cli & troubleshooting docs
OUT_OF_DATA_PATTERNS = (
    "out of data",
    "data limit",
    "quota exceeded",
    "exceeded your data",
)

ACCOUNT_ERROR_PATTERNS = (
    "account disabled",
    "account is disabled",
    "account banned",
    "account suspended",
    "session expired",
    "session invalid",
    "not logged in",
    "username or password is incorrect",
    "invalid credentials",
    "expired",
    "banned",
    "suspended",
)

CAPTCHA_PATTERNS = (
    "captcha",
    "human verification",
    "complete puzzle",
    "possible captcha",
)

TRANSIENT_CLI_PATTERNS = (
    "windscribe cli is already running",
    "aborting: app did not start in time",
    "aborting: ipc communication error",
    "connection has been overridden by another command",
)

NETWORK_ERROR_PATTERNS = (
    "ssl error",
    "no api connectivity",
    "internet connectivity is not available",
    "network",
    "timed out",
    "timeout",
    "connection reset",
    "could not resolve",
    "dns",
    "certificate",
    "handshake",
    "unreachable",
    "socket",
    "api error",
    "server error",
    "service unavailable",
    "bad gateway",
    "502",
    "503",
    "504",
)


@dataclass
class DataUsage:
    raw: str
    used_mb: Optional[float]
    limit_mb: Optional[float]
    unlimited: bool = False

    @property
    def remaining_mb(self) -> Optional[float]:
        if self.unlimited or self.used_mb is None or self.limit_mb is None:
            return None
        return max(0.0, self.limit_mb - self.used_mb)

    @property
    def percent_used(self) -> Optional[float]:
        if self.unlimited or self.used_mb is None or self.limit_mb is None or self.limit_mb <= 0:
            return None
        return min(100.0, (self.used_mb / self.limit_mb) * 100.0)


@dataclass
class WindscribeStatus:
    login: str = ""
    connection: str = ""
    protocol: str = ""
    ip: str = ""
    firewall: str = ""
    data_usage: Optional[DataUsage] = None
    internet: str = ""

    @property
    def is_logged_in(self) -> bool:
        return self.login.strip().lower() == "logged in"

    @property
    def is_logged_out(self) -> bool:
        return self.login.strip().lower() == "logged out"

    @property
    def is_logging_in(self) -> bool:
        return self.login.strip().lower() == "logging in"

    @property
    def login_error(self) -> Optional[str]:
        val = self.login.strip()
        if val.lower().startswith("error:"):
            return val.split(":", 1)[1].strip()
        return None

    @property
    def is_connected(self) -> bool:
        return self.connection.strip().lower().startswith("connected to ")

    @property
    def is_connecting_or_disconnecting(self) -> bool:
        low = self.connection.strip().lower()
        return low.startswith("connecting") or low.startswith("disconnecting")

    @property
    def is_busy(self) -> bool:
        return self.is_logging_in or self.is_connecting_or_disconnecting

    @property
    def connection_error(self) -> Optional[str]:
        val = self.connection.strip()
        if val.lower().startswith("error:"):
            return val.split(":", 1)[1].strip()
        return None

    @property
    def connected_location_raw(self) -> Optional[str]:
        """Return raw location from 'Connected to <Location> [(note)]'."""
        val = self.connection.strip()
        prefix = "connected to "
        if not val.lower().startswith(prefix):
            return None
        loc = val[len(prefix) :].strip()
        # Strip trailing status notes like "(checking the connection)"
        loc = re.sub(r"\s*\([^)]*\)\s*$", "", loc).strip()
        return loc or None

    @property
    def firewall_enabled(self) -> bool:
        return self.firewall.strip().lower() in ("on", "always on")

    @property
    def is_internet_unavailable(self) -> bool:
        return self.internet.strip().lower() == "unavailable"


def parse_size_to_mb(text: str) -> Optional[float]:
    """Convert a human-readable byte size (e.g. '4.46 GB', '512 MB') into MiB/MB."""
    match = _SIZE_RE.match(text)
    if not match:
        return None
    value = float(match.group(1))
    unit = match.group(2).lower()
    factor = _UNIT_TO_MB.get(unit)
    if factor is None:
        return None
    return value * factor


def parse_data_usage(value: str) -> Optional[DataUsage]:
    """Parse strings like '4.46 GB / 10.00 GB' or '1.20 GB / Unlimited'."""
    if not value or "/" not in value:
        return None
    left, right = [part.strip() for part in value.split("/", 1)]
    used_mb = parse_size_to_mb(left)
    if right.lower() == "unlimited":
        return DataUsage(raw=value, used_mb=used_mb, limit_mb=None, unlimited=True)
    limit_mb = parse_size_to_mb(right)
    if used_mb is None or limit_mb is None:
        return None
    return DataUsage(raw=value, used_mb=used_mb, limit_mb=limit_mb, unlimited=False)


def parse_status_output(output: str) -> WindscribeStatus:
    """Parse `windscribe-cli status` key-value lines into a WindscribeStatus object."""
    fields: dict[str, str] = {}
    for line in output.splitlines():
        if ":" not in line:
            continue
        key, val = line.split(":", 1)
        norm_key = key.strip().lower()
        fields[norm_key] = val.strip()

    data_usage = parse_data_usage(fields.get("data usage", ""))
    return WindscribeStatus(
        login=fields.get("login", ""),
        connection=fields.get("connection", ""),
        protocol=fields.get("protocol", ""),
        ip=fields.get("ip", ""),
        firewall=fields.get("firewall", ""),
        data_usage=data_usage,
        internet=fields.get("internet", ""),
    )


def extract_connect_candidates(location_raw: Optional[str]) -> list[str]:
    """Return ordered connect targets for a status location like 'Frankfurt - Sausage Party'.

    `windscribe-cli connect` accepts city, nickname, region, or ISO code, but
    may reject the combined 'City - Nickname' string. Try nickname, then city, then full.
    """
    if not location_raw:
        return []
    parts = [p.strip() for p in location_raw.split(" - ") if p.strip()]
    candidates: list[str] = []
    if len(parts) >= 2:
        # Nickname is typically the most specific target; city is broader fallback
        candidates.append(parts[-1])
        candidates.append(parts[0])
    else:
        candidates.append(location_raw.strip())
    return list(dict.fromkeys(candidates))


def contains_any(text: str, patterns: tuple[str, ...]) -> bool:
    low = (text or "").lower()
    return any(p in low for p in patterns)


def classify_error_text(text: str) -> str:
    """Classify an error message into a failover category."""
    if contains_any(text, OUT_OF_DATA_PATTERNS):
        return "out_of_data"
    if contains_any(text, CAPTCHA_PATTERNS):
        return "captcha_required"
    if contains_any(text, TRANSIENT_CLI_PATTERNS):
        return "transient_cli"
    if contains_any(text, NETWORK_ERROR_PATTERNS):
        return "network_error"
    if contains_any(text, ACCOUNT_ERROR_PATTERNS):
        return "account_error"
    return "unknown_error"
