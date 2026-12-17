"""Minimal command-line interface for Windscribe Switcher."""

from __future__ import annotations

import argparse
import os
from typing import Optional

from . import GITHUB_REPO, __version__
from .config import Storage
from .engine import FailoverEngine
from .menu import run_interactive_menu
from .notify import Notifier
from .scheduler import DEFAULT_TASK_NAME, install_task, query_task_status, uninstall_task
from .updater import fetch_latest_release, is_newer_version
from .windscribe import WindscribeCLI


def cmd_status(args: argparse.Namespace, storage: Storage) -> int:
    settings = storage.load_settings()
    accounts = storage.load_accounts()
    state = storage.load_state()
    cli = WindscribeCLI(cli_path=settings.windscribe_cli_path)

    print(f"=== Windscribe Switcher v{__version__} ===")
    print(f"Folder         : {storage.data_dir}")
    print(f"Active account : {state.active_account or '(not set)'}")
    print(f"Threshold      : >= {settings.threshold_percent:.0f}% data used | Protocol: {settings.protocol or 'default'}")
    print(f"Last check     : {state.last_check or 'never'}")
    if state.last_switch:
        sw = state.last_switch
        print(
            f"Last switch    : {sw.get('timestamp')} ({sw.get('from')} -> {sw.get('to')}) | {sw.get('reason')}"
        )

    print("\n--- Accounts (accounts.txt) ---")
    if not accounts:
        print(f"No accounts loaded. Add username:password lines to {storage.accounts_path}")
    else:
        for acc in accounts:
            mark = "*" if state.active_account == acc.username else " "
            cd = state.failed_accounts.get(acc.username)
            cd_text = f" | COOLDOWN until {cd.retry_after} ({cd.category})" if cd else ""
            print(f"  [{mark}] {acc.username}{cd_text}")

    print("\n--- Live Windscribe CLI Status ---")
    if settings.skip_when_app_not_running and not cli.is_app_running():
        print("Windscribe app is currently closed (not auto-launching it).")
    else:
        res, parsed = cli.status()
        if parsed is None:
            print(f"Error reading windscribe-cli status: {res.combined}")
        else:
            print(res.stdout.strip())
            if parsed.data_usage and not parsed.data_usage.unlimited:
                pct = parsed.data_usage.percent_used
                rem = parsed.data_usage.remaining_mb
                if pct is not None and rem is not None:
                    print(f"Computed usage : {pct:.1f}% used ({rem:.0f} MB remaining)")

    print("\n--- Scheduled Task ---")
    _, task_info = query_task_status(DEFAULT_TASK_NAME)
    print(task_info)
    return 0


def cmd_check(args: argparse.Namespace, storage: Storage) -> int:
    logger = storage.create_logger(verbose=args.verbose)
    with storage.acquire_lock() as acquired:
        if not acquired:
            msg = "Another windscribe-switcher instance is already running; skipping."
            logger.info(msg)
            print(msg)
            return 0
        engine = FailoverEngine(storage=storage, logger=logger)
        outcome = engine.run_check(dry_run=args.dry_run)
        print(outcome.message)
        return 0 if outcome.action in ("ok", "skipped", "switched", "dry_run") else 1


def cmd_switch(args: argparse.Namespace, storage: Storage) -> int:
    logger = storage.create_logger(verbose=args.verbose)
    with storage.acquire_lock() as acquired:
        if not acquired:
            print("Another windscribe-switcher instance is currently running.")
            return 1
        engine = FailoverEngine(storage=storage, logger=logger)
        outcome = engine.manual_switch(target_username=args.username, dry_run=args.dry_run)
        print(outcome.message)
        return 0 if outcome.action in ("switched", "dry_run") else 1


def cmd_set_active(args: argparse.Namespace, storage: Storage) -> int:
    accounts = storage.load_accounts()
    state = storage.load_state()
    usernames = {a.username for a in accounts}
    if args.username not in usernames:
        print(f"Account '{args.username}' not found in accounts.txt. Available: {', '.join(sorted(usernames)) or 'none'}")
        return 1
    state.active_account = args.username
    state.failed_accounts.pop(args.username, None)
    storage.save_state(state)
    print(f"Active account set to '{args.username}'.")
    return 0


def cmd_logs(args: argparse.Namespace, storage: Storage) -> int:
    if not storage.log_path.exists():
        print(f"No log file yet at {storage.log_path}")
        return 0
    lines = storage.log_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for line in lines[-args.lines :]:
        print(line)
    return 0


def cmd_test_notify(args: argparse.Namespace, storage: Storage) -> int:
    logger = storage.create_logger(verbose=True)
    urgent = bool(getattr(args, "urgent", False))
    normal_msg = (
        "Windows Toast notifications are working properly!"
        if os.name == "nt"
        else "Desktop notifications are working properly!"
    )
    urgent_msg = (
        "High-priority alert (breaks through full-screen Focus Assist)!"
        if os.name == "nt"
        else "Critical desktop alert (for CAPTCHA / action required)!"
    )
    ok = Notifier(enabled=True, logger=logger).send(
        "Windscribe Switcher Urgent Test" if urgent else "Windscribe Switcher Test",
        urgent_msg if urgent else normal_msg,
        urgent=urgent,
    )
    print("Notification sent." if ok else "Notification failed; check log.txt.")
    return 0 if ok else 1


