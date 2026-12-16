"""Interactive Modern Card TUI menu shown when ws-switcher is launched with no arguments."""

from __future__ import annotations

import ctypes
import os
import re
import sys
from datetime import datetime, timezone
from typing import Callable, Optional

from . import __version__
from .config import Account, AppState, Settings, Storage
from .parser import WindscribeStatus
from .scheduler import DEFAULT_TASK_NAME, query_task_status
from .windscribe import WindscribeCLI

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
        ("3", "Uninstall Auto-Task", "disable background switching"),
        ("4", "Switch Account Now", "switch to next available"),
        ("5", "View Logs", "show recent switcher.log"),
        ("6", "Check Updates", "check GitHub Releases"),
        ("7", "Test Notification", "test full-screen alert"),
    ]
    for key, label, desc in actions:
        row = f"  {_CYAN}{_BOLD}[{key}]{_RESET} {_WHITE}{label:<21}{_RESET} {_GRAY}— {desc}{_RESET}"
        lines.append(_card_row(row, border_color=_GRAY))
    lines.append(_card_row(f"  {_GRAY}[0] Exit{_RESET}", border_color=_GRAY))
    lines.append(_card_bottom(border_color=_GRAY))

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
        print("\x1b[2J\x1b[H", end="")


def _pause_for_enter() -> None:
    try:
        input(f"\n{_GRAY}Press Enter to return to menu...{_RESET}")
    except (EOFError, KeyboardInterrupt):
        pass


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
    print(f"  {_CYAN}[Enter]{_RESET} Next available account")
    for idx, acc in enumerate(accounts, start=1):
        tag = ""
        if state.active_account == acc.username:
            tag = f" {_GREEN}(ACTIVE){_RESET}"
        else:
            cd = state.failed_accounts.get(acc.username)
            if cd is not None and _is_cooldown_active(cd.retry_after, current_time):
                tag = f" {_YELLOW}(COOLDOWN){_RESET}"
        print(f"  {_CYAN}[{idx}]{_RESET} {acc.username}{tag}")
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


def run_interactive_menu(
    storage: Storage,
    *,
    handlers: dict[str, Callable[..., int]],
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
            choice = input(f"{_CYAN}{_BOLD}>{_RESET} Select {_GRAY}[0-7] (Enter to refresh){_RESET}: ").strip()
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
            handlers["uninstall-task"]()
            _pause_for_enter()
        elif choice == "4":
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
        elif choice == "5":
            handlers["logs"]()
            _pause_for_enter()
        elif choice == "6":
            handlers["check-update"]()
            _pause_for_enter()
        elif choice == "7":
            handlers["test-notify"]()
            _pause_for_enter()
        else:
            print(f"{_YELLOW}Invalid selection '{choice}'. Please choose 0-7.{_RESET}")
            _pause_for_enter()
