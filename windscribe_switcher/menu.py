"""Interactive Modern Card TUI menu shown when ws-switcher is launched with no arguments."""

from __future__ import annotations

import ctypes
import os
import re
import sys
import webbrowser
from datetime import datetime, timezone
from typing import Any, Callable, Optional

from . import GITHUB_REPO, __version__
from .config import Account, AppState, Settings, Storage
from .parser import WindscribeStatus, extract_connect_candidates
from .scheduler import DEFAULT_TASK_NAME, query_task_status
from .windscribe import LocationEntry, WindscribeCLI

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_CARD_INNER_WIDTH = 64
_MAX_VISIBLE_ACCOUNTS = 7

# ANSI palette (renders cleanly on Windows 10/11 Console & Windows Terminal)
_RESET = "\x1b[0m"
_BOLD = "\x1b[1m"
_DIM = "\x1b[2m"
_CYAN = "\x1b[96m"
_BLUE = "\x1b[94m"
_GREEN = "\x1b[92m"
_YELLOW = "\x1b[93m"
_RED = "\x1b[91m"
_GRAY = "\x1b[90m"
_WHITE = "\x1b[97m"


def enable_windows_ansi() -> bool:
    """Enable UTF-8 and ANSI VT100 escape sequences on Windows Console."""
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

    if os.name != "nt":
        return True
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if not kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            return False
        # ENABLE_VIRTUAL_TERMINAL_PROCESSING = 0x0004
        return bool(kernel32.SetConsoleMode(handle, mode.value | 0x0004))
    except Exception:
        return False


def strip_ansi(text: str) -> str:
    return _ANSI_RE.sub("", text)