def run_check_update() -> tuple[int, str]:
    releases_url = f"https://github.com/{GITHUB_REPO}/releases"
    print(f"Current version : v{__version__}")
    release = fetch_latest_release(repo=GITHUB_REPO)
    if release is None:
        print("Could not check for updates right now (offline or no public releases yet).")
        print(f"Releases page   : {releases_url}")
        return 0, releases_url
    print(f"Latest release  : {release.tag}")
    if is_newer_version(release.version, __version__):
        print(f"Update available! Download in your browser:\n  {release.url}")
        return 0, release.url
    print("You are up to date.")
    print(f"Releases page   : {release.url or releases_url}")
    return 0, (release.url or releases_url)


def cmd_check_update() -> int:
    rc, _ = run_check_update()
    return rc


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ws-switcher",
        description="Automatic Windscribe VPN account switcher using windscribe-cli.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-v", "--verbose", action="store_true", help="Enable verbose debug logging")

    sub = parser.add_subparsers(dest="command", required=False)

    sub.add_parser("status", help="Show live Windscribe status, accounts, and scheduled task")

    p_check = sub.add_parser("check", help="Check quota/account status and failover if triggered")
    p_check.add_argument("--dry-run", action="store_true", help="Simulate check without switching accounts")

    p_switch = sub.add_parser("switch", help="Manually switch to the next account or a specific username")
    p_switch.add_argument("username", nargs="?", default=None, help="Optional target username")
    p_switch.add_argument("--dry-run", action="store_true", help="Simulate switch without changing login")

    p_active = sub.add_parser("set-active", help="Set which username is currently logged in")
    p_active.add_argument("username", help="Windscribe username")

    p_logs = sub.add_parser("logs", help="Show recent log entries")
    p_logs.add_argument("--lines", type=int, default=30, help="Number of trailing lines to show")

    p_it = sub.add_parser("install-task", help="Install background auto-check task (Task Scheduler / systemd / cron)")
    p_it.add_argument("--interval", type=int, default=None, help="Interval in minutes (defaults to settings.json)")
    p_it.add_argument("--task-name", type=str, default=DEFAULT_TASK_NAME, help="Task name")

    p_ut = sub.add_parser("uninstall-task", help="Remove background auto-check task")
    p_ut.add_argument("--task-name", type=str, default=DEFAULT_TASK_NAME, help="Task name")

    p_tn = sub.add_parser("test-notify", help="Send a test desktop notification")
    p_tn.add_argument("--urgent", action="store_true", help="Send high-priority / critical alert notification")
    sub.add_parser("check-update", help="Check GitHub Releases for a newer version (read-only)")

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    storage = Storage()

    cmd = args.command
    if cmd is None:
        return run_interactive_menu(
            storage,
            handlers={
                "install-task": lambda: _run_install_task(storage, DEFAULT_TASK_NAME, None),
                "status": lambda: cmd_status(argparse.Namespace(), storage),
                "uninstall-task": lambda: _run_uninstall_task(DEFAULT_TASK_NAME),
                "switch": lambda target=None: cmd_switch(
                    argparse.Namespace(username=target, dry_run=False, verbose=args.verbose),
                    storage,
                ),
                "logs": lambda: cmd_logs(argparse.Namespace(lines=30), storage),
                "check-update": lambda: run_check_update()[1],
                "test-notify": lambda: cmd_test_notify(argparse.Namespace(urgent=True), storage),
            },
        )
    if cmd == "status":
        return cmd_status(args, storage)
    if cmd == "check":
        return cmd_check(args, storage)
    if cmd == "switch":
        return cmd_switch(args, storage)
    if cmd == "set-active":
        return cmd_set_active(args, storage)
    if cmd == "logs":
        return cmd_logs(args, storage)
    if cmd == "test-notify":
        return cmd_test_notify(args, storage)
    if cmd == "check-update":
        return cmd_check_update()
    if cmd == "install-task":
        return _run_install_task(storage, args.task_name, args.interval)
    if cmd == "uninstall-task":
        return _run_uninstall_task(args.task_name)

    parser.print_help()
    return 1


def _run_install_task(storage: Storage, task_name: str, interval_override: Optional[int]) -> int:
    settings = storage.load_settings()
    interval = interval_override if interval_override is not None else settings.interval_minutes
    ok, msg = install_task(task_name=task_name, interval_minutes=interval)
    print(msg)
    return 0 if ok else 1


def _run_uninstall_task(task_name: str) -> int:
    ok, msg = uninstall_task(task_name=task_name)
    print(msg)
    return 0 if ok else 1