def truncate_plain(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    if max_len <= 1:
        return text[:max_len]
    return text[: max_len - 1] + "…"


def _card_row(content: str, border_color: str = _CYAN, inner_width: int = _CARD_INNER_WIDTH) -> str:
    visible = len(strip_ansi(content))
    pad = max(0, inner_width - visible)
    return f"{border_color}│{_RESET}{content}{' ' * pad}{border_color}│{_RESET}"


def _card_divider(title: str = "", border_color: str = _CYAN, inner_width: int = _CARD_INNER_WIDTH) -> str:
    if not title:
        return f"{border_color}├{'─' * inner_width}┤{_RESET}"
    label = f" {title} "
    remaining = max(0, inner_width - len(label))
    left = remaining // 2
    right = remaining - left
    return f"{border_color}├{'─' * left}{_WHITE}{_BOLD}{label}{_RESET}{border_color}{'─' * right}┤{_RESET}"


def _card_top(title: str = "", border_color: str = _CYAN, inner_width: int = _CARD_INNER_WIDTH) -> str:
    if not title:
        return f"{border_color}╭{'─' * inner_width}╮{_RESET}"
    label = f" {title} "
    remaining = max(0, inner_width - len(label))
    left = remaining // 2
    right = remaining - left
    return f"{border_color}╭{'─' * left}{_GRAY}{label}{border_color}{'─' * right}╮{_RESET}"


def _card_bottom(border_color: str = _CYAN, inner_width: int = _CARD_INNER_WIDTH) -> str:
    return f"{border_color}╰{'─' * inner_width}╯{_RESET}"


def _quota_bar(percent: float, width: int = 16) -> str:
    clamped = max(0.0, min(100.0, percent))
    filled = int(round((clamped / 100.0) * width))
    empty = width - filled
    bar_color = _RED if clamped >= 90 else (_YELLOW if clamped >= 75 else _CYAN)
    return f"{bar_color}{'█' * filled}{_GRAY}{'░' * empty}{_RESET}"


def _is_cooldown_active(retry_after: str, now: datetime) -> bool:
    if not retry_after:
        return True
    try:
        dt = datetime.fromisoformat(retry_after)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return now < dt
    except ValueError:
        return True


def _parse_task_badge(task_installed: bool, task_info: str, interval_minutes: int) -> str:
    if not task_installed:
        return f"{_YELLOW}● Task: Off{_RESET}"
    low = task_info.lower()
    if "disabled" in low:
        return f"{_YELLOW}● Task: Disabled{_RESET}"
    return f"{_GREEN}● Task: Ready ({interval_minutes}m){_RESET}"


def render_dashboard(
    *,
    settings: Settings,
    accounts: list[Account],
    state: AppState,
    live_status: Optional[WindscribeStatus],
    app_running: bool,
    task_installed: bool,
    task_info: str,
    now: Optional[datetime] = None,
) -> str:
    """Render the Modern Card Hybrid dashboard string (pure function for easy unit testing)."""
    current_time = now or datetime.now(timezone.utc)
    lines: list[str] = []

    # --- Top Status + Accounts Card ---
    lines.append(_card_top(border_color=_CYAN))

    left_hdr = f" {_WHITE}{_BOLD}WINDSCRIBE SWITCHER{_RESET} {_GRAY}v{__version__}{_RESET}"
    right_hdr = _parse_task_badge(task_installed, task_info, settings.interval_minutes)
    gap = max(1, _CARD_INNER_WIDTH - len(strip_ansi(left_hdr)) - len(strip_ansi(right_hdr)) - 1)
    lines.append(_card_row(f"{left_hdr}{' ' * gap}{right_hdr} ", border_color=_CYAN))
    lines.append(_card_divider(border_color=_CYAN))

    # VPN Status Row
    if not app_running:
        vpn_line = f" {_GRAY}VPN   :{_RESET} {_YELLOW}● Windscribe app is closed{_RESET}"
    elif live_status is None:
        vpn_line = f" {_GRAY}VPN   :{_RESET} {_RED}● Cannot reach windscribe-cli{_RESET}"
    elif live_status.is_connected:
        proto = truncate_plain(f" ({live_status.protocol})", 22) if live_status.protocol else ""
        max_loc = max(8, _CARD_INNER_WIDTH - 22 - len(proto))
        loc = truncate_plain(live_status.connected_location_raw or "Connected", max_loc)
        vpn_line = f" {_GRAY}VPN   :{_RESET} {_GREEN}● Connected{_RESET} {_WHITE}{loc}{_RESET}{_GRAY}{proto}{_RESET}"
    elif live_status.is_logged_out:
        vpn_line = f" {_GRAY}VPN   :{_RESET} {_RED}● Logged out{_RESET}"
    elif live_status.login_error:
        err = truncate_plain(live_status.login_error, 38)
        vpn_line = f" {_GRAY}VPN   :{_RESET} {_RED}● Error: {err}{_RESET}"
    else:
        conn = truncate_plain(live_status.connection or "Disconnected", 36)
        vpn_line = f" {_GRAY}VPN   :{_RESET} {_YELLOW}● {conn}{_RESET}"
    lines.append(_card_row(vpn_line, border_color=_CYAN))

    # Quota Row
    if live_status and live_status.data_usage:
        du = live_status.data_usage
        if du.unlimited:
            quota_line = f" {_GRAY}Quota :{_RESET} {_GREEN}Unlimited{_RESET} {_GRAY}({du.raw}){_RESET}"
        elif du.percent_used is not None:
            bar = _quota_bar(du.percent_used)
            raw_short = truncate_plain(du.raw, 20)
            quota_line = (
                f" {_GRAY}Quota :{_RESET} {bar} {_WHITE}{du.percent_used:4.1f}%{_RESET} "
                f"{_GRAY}({raw_short} · {settings.threshold_percent:.0f}%){_RESET}"
            )
        else:
            quota_line = f" {_GRAY}Quota :{_RESET} {_GRAY}{truncate_plain(du.raw, 48)}{_RESET}"
    else:
        quota_line = f" {_GRAY}Quota :{_RESET} {_GRAY}n/a (switch limit >= {settings.threshold_percent:.0f}%){_RESET}"
    lines.append(_card_row(quota_line, border_color=_CYAN))

    # Accounts Section inside Card
    lines.append(_card_divider("Accounts (accounts.txt)", border_color=_CYAN))
    if not accounts:
        lines.append(_card_row(f"  {_YELLOW}{_BOLD}! No accounts found in accounts.txt{_RESET}", border_color=_CYAN))
        lines.append(
            _card_row(
                f"  {_GRAY}Open accounts.txt and add username:password lines.{_RESET}",
                border_color=_CYAN,
            )
        )
    else:
        visible_accounts = _select_visible_accounts(accounts, state.active_account, _MAX_VISIBLE_ACCOUNTS)
        for acc in visible_accounts:
            uname = truncate_plain(acc.username, 22)
            is_active = state.active_account == acc.username
            cd = state.failed_accounts.get(acc.username)
            cd_active = cd is not None and _is_cooldown_active(cd.retry_after, current_time)
            if is_active:
                row = f"  {_GREEN}{_BOLD}▸ {uname:<22}{_RESET} {_GREEN}ACTIVE{_RESET}"
            elif cd_active and cd is not None:
                cat = truncate_plain(cd.category, 20)
                row = f"  {_GRAY}  {uname:<22}{_RESET} {_YELLOW}COOLDOWN ({cat}){_RESET}"
            else:
                row = f"  {_WHITE}  {uname:<22}{_RESET} {_GRAY}READY{_RESET}"
            lines.append(_card_row(row, border_color=_CYAN))

        extra = len(accounts) - len(visible_accounts)
        if extra > 0:
            lines.append(_card_row(f"  {_GRAY}  +{extra} more in accounts.txt{_RESET}", border_color=_CYAN))

    lines.append(_card_bottom(border_color=_CYAN))

    # --- Actions Card ---
    lines.append(_card_top("Actions", border_color=_GRAY))
    actions = [
        ("1", "Install Auto-Task", f"run silently every {settings.interval_minutes} min"),
        ("2", "Full Status", "detailed VPN, accounts & task"),
        ("3", "Switch Account Now", "switch to next available"),
        ("4", "Settings", "protocol & location from CLI"),
        ("5", "View Logs", "show recent log.txt"),
        ("6", "Check Updates", "check GitHub Releases"),
        ("7", "Test Notification", "test full-screen alert"),
        ("8", "Uninstall Auto-Task", "disable background switching"),
    ]
    for key, label, desc in actions:
        row = f"  {_CYAN}{_BOLD}[{key}]{_RESET} {_WHITE}{label:<21}{_RESET} {_GRAY}— {desc}{_RESET}"
        lines.append(_card_row(row, border_color=_GRAY))
    lines.append(_card_row(f"  {_GRAY}[0] Exit{_RESET}", border_color=_GRAY))
    lines.append(_card_bottom(border_color=_GRAY))

    return "\n".join(lines)


_PROTOCOLS: list[tuple[str, str]] = [
    ("wireguard", "WireGuard"),
    ("ikev2", "IKEv2"),
    ("udp", "OpenVPN UDP"),
    ("tcp", "OpenVPN TCP"),
    ("stealth", "Stealth"),
    ("wstunnel", "WStunnel"),
]


def render_settings_card(settings: Settings) -> str:
    """Render the Settings submenu card (pure function for easy unit testing)."""
    lines: list[str] = []
    lines.append(_card_top("Settings (settings.json)", border_color=_CYAN))

    proto_val = truncate_plain(settings.protocol or "(App Default)", 36)
    loc_val = truncate_plain(settings.location or "best", 36)
    pres_val = (
        f"{_GREEN}ON{_RESET} {_GRAY}(try previous first){_RESET}"
        if settings.preserve_location
        else f"{_YELLOW}OFF{_RESET} {_GRAY}(always use Location){_RESET}"
    )

    lines.append(
        _card_row(
            f"  {_CYAN}{_BOLD}[1]{_RESET} {_WHITE}{'Protocol':<18}{_RESET} {_GRAY}:{_RESET} {_WHITE}{proto_val}{_RESET}",
            border_color=_CYAN,
        )
    )
    lines.append(
        _card_row(
            f"  {_CYAN}{_BOLD}[2]{_RESET} {_WHITE}{'Location':<18}{_RESET} {_GRAY}:{_RESET} {_WHITE}{loc_val}{_RESET}",
            border_color=_CYAN,
        )
    )
    lines.append(
        _card_row(
            f"  {_CYAN}{_BOLD}[3]{_RESET} {_WHITE}{'Preserve Location':<18}{_RESET} {_GRAY}:{_RESET} {pres_val}",
            border_color=_CYAN,
        )
    )
    lines.append(_card_row(f"  {_GRAY}[0] Back{_RESET}", border_color=_CYAN))
    lines.append(_card_bottom(border_color=_CYAN))
    return "\n".join(lines)


def _select_visible_accounts(
    accounts: list[Account],
    active_username: Optional[str],
    limit: int,
) -> list[Account]:
    """Return up to `limit` accounts, ensuring the active account is always included."""
    if len(accounts) <= limit:
        return list(accounts)
    selected = list(accounts[:limit])
    if active_username and not any(a.username == active_username for a in selected):
        active_acc = next((a for a in accounts if a.username == active_username), None)
        if active_acc is not None:
            selected[-1] = active_acc
    return selected


def _clear_screen() -> None:
    if os.name == "nt":
        os.system("cls")
    else:
        print("\x1b[2J\x1b[H", end="", flush=True)


def _pause_for_enter() -> None:
    try:
        input(f"\n{_GRAY}Press Enter to return to menu...{_RESET}")
    except (EOFError, KeyboardInterrupt):
        pass


def _pause_with_open_url(url: str) -> None:
    print(f"\n  {_CYAN}{_BOLD}[1]{_RESET} {_WHITE}Open in browser{_RESET}")
    try:
        ans = input(f"{_GRAY}Press Enter to return to menu...{_RESET} ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return
    if ans == "1":
        try:
            webbrowser.open(url)
        except Exception as exc:
            print(f"{_YELLOW}Could not open browser:{_RESET} {exc}")
            _pause_for_enter()


def _prompt_switch_target(
    accounts: list[Account],
    state: AppState,
    now: Optional[datetime] = None,
) -> tuple[bool, Optional[str]]:
    """Prompt the user to pick a target account (or Enter for next available).

    Returns `(should_run, target_username)`.
    """
    current_time = now or datetime.now(timezone.utc)
    print(f"{_WHITE}{_BOLD}Switch Account:{_RESET}")
    for idx, acc in enumerate(accounts, start=1):
        tag = ""
        if state.active_account == acc.username:
            tag = f" {_GREEN}(ACTIVE){_RESET}"
        else:
            cd = state.failed_accounts.get(acc.username)
            if cd is not None and _is_cooldown_active(cd.retry_after, current_time):
                tag = f" {_YELLOW}(COOLDOWN){_RESET}"
        print(f"  {_CYAN}[{idx}]{_RESET} {acc.username}{tag}")
    print(f"  {_CYAN}[Enter]{_RESET} Next available account")
    print(f"  {_GRAY}[0] Cancel{_RESET}")

    try:
        pick = input(f"\n{_CYAN}{_BOLD}>{_RESET} Pick account {_GRAY}[Enter / 1-{len(accounts)} / username / 0]{_RESET}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return False, None

    if pick == "":
        return True, None
    if pick.lower() in ("0", "c", "cancel", "q"):
        return False, None
    if pick.isdigit():
        num = int(pick)
        if 1 <= num <= len(accounts):
            return True, accounts[num - 1].username
        print(f"{_YELLOW}Invalid account number '{pick}'.{_RESET}")
        _pause_for_enter()
        return False, None
    for acc in accounts:
        if acc.username == pick:
            return True, acc.username
    print(f"{_YELLOW}Account '{pick}' not found in accounts.txt.{_RESET}")
    _pause_for_enter()
    return False, None


def _pick_protocol(settings: Settings, cli: WindscribeCLI) -> Optional[str]:
    """Select protocol and live CLI port without manual typing. Returns new value or None if cancelled."""
    _clear_screen()
    cur = settings.protocol or "(App Default)"
    print(f"{_WHITE}{_BOLD}Select Protocol{_RESET} {_GRAY}(current: {cur}){_RESET}")
    for idx, (key, label) in enumerate(_PROTOCOLS, start=1):
        print(f"  {_CYAN}[{idx}]{_RESET} {label:<14} {_GRAY}({key}){_RESET}")
    default_opt = len(_PROTOCOLS) + 1
    print(f"  {_CYAN}[{default_opt}]{_RESET} App Default    {_GRAY}(use Windscribe app setting){_RESET}")
    print(f"  {_GRAY}[0] Back{_RESET}")

    try:
        choice = input(f"\n{_CYAN}{_BOLD}>{_RESET} Pick protocol {_GRAY}[0-{default_opt}]{_RESET}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None

    if choice in ("", "0", "q", "Q", "b", "B"):
        return None
    if not choice.isdigit():
        print(f"{_YELLOW}Invalid selection '{choice}'.{_RESET}")
        _pause_for_enter()
        return None

    num = int(choice)
    if num == default_opt:
        return ""
    if not (1 <= num <= len(_PROTOCOLS)):
        print(f"{_YELLOW}Invalid selection '{choice}'.{_RESET}")
        _pause_for_enter()
        return None

    proto_key, proto_label = _PROTOCOLS[num - 1]
    if settings.skip_when_app_not_running and not cli.is_app_running():
        print(
            f"\n{_YELLOW}Windscribe app is currently closed.{_RESET}\n"
            "Open Windscribe first so available ports can be loaded from windscribe-cli."
        )
        _pause_for_enter()
        return None
    print(f"\n{_GRAY}Loading available ports for {proto_label} from windscribe-cli...{_RESET}")
    res, ports = cli.ports(proto_key)
    if not ports:
        err = res.combined or "Could not query ports from windscribe-cli."
        print(f"{_YELLOW}Could not load ports for {proto_label}: {err}{_RESET}")
        _pause_for_enter()
        return None

    if len(ports) == 1:
        return f"{proto_key}:{ports[0]}"

    _clear_screen()
    print(f"{_WHITE}{_BOLD}Select Port for {proto_label}{_RESET} {_GRAY}(from windscribe-cli){_RESET}")
    for idx, port in enumerate(ports, start=1):
        print(f"  {_CYAN}[{idx}]{_RESET} {port}")
    print(f"  {_GRAY}[0] Back{_RESET}")

    try:
        p_choice = input(f"\n{_CYAN}{_BOLD}>{_RESET} Pick port {_GRAY}[0-{len(ports)}]{_RESET}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None

    if p_choice in ("", "0", "q", "Q", "b", "B"):
        return None
    if p_choice.isdigit():
        p_num = int(p_choice)
        if 1 <= p_num <= len(ports):
            return f"{proto_key}:{ports[p_num - 1]}"

    print(f"{_YELLOW}Invalid selection '{p_choice}'.{_RESET}")
    _pause_for_enter()
    return None


def _pick_location_from_entries(title: str, entries: list[LocationEntry], *, use_short: bool = False) -> Optional[str]:
    """Show numbered LocationEntry list and return selected nickname (or None)."""
    _clear_screen()
    print(f"{_WHITE}{_BOLD}{title}{_RESET}")
    for idx, entry in enumerate(entries, start=1):
        label = entry.short_label if use_short else entry.display_label
        color = _GRAY if entry.is_pro else _WHITE
        print(f"  {_CYAN}[{idx:>2}]{_RESET} {color}{label}{_RESET}")
    print(f"  {_GRAY}[ 0] Back{_RESET}")

    try:
        pick = input(f"\n{_CYAN}{_BOLD}>{_RESET} Pick server {_GRAY}[0-{len(entries)}]{_RESET}: ").strip()
    except (EOFError, KeyboardInterrupt):
        print()
        return None

    if pick in ("", "0", "q", "Q", "b", "B"):
        return None
    if pick.isdigit():
        num = int(pick)
        if 1 <= num <= len(entries):
            return entries[num - 1].nickname
    print(f"{_YELLOW}Invalid selection '{pick}'.{_RESET}")
    _pause_for_enter()
    return None


def _pick_location(settings: Settings, cli: WindscribeCLI) -> Optional[str]:
    """Select location directly from live `windscribe-cli locations` output (no manual typing)."""
    if settings.skip_when_app_not_running and not cli.is_app_running():
        print(
            f"{_YELLOW}Windscribe app is currently closed.{_RESET}\n"
            "Open Windscribe first so live locations can be loaded from windscribe-cli."
        )
        _pause_for_enter()
        return None

    print(f"{_GRAY}Loading locations from windscribe-cli...{_RESET}")
    res, entries = cli.locations()
    if not entries:
        err = res.combined or "Could not load locations from windscribe-cli."
        print(f"{_YELLOW}Failed to load locations: {err}{_RESET}")
        _pause_for_enter()
        return None

    free_entries = [e for e in entries if not e.is_pro]
    regions: list[str] = list(dict.fromkeys(e.region for e in entries))

    while True:
        _clear_screen()
        cur = settings.location or "best"
        print(f"{_WHITE}{_BOLD}Select Location{_RESET} {_GRAY}(current: {cur}){_RESET}")
        print(f"  {_CYAN}[1]{_RESET} Best Location {_GRAY}(automatic){_RESET}")
        print(f"  {_CYAN}[2]{_RESET} Free Locations {_GRAY}({len(free_entries)} servers){_RESET}")
        print(f"  {_CYAN}[3]{_RESET} All Locations by Country/Region {_GRAY}({len(entries)} servers · {len(regions)} regions){_RESET}")
        print(f"  {_GRAY}[0] Back{_RESET}")

        try:
            mode = input(f"\n{_CYAN}{_BOLD}>{_RESET} Select {_GRAY}[0-3]{_RESET}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return None

        if mode in ("", "0", "q", "Q", "b", "B"):
            return None
        if mode == "1":
            return "best"
        if mode == "2":
            if not free_entries:
                print(f"{_YELLOW}No free locations found in windscribe-cli output.{_RESET}")
                _pause_for_enter()
                continue
            chosen = _pick_location_from_entries(
                f"Free Locations ({len(free_entries)} servers from windscribe-cli)",
                free_entries,
                use_short=False,
            )
            if chosen is not None:
                return chosen
            continue
        if mode == "3":
            _clear_screen()
            print(f"{_WHITE}{_BOLD}Select Country / Region{_RESET} {_GRAY}({len(regions)} regions from windscribe-cli){_RESET}")
            # Render in 2 compact columns so all countries fit cleanly on screen
            half = (len(regions) + 1) // 2
            for row_idx in range(half):
                left_num = row_idx + 1
                left_name = truncate_plain(regions[row_idx], 26)
                left_col = f"  {_CYAN}[{left_num:>2}]{_RESET} {_WHITE}{left_name:<26}{_RESET}"
                right_idx = row_idx + half
                if right_idx < len(regions):
                    right_num = right_idx + 1
                    right_name = truncate_plain(regions[right_idx], 26)
                    right_col = f"  {_CYAN}[{right_num:>2}]{_RESET} {_WHITE}{right_name}{_RESET}"
                else:
                    right_col = ""
                print(f"{left_col}{right_col}")
            print(f"  {_GRAY}[ 0] Back{_RESET}")

            try:
                r_pick = input(f"\n{_CYAN}{_BOLD}>{_RESET} Pick region {_GRAY}[0-{len(regions)}]{_RESET}: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return None

            if r_pick in ("", "0", "q", "Q", "b", "B"):
                continue
            if not r_pick.isdigit() or not (1 <= int(r_pick) <= len(regions)):
                print(f"{_YELLOW}Invalid selection '{r_pick}'.{_RESET}")
                _pause_for_enter()
                continue

            region = regions[int(r_pick) - 1]
            region_entries = [e for e in entries if e.region == region]

            _clear_screen()
            print(f"{_WHITE}{_BOLD}{region}{_RESET} {_GRAY}({len(region_entries)} servers){_RESET}")
            print(f"  {_CYAN}[ 1]{_RESET} {_GREEN}Any server in {region}{_RESET}")
            for idx, entry in enumerate(region_entries, start=2):
                color = _GRAY if entry.is_pro else _WHITE
                print(f"  {_CYAN}[{idx:>2}]{_RESET} {color}{entry.short_label}{_RESET}")
            print(f"  {_GRAY}[ 0] Back{_RESET}")

            try:
                s_pick = input(f"\n{_CYAN}{_BOLD}>{_RESET} Pick server {_GRAY}[0-{len(region_entries) + 1}]{_RESET}: ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return None

            if s_pick in ("", "0", "q", "Q", "b", "B"):
                continue
            if s_pick.isdigit():
                s_num = int(s_pick)
                if s_num == 1:
                    return region
                if 2 <= s_num <= len(region_entries) + 1:
                    return region_entries[s_num - 2].nickname
            print(f"{_YELLOW}Invalid selection '{s_pick}'.{_RESET}")
            _pause_for_enter()
            continue

        print(f"{_YELLOW}Invalid selection '{mode}'.{_RESET}")
        _pause_for_enter()


def _offer_reconnect_now(settings: Settings, cli: WindscribeCLI, *, changed: str) -> None:
    """Ask whether to immediately reconnect Windscribe with the updated protocol/location."""
    if settings.skip_when_app_not_running and not cli.is_app_running():
        _pause_for_enter()
        return

    print(f"\n{_WHITE}Reconnect Windscribe right now with this setting?{_RESET}")
    print(f"  {_CYAN}[1]{_RESET} Yes — reconnect now")
    print(f"  {_GRAY}[Enter] No — apply on next switch{_RESET}")
    try:
        ans = input(f"{_CYAN}{_BOLD}>{_RESET} Select {_GRAY}[1 / Enter]{_RESET}: ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        print()
        return

    if ans not in ("1", "y", "yes"):
        return

    protocol = settings.protocol or None
    targets: list[str] = []
    if changed == "location":
        targets.append(settings.location or "best")
    else:
        if settings.preserve_location:
            _, cur_status = cli.status()
            if cur_status and cur_status.connected_location_raw:
                targets.extend(extract_connect_candidates(cur_status.connected_location_raw))
        if settings.location:
            targets.append(settings.location)
        if not targets:
            targets.append("best")
    targets = list(dict.fromkeys(t for t in targets if t))

    proto_display = protocol or "default protocol"
    print(f"\n{_GRAY}Connecting to '{targets[0]}' ({proto_display})...{_RESET}")
    last_err = ""
    for loc in targets:
        res = cli.connect(loc, protocol)
        if res.ok:
            _, post = cli.status()
            if post and post.connection:
                p_info = f" ({post.protocol})" if post.protocol else ""
                print(f"{_GREEN}Reconnected:{_RESET} {post.connection}{p_info}")
            else:
                print(f"{_GREEN}Reconnected to {loc}.{_RESET}")
            _pause_for_enter()
            return
        last_err = res.combined or f"Exit code {res.returncode}"

    print(f"{_YELLOW}Reconnect failed:{_RESET} {last_err}")
    _pause_for_enter()


def run_settings_menu(storage: Storage, cli: WindscribeCLI) -> None:
    """Interactive Settings submenu for protocol, location, and preserve_location."""
    while True:
        settings = storage.load_settings()
        _clear_screen()
        print(render_settings_card(settings))

        try:
            choice = input(f"{_CYAN}{_BOLD}>{_RESET} Select {_GRAY}[0-3]{_RESET}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return

        if choice in ("", "0", "q", "Q", "b", "B"):
            return

        print()
        if choice == "1":
            new_proto = _pick_protocol(settings, cli)
            if new_proto is not None:
                settings.protocol = new_proto
                storage.save_settings(settings)
                shown = new_proto or "(App Default)"
                print(f"\n{_GREEN}Saved protocol:{_RESET} {shown} {_GRAY}(applies on next switch).{_RESET}")
                _offer_reconnect_now(settings, cli, changed="protocol")
        elif choice == "2":
            new_loc = _pick_location(settings, cli)
            if new_loc is not None:
                settings.location = new_loc
                if new_loc.lower() != "best" and settings.preserve_location:
                    print(
                        f"\n{_YELLOW}Preserve Location is currently ON{_RESET} "
                        f"{_GRAY}(reconnects to your previous server first).{_RESET}"
                    )
                    print(f"  {_CYAN}[1]{_RESET} Turn OFF — always connect to '{new_loc}' after switching")
                    print(f"  {_CYAN}[2]{_RESET} Keep ON  — only use '{new_loc}' as fallback")
                    try:
                        p_ans = input(f"{_CYAN}{_BOLD}>{_RESET} Choose {_GRAY}[1-2]{_RESET}: ").strip()
                    except (EOFError, KeyboardInterrupt):
                        p_ans = "2"
                    if p_ans == "1":
                        settings.preserve_location = False
                storage.save_settings(settings)
                pres_txt = "ON" if settings.preserve_location else "OFF"
                print(
                    f"\n{_GREEN}Saved location:{_RESET} {new_loc} "
                    f"{_GRAY}(Preserve Location: {pres_txt}; applies on next switch).{_RESET}"
                )
                _offer_reconnect_now(settings, cli, changed="location")
        elif choice == "3":
            settings.preserve_location = not settings.preserve_location
            storage.save_settings(settings)
        else:
            print(f"{_YELLOW}Invalid selection '{choice}'. Please choose 0-3.{_RESET}")
            _pause_for_enter()


def run_interactive_menu(
    storage: Storage,
    *,
    handlers: dict[str, Callable[..., Any]],
) -> int:
    """Run the interactive Modern Card dashboard loop."""
    if sys.stdin is None or not hasattr(sys.stdin, "isatty") or not sys.stdin.isatty():
        return 0

    enable_windows_ansi()

    while True:
        settings = storage.load_settings()
        accounts = storage.load_accounts()
        state = storage.load_state()
        cli = WindscribeCLI(cli_path=settings.windscribe_cli_path)

        app_running = cli.is_app_running() if settings.skip_when_app_not_running else True
        live_status: Optional[WindscribeStatus] = None
        if app_running:
            _, live_status = cli.status()

        task_installed, task_info = query_task_status(DEFAULT_TASK_NAME)

        _clear_screen()
        print(
            render_dashboard(
                settings=settings,
                accounts=accounts,
                state=state,
                live_status=live_status,
                app_running=app_running,
                task_installed=task_installed,
                task_info=task_info,
            )
        )

        try:
            choice = input(f"{_CYAN}{_BOLD}>{_RESET} Select {_GRAY}[0-8] (Enter to refresh){_RESET}: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return 0

        if choice == "":
            continue

        if choice in ("0", "q", "Q", "exit"):
            return 0

        print()
        if choice == "1":
            if not accounts:
                print(
                    f"{_YELLOW}! accounts.txt is empty.{_RESET}\n"
                    f"Please open {storage.accounts_path} and add your username:password lines first."
                )
            else:
                handlers["install-task"]()
            _pause_for_enter()
        elif choice == "2":
            handlers["status"]()
            _pause_for_enter()
        elif choice == "3":
            if not accounts:
                print(
                    f"{_YELLOW}! accounts.txt is empty.{_RESET}\n"
                    f"Please open {storage.accounts_path} and add your username:password lines first."
                )
                _pause_for_enter()
            else:
                should_run, target = _prompt_switch_target(accounts, state)
                if should_run:
                    print()
                    handlers["switch"](target)
                    _pause_for_enter()
        elif choice == "4":
            run_settings_menu(storage, cli)
        elif choice == "5":
            handlers["logs"]()
            _pause_for_enter()
        elif choice == "6":
            res = handlers["check-update"]()
            target_url = res if isinstance(res, str) and res.startswith("http") else f"https://github.com/{GITHUB_REPO}/releases"
            _pause_with_open_url(target_url)
        elif choice == "7":
            handlers["test-notify"]()
            _pause_for_enter()
        elif choice == "8":
            handlers["uninstall-task"]()
            _pause_for_enter()
        else:
            print(f"{_YELLOW}Invalid selection '{choice}'. Please choose 0-8.{_RESET}")
            _pause_for_enter()
