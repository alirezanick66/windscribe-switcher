"""Unit tests for windscribe-switcher (accounts.txt, parser, process check, and switching engine)."""

from __future__ import annotations

import logging
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
from unittest import mock

from windscribe_switcher.config import Account, AppState, FailedAccountInfo, Settings, Storage, parse_accounts_text
from windscribe_switcher.engine import FailoverEngine, evaluate_status
from windscribe_switcher.menu import render_dashboard, render_settings_card, run_interactive_menu, run_settings_menu, strip_ansi
from windscribe_switcher.notify import Notifier, _build_linux_notify_cmd, _build_toast_ps_script, _has_linux_display_session
from windscribe_switcher.parser import (
    classify_error_text,
    extract_connect_candidates,
    parse_data_usage,
    parse_status_output,
)
from windscribe_switcher.scheduler import (
    build_cron_schedule,
    build_systemd_service,
    build_systemd_timer,
    build_task_xml,
    remove_cron_entry,
    resolve_background_command,
    upsert_cron_entry,
)
from windscribe_switcher.updater import ReleaseInfo, check_for_update_if_due, is_newer_version, parse_semver
from windscribe_switcher.windscribe import (
    CommandResult,
    _is_linux_process_running,
    find_windscribe_cli,
    is_process_running,
    parse_locations_output,
    parse_ports_output,
)


class FakeNotifier:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []
        self.urgent_flags: list[bool] = []

    def send(self, title: str, message: str, *, urgent: bool = False) -> bool:
        self.sent.append((title, message))
        self.urgent_flags.append(urgent)
        return True


class FakeWindscribeCLI:
    def __init__(
        self,
        statuses: list[tuple[CommandResult, str]],
        login_results: Optional[dict[str, CommandResult]] = None,
        connect_results: Optional[dict[str, CommandResult]] = None,
        app_running: bool = True,
    ) -> None:
        self._statuses = list(statuses)
        self._status_idx = 0
        self.login_results = login_results or {}
        self.connect_results = connect_results or {}
        self.app_running = app_running
        self.calls: list[tuple] = []

    def is_app_running(self) -> bool:
        return self.app_running

    def status(self):
        self.calls.append(("status",))
        idx = min(self._status_idx, len(self._statuses) - 1)
        self._status_idx += 1
        res, raw = self._statuses[idx]
        if not res.ok and not raw.strip():
            return res, None
        return res, parse_status_output(raw)

    def logout(self, keep_firewall: bool = False) -> CommandResult:
        self.calls.append(("logout", keep_firewall))
        return CommandResult(0, "Logged out", "")

    def login(self, username: str, password: str, **kwargs) -> CommandResult:
        self.calls.append(("login", username, "***"))
        return self.login_results.get(username, CommandResult(0, "Logged in", ""))

    def connect(self, location: Optional[str] = None, protocol: Optional[str] = None, timeout: int = 60) -> CommandResult:
        self.calls.append(("connect", location, protocol))
        key = location or ""
        return self.connect_results.get(key, CommandResult(0, f"Connected to {key}", ""))


class AccountsFileTests(unittest.TestCase):
    def test_parse_accounts_text_comments_colons_and_dedup(self) -> None:
        raw = """\
# comment line
   
user1:pass:with:colons
# disabled_user:secret
user2:simplepass
user1:duplicate_ignored
invalid_line_no_colon
"""
        accs = parse_accounts_text(raw)
        self.assertEqual(len(accs), 2)
        self.assertEqual(accs[0].username, "user1")
        self.assertEqual(accs[0].password, "pass:with:colons")
        self.assertEqual(accs[1].username, "user2")
        self.assertEqual(accs[1].password, "simplepass")

    def test_parse_accounts_only_comments_returns_empty(self) -> None:
        template_path = Path(__file__).resolve().parent.parent / "accounts.example.txt"
        accs = parse_accounts_text(template_path.read_text(encoding="utf-8"))
        self.assertEqual(accs, [])


class ParserTests(unittest.TestCase):
    def test_parse_real_windows_status(self) -> None:
        sample = """\
Login:       Logged in
Connection:  Connected to Frankfurt - Sausage Party
Protocol:    IKEv2:500
IP:          185.104.184.134 (VPN)
Firewall:    Off
Data usage:  4.46 GB / 10.00 GB
Internet:    Available
"""
        st = parse_status_output(sample)
        self.assertTrue(st.is_logged_in)
        self.assertTrue(st.is_connected)
        self.assertFalse(st.firewall_enabled)
        self.assertEqual(st.connected_location_raw, "Frankfurt - Sausage Party")
        self.assertEqual(extract_connect_candidates(st.connected_location_raw), ["Sausage Party", "Frankfurt"])
        self.assertIsNotNone(st.data_usage)
        assert st.data_usage is not None
        self.assertAlmostEqual(st.data_usage.percent_used or 0.0, 44.6, places=1)

    def test_parse_unlimited_data(self) -> None:
        usage = parse_data_usage("1.20 GB / Unlimited")
        assert usage is not None
        self.assertTrue(usage.unlimited)
        self.assertIsNone(usage.percent_used)

    def test_parse_zero_bytes_usage(self) -> None:
        usage = parse_data_usage("0 bytes / 10.00 GB")
        assert usage is not None
        self.assertFalse(usage.unlimited)
        self.assertEqual(usage.used_mb, 0.0)
        self.assertAlmostEqual(usage.percent_used or 0.0, 0.0, places=2)

    def test_classify_errors(self) -> None:
        self.assertEqual(classify_error_text("Error: You are out of data"), "out_of_data")
        self.assertEqual(classify_error_text("CAPTCHA verification required"), "captcha_required")
        self.assertEqual(
            classify_error_text("Logging in\nwindscribe-cli login timed out (possible CAPTCHA puzzle waiting in Windscribe GUI)"),
            "captcha_required",
        )
        self.assertEqual(classify_error_text("Windscribe CLI is already running"), "transient_cli")
        self.assertEqual(classify_error_text("SSL error"), "network_error")
        self.assertEqual(classify_error_text("Error: No API connectivity"), "network_error")
        self.assertEqual(classify_error_text("The username or password is incorrect."), "account_error")


class EngineTests(unittest.TestCase):
    def _null_logger(self) -> logging.Logger:
        logger = logging.getLogger("windscribe_switcher.test")
        logger.handlers.clear()
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
        return logger

    def _make_storage(self, tmpdir: str, accounts_lines: str = "user1:pass1234\nuser2:pass5678\n") -> Storage:
        storage = Storage(data_dir=Path(tmpdir))
        storage.accounts_path.write_text(accounts_lines, encoding="utf-8")
        storage.save_settings(
            Settings(threshold_percent=95.0, protocol="", recheck_delay_seconds=0, check_updates=False)
        )
        return storage

    def test_healthy_account_does_not_switch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp)
            ok_status = """\
Login:       Logged in
Connection:  Connected to Frankfurt - Sausage Party
Firewall:    Off
Data usage:  4.46 GB / 10.00 GB
Internet:    Available
"""
            cli = FakeWindscribeCLI([(CommandResult(0, ok_status, ""), ok_status)])
            notifier = FakeNotifier()
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=notifier,
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            outcome = engine.run_check()
            self.assertEqual(outcome.action, "ok")
            self.assertEqual(len(notifier.sent), 0)
            self.assertEqual([c[0] for c in cli.calls], ["status"])

    def test_data_quota_triggers_failover_and_preserves_firewall_and_location(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp)
            low_data_status = """\
Login:       Logged in
Connection:  Connected to Frankfurt - Sausage Party
Firewall:    On
Data usage:  9.85 GB / 10.00 GB
Internet:    Available
"""
            backup_status = """\
Login:       Logged in
Connection:  Disconnected
Firewall:    On
Data usage:  0.50 GB / 10.00 GB
Internet:    Available
"""
            connected_status = """\
Login:       Logged in
Connection:  Connected to Frankfurt - Sausage Party
Firewall:    On
Data usage:  0.50 GB / 10.00 GB
Internet:    Available
"""
            cli = FakeWindscribeCLI(
                [
                    (CommandResult(0, low_data_status, ""), low_data_status),
                    (CommandResult(0, backup_status, ""), backup_status),
                    (CommandResult(0, connected_status, ""), connected_status),
                ]
            )
            notifier = FakeNotifier()
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=notifier,
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            outcome = engine.run_check()
            self.assertEqual(outcome.action, "switched")
            self.assertEqual(outcome.from_account, "user1")
            self.assertEqual(outcome.to_account, "user2")
            self.assertIn(("logout", True), cli.calls)
            self.assertIn(("login", "user2", "***"), cli.calls)
            self.assertIn(("connect", "Sausage Party", None), cli.calls)
            self.assertEqual(len(notifier.sent), 1)
            reloaded = storage.load_state()
            self.assertEqual(reloaded.active_account, "user2")
            self.assertIn("user1", reloaded.failed_accounts)

    def test_account_error_switches_and_skips_captcha_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp, "user1:p1\nuser2:p2\nuser3:p3\n")
            err_status = "Login:       Error: Account disabled\nFirewall:    Off\nInternet:    Available\n"
            ok_backup = "Login:       Logged in\nConnection:  Disconnected\nData usage:  1.00 GB / 10.00 GB\nInternet:    Available\n"
            cli = FakeWindscribeCLI(
                statuses=[
                    (CommandResult(0, err_status, ""), err_status),
                    (CommandResult(0, ok_backup, ""), ok_backup),
                    (CommandResult(0, ok_backup, ""), ok_backup),
                ],
                login_results={
                    "user2": CommandResult(1, "", "Error: CAPTCHA required for login"),
                    "user3": CommandResult(0, "Logged in", ""),
                },
            )
            notifier = FakeNotifier()
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=notifier,
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            outcome = engine.run_check()
            self.assertEqual(outcome.action, "switched")
            self.assertEqual(outcome.to_account, "user3")
            state = storage.load_state()
            self.assertTrue(state.failed_accounts["user2"].needs_manual_action)
            self.assertEqual(len(notifier.sent), 2)

    def test_cooldown_prevents_infinite_bounce_when_all_exhausted(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp)
            now = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc)
            full_1 = "Login:       Logged in\nConnection:  Connected to Berlin\nData usage:  10.00 GB / 10.00 GB\nInternet:    Available\n"
            full_2 = "Login:       Logged in\nConnection:  Disconnected\nData usage:  9.95 GB / 10.00 GB\nInternet:    Available\n"

            cli = FakeWindscribeCLI(
                [
                    (CommandResult(0, full_1, ""), full_1),
                    (CommandResult(0, full_2, ""), full_2),
                ]
            )
            notifier = FakeNotifier()
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=notifier,
                logger=self._null_logger(),
                now_fn=lambda: now,
                sleep_fn=lambda _: None,
            )
            out1 = engine.run_check()
            self.assertEqual(out1.action, "failed")
            self.assertEqual(len(notifier.sent), 1)

            engine2 = FailoverEngine(
                storage=storage,
                cli=FakeWindscribeCLI([(CommandResult(0, full_1, ""), full_1)]),
                notifier=notifier,
                logger=self._null_logger(),
                now_fn=lambda: now + timedelta(minutes=5),
                sleep_fn=lambda _: None,
            )
            out2 = engine2.run_check()
            self.assertEqual(out2.action, "failed")
            self.assertEqual(len(notifier.sent), 1)

    def test_evaluate_status_logged_out_flag(self) -> None:
        st = parse_status_output("Login:       Logged out\nFirewall:    Off\nInternet:    Available\n")
        self.assertTrue(evaluate_status(st, Settings(failover_on_logged_out=True)).should_switch)
        self.assertFalse(evaluate_status(st, Settings(failover_on_logged_out=False)).should_switch)

    def test_skips_without_calling_cli_when_app_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp)
            cli = FakeWindscribeCLI([], app_running=False)
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=FakeNotifier(),
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            outcome = engine.run_check()
            self.assertEqual(outcome.action, "skipped")
            self.assertEqual(cli.calls, [])

    def test_ssl_and_api_errors_and_no_internet_do_not_logout_or_switch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp)
            for raw in (
                "Login:       Error: SSL error\nFirewall:    Off\nInternet:    Available\n",
                "Login:       Error: No API connectivity\nFirewall:    Off\nInternet:    Available\n",
                "Login:       Logged out\nFirewall:    Off\nInternet:    Unavailable\n",
            ):
                cli = FakeWindscribeCLI([(CommandResult(0, raw, ""), raw)])
                engine = FailoverEngine(
                    storage=storage,
                    cli=cli,
                    notifier=FakeNotifier(),
                    logger=self._null_logger(),
                    sleep_fn=lambda _: None,
                )
                outcome = engine.run_check()
                self.assertEqual(outcome.action, "skipped")
                self.assertEqual([c[0] for c in cli.calls], ["status"])
                self.assertEqual(storage.load_state().failed_accounts, {})

    def test_backup_login_api_error_does_not_poison_cooldown(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp)
            out_of_data = "Login:       Logged in\nConnection:  Connected to Berlin\nData usage:  9.90 GB / 10.00 GB\nInternet:    Available\n"
            cli = FakeWindscribeCLI(
                statuses=[(CommandResult(0, out_of_data, ""), out_of_data)],
                login_results={"user2": CommandResult(1, "", "Error: No API connectivity")},
            )
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=FakeNotifier(),
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            outcome = engine.run_check()
            self.assertEqual(outcome.action, "skipped")
            state = storage.load_state()
            self.assertIn("user1", state.failed_accounts)
            self.assertNotIn("user2", state.failed_accounts)

    def test_quota_switch_captcha_timeout_notifies_urgent_and_falls_back_to_third(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp, "user1:p1\nuser2:p2\nuser3:p3\n")
            quota_hit = "Login:       Logged in\nConnection:  Connected to Frankfurt - Wurstchen\nData usage:  9.60 GB / 10.00 GB\nInternet:    Available\n"
            fresh_acc = "Login:       Logged in\nConnection:  Disconnected\nData usage:  0 bytes / 10.00 GB\nInternet:    Available\n"
            connected = "Login:       Logged in\nConnection:  Connected to Frankfurt - Wurstchen\nData usage:  0 bytes / 10.00 GB\nInternet:    Available\n"
            cli = FakeWindscribeCLI(
                statuses=[
                    (CommandResult(0, quota_hit, ""), quota_hit),
                    (CommandResult(0, fresh_acc, ""), fresh_acc),
                    (CommandResult(0, connected, ""), connected),
                ],
                login_results={
                    "user2": CommandResult(
                        124,
                        "Logging in\n",
                        "windscribe-cli login timed out (possible CAPTCHA puzzle waiting in Windscribe GUI)",
                    ),
                    "user3": CommandResult(0, "Logged in", ""),
                },
            )
            notifier = FakeNotifier()
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=notifier,
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            outcome = engine.run_check()
            self.assertEqual(outcome.action, "switched")
            self.assertEqual(outcome.to_account, "user3")
            self.assertEqual(notifier.urgent_flags, [True, False])  # Urgent CAPTCHA toast + normal switch toast
            state = storage.load_state()
            self.assertEqual(state.failed_accounts["user2"].category, "captcha_required")
            self.assertTrue(state.failed_accounts["user2"].needs_manual_action)

    def test_manual_switch_single_account_logs_in_when_active_unset_and_no_urgent_alarm_when_active(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = self._make_storage(tmp, "solo_user:p1\n")
            connected = "Login:       Logged in\nConnection:  Connected to Frankfurt - Wurstchen\nData usage:  0 bytes / 10.00 GB\nInternet:    Available\n"
            cli = FakeWindscribeCLI(
                statuses=[
                    (CommandResult(0, connected, ""), connected),
                    (CommandResult(0, connected, ""), connected),
                    (CommandResult(0, connected, ""), connected),
                ]
            )
            notifier = FakeNotifier()
            engine = FailoverEngine(
                storage=storage,
                cli=cli,
                notifier=notifier,
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            out1 = engine.manual_switch()
            self.assertEqual(out1.action, "switched")
            self.assertEqual(out1.to_account, "solo_user")
            self.assertEqual(storage.load_state().active_account, "solo_user")
            self.assertEqual(notifier.urgent_flags, [False])

            # Second manual switch with no target when only 1 account exists and is already active:
            # clear explanation and NO urgent full-screen alarm toast
            cli2 = FakeWindscribeCLI(statuses=[(CommandResult(0, connected, ""), connected)])
            notifier2 = FakeNotifier()
            engine2 = FailoverEngine(
                storage=storage,
                cli=cli2,
                notifier=notifier2,
                logger=self._null_logger(),
                sleep_fn=lambda _: None,
            )
            out2 = engine2.manual_switch()
            self.assertEqual(out2.action, "failed")
            self.assertIn("Only 1 account in accounts.txt", out2.message)
            self.assertEqual(notifier2.sent, [])


class NotifyScriptTests(unittest.TestCase):
    def test_urgent_and_normal_toast_script_format(self) -> None:
        import base64

        urgent_ps = _build_toast_ps_script("CAPTCHA", "Solve puzzle", urgent=True)
        self.assertIn("ToastNotificationPriority]::High", urgent_ps)
        self.assertIn("Windows Message Nudge.wav", urgent_ps)
        # Verify decoded Base64 XML contains alarm scenario and silent audio
        b64 = urgent_ps.split("FromBase64String('", 1)[1].split("'", 1)[0]
        xml = base64.b64decode(b64).decode("utf-8")
        self.assertIn("scenario='alarm'", xml)
        self.assertIn("silent='true'", xml)

        normal_ps = _build_toast_ps_script("Switched", "Done", urgent=False)
        self.assertNotIn("ToastNotificationPriority]::High", normal_ps)
        self.assertNotIn("Windows Message Nudge.wav", normal_ps)

    def test_linux_notify_send_command_and_headless_fallback(self) -> None:
        urgent_cmd = _build_linux_notify_cmd("CAPTCHA", "Solve puzzle", urgent=True)
        self.assertEqual(
            urgent_cmd,
            ["notify-send", "-a", "Windscribe Switcher", "-u", "critical", "CAPTCHA", "Solve puzzle"],
        )
        normal_cmd = _build_linux_notify_cmd("Switched", "Done", urgent=False)
        self.assertEqual(
            normal_cmd,
            ["notify-send", "-a", "Windscribe Switcher", "-u", "normal", "Switched", "Done"],
        )
        self.assertTrue(_has_linux_display_session({"DISPLAY": ":0"}))
        self.assertTrue(_has_linux_display_session({"WAYLAND_DISPLAY": "wayland-0"}))
        self.assertFalse(_has_linux_display_session({}))

        with (
            mock.patch("windscribe_switcher.notify.sys.platform", "linux"),
            mock.patch("windscribe_switcher.notify.shutil.which", return_value=None),
        ):
            self.assertFalse(Notifier(enabled=True).send("Title", "Body"))


class MenuRenderTests(unittest.TestCase):
    def test_menu_empty_accounts_shows_warning_and_install_first(self) -> None:
        out = render_dashboard(
            settings=Settings(),
            accounts=[],
            state=AppState(),
            live_status=None,
            app_running=False,
            task_installed=False,
            task_info="",
        )
        plain = strip_ansi(out)
        self.assertIn("No accounts found in accounts.txt", plain)
        self.assertIn("Open accounts.txt and add username:password lines.", plain)
        self.assertLess(plain.index("[1] Install Auto-Task"), plain.index("[2] Full Status"))
        # Every line in the card must have identical visible width (66 chars: 2 borders + 64 inner)
        for line in plain.splitlines():
            self.assertEqual(len(line), 66, f"Misaligned row ({len(line)}): {line!r}")

    def test_menu_more_than_7_accounts_shows_plus_more_and_aligns(self) -> None:
        accounts = [Account(username=f"user_{i}", password="secret") for i in range(1, 11)]
        st = parse_status_output(
            "Login:       Logged in\n"
            "Connection:  Connected to Frankfurt - Sausage Party\n"
            "Protocol:    WireGuard:65142\n"
            "Data usage:  5.12 GB / 10.00 GB\n"
            "Internet:    Available\n"
        )
        out = render_dashboard(
            settings=Settings(),
            accounts=accounts,
            state=AppState(active_account="user_9"),
            live_status=st,
            app_running=True,
            task_installed=True,
            task_info="Status: Ready",
        )
        plain = strip_ansi(out)
        self.assertIn("+3 more in accounts.txt", plain)
        self.assertIn("user_9", plain)  # Active account must always be visible!
        self.assertIn("ACTIVE", plain)
        for line in plain.splitlines():
            self.assertEqual(len(line), 66, f"Misaligned row ({len(line)}): {line!r}")

    def test_menu_expired_cooldown_dynamic_interval_and_full_quota_aligns(self) -> None:
        now = datetime(2026, 12, 16, 12, 0, tzinfo=timezone.utc)
        accounts = [
            Account(username="alex_main", password="p1"),
            Account(username="alex_backup", password="p2"),
            Account(username="alex_ready_again", password="p3"),
        ]
        state = AppState(
            active_account="alex_backup",
            failed_accounts={
                "alex_main": FailedAccountInfo(
                    reason="quota",
                    category="out_of_data",
                    since="2026-12-16T10:00:00+00:00",
                    retry_after="2026-12-17T10:00:00+00:00",
                ),
                "alex_ready_again": FailedAccountInfo(
                    reason="old_error",
                    category="login_error",
                    since="2026-12-15T01:00:00+00:00",
                    retry_after="2026-12-16T11:00:00+00:00",
                ),
            },
        )
        st = parse_status_output(
            "Login:       Logged in\n"
            "Connection:  Connected to Germany - Frankfurt - Sausage Party Very Long Name\n"
            "Protocol:    WireGuard:65142\n"
            "Data usage:  10.00 GB / 10.00 GB\n"
            "Internet:    Available\n"
        )
        out = render_dashboard(
            settings=Settings(threshold_percent=100.0, interval_minutes=5),
            accounts=accounts,
            state=state,
            live_status=st,
            app_running=True,
            task_installed=True,
            task_info="Status: Ready",
            now=now,
        )
        plain = strip_ansi(out)
        self.assertIn("run silently every 5 min", plain)
        self.assertIn("COOLDOWN (out_of_data)", plain)
        self.assertNotIn("COOLDOWN (login_error)", plain)
        self.assertIn("alex_ready_again       READY", plain)
        for line in plain.splitlines():
            self.assertEqual(len(line), 66, f"Misaligned row ({len(line)}): {line!r}")

    def test_menu_blank_enter_refreshes_without_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = Storage(Path(tmp))
            with (
                mock.patch("sys.stdin.isatty", return_value=True),
                mock.patch("windscribe_switcher.menu.enable_windows_ansi", return_value=True),
                mock.patch("windscribe_switcher.menu._clear_screen"),
                mock.patch("windscribe_switcher.menu.query_task_status", return_value=(False, "")),
                mock.patch("windscribe_switcher.menu.WindscribeCLI.is_app_running", return_value=False),
                mock.patch("builtins.input", side_effect=["", "0"]) as mock_input,
                mock.patch("builtins.print") as mock_print,
            ):
                rc = run_interactive_menu(storage, handlers={})
            self.assertEqual(rc, 0)
            self.assertEqual(mock_input.call_count, 2)
            printed = "\n".join(" ".join(str(a) for a in call.args) for call in mock_print.call_args_list)
            self.assertNotIn("Invalid selection", printed)

    def test_menu_switch_picker_selects_account_next_and_cancel(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = Storage(Path(tmp))
            storage.accounts_path.write_text("user1:p1\nuser2:p2\n", encoding="utf-8")
            picked: list[Optional[str]] = []

            def fake_switch(target: Optional[str] = None) -> int:
                picked.append(target)
                return 0

            with (
                mock.patch("sys.stdin.isatty", return_value=True),
                mock.patch("windscribe_switcher.menu.enable_windows_ansi", return_value=True),
                mock.patch("windscribe_switcher.menu._clear_screen"),
                mock.patch("windscribe_switcher.menu._pause_for_enter"),
                mock.patch("windscribe_switcher.menu.query_task_status", return_value=(False, "")),
                mock.patch("windscribe_switcher.menu.WindscribeCLI.is_app_running", return_value=False),
                mock.patch("builtins.input", side_effect=["3", "2", "3", "", "3", "0", "0"]),
                mock.patch("builtins.print"),
            ):
                rc = run_interactive_menu(storage, handlers={"switch": fake_switch})
            self.assertEqual(rc, 0)
            self.assertEqual(picked, ["user2", None])

    def test_settings_card_aligns_and_submenu_saves_cli_protocol_and_location(self) -> None:
        for pres in (True, False):
            card = strip_ansi(
                render_settings_card(
                    Settings(
                        protocol="wireguard:65142",
                        location="Sausage Party",
                        preserve_location=pres,
                    )
                )
            )
            for line in card.splitlines():
                self.assertEqual(len(line), 66, f"Misaligned settings row ({len(line)}): {line!r}")

        sample_locs = parse_locations_output(
            "Best Location - 1984 (10 Gbps)\n"
            "Germany - Frankfurt - Castle (Pro) (10 Gbps)\n"
            "Germany - Frankfurt - Sausage Party (10 Gbps)\n"
            "Netherlands - Amsterdam - Tulip (10 Gbps)\n"
        )
        self.assertEqual(len(sample_locs), 3)
        self.assertTrue(sample_locs[0].is_pro)
        self.assertEqual(sample_locs[1].nickname, "Sausage Party")
        self.assertEqual(parse_ports_output("443, 80, 53, 123, 1194, 65142\n"), ["443", "80", "53", "123", "1194", "65142"])

        with tempfile.TemporaryDirectory() as tmp:
            storage = Storage(Path(tmp))
            storage.save_settings(Settings(protocol="ikev2:500", location="best", preserve_location=True))

            fake_cli = mock.MagicMock()
            fake_cli.is_app_running.return_value = True
            fake_cli.ports.return_value = (CommandResult(0, "443, 80", ""), ["443", "80"])
            fake_cli.locations.return_value = (CommandResult(0, "", ""), sample_locs)
            fake_cli.connect.return_value = CommandResult(0, "Connected", "")
            fake_cli.status.return_value = (
                CommandResult(0, "", ""),
                parse_status_output("Login: Logged in\nConnection: Connected to Frankfurt - Sausage Party\nProtocol: WireGuard:443\n"),
            )

            # Sequence:
            # 1 -> Protocol -> 1 (WireGuard) -> 1 (port 443) -> "" (No reconnect now)
            # 2 -> Location -> 2 (Free) -> 1 (Sausage Party) -> 1 (Turn Preserve OFF) -> "1" (Yes reconnect now!)
            # 3 -> Toggle Preserve back ON
            # 0 -> Back
            with (
                mock.patch("windscribe_switcher.menu._clear_screen"),
                mock.patch("windscribe_switcher.menu._pause_for_enter"),
                mock.patch("builtins.input", side_effect=["1", "1", "1", "", "2", "2", "1", "1", "1", "3", "0"]),
                mock.patch("builtins.print"),
            ):
                run_settings_menu(storage, fake_cli)

            saved = storage.load_settings()
            self.assertEqual(saved.protocol, "wireguard:443")
            self.assertEqual(saved.location, "Sausage Party")
            self.assertTrue(saved.preserve_location)
            fake_cli.connect.assert_called_once_with("Sausage Party", "wireguard:443")

            # Single-port protocol (e.g., IKEv2 -> ["500"]) auto-saves as "ikev2:500" with port included
            fake_cli.ports.return_value = (CommandResult(0, "500", ""), ["500"])
            with (
                mock.patch("windscribe_switcher.menu._clear_screen"),
                mock.patch("windscribe_switcher.menu._pause_for_enter"),
                mock.patch("builtins.input", side_effect=["1", "2", "", "0"]),
                mock.patch("builtins.print"),
            ):
                run_settings_menu(storage, fake_cli)
            self.assertEqual(storage.load_settings().protocol, "ikev2:500")

    def test_menu_check_update_press_1_opens_browser_and_enter_returns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            storage = Storage(Path(tmp))
            release_url = "https://github.com/alirezanick66/windscribe-switcher/releases/tag/v1.0.0"
            with (
                mock.patch("sys.stdin.isatty", return_value=True),
                mock.patch("windscribe_switcher.menu.enable_windows_ansi", return_value=True),
                mock.patch("windscribe_switcher.menu._clear_screen"),
                mock.patch("windscribe_switcher.menu.query_task_status", return_value=(False, "")),
                mock.patch("windscribe_switcher.menu.WindscribeCLI.is_app_running", return_value=False),
                mock.patch("windscribe_switcher.menu.webbrowser.open") as mock_open,
                mock.patch("builtins.input", side_effect=["6", "1", "6", "", "0"]),
                mock.patch("builtins.print"),
            ):
                rc = run_interactive_menu(storage, handlers={"check-update": lambda: release_url})
            self.assertEqual(rc, 0)
            mock_open.assert_called_once_with(release_url)


class ProcessCheckTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "nt", "Windows process check only runs on Windows")
    def test_process_check_windows(self) -> None:
        self.assertTrue(is_process_running("explorer.exe"))
        self.assertFalse(is_process_running("definitely_not_running_windscribe_xyz.exe"))

    def test_linux_proc_scanner_matches_windscribe_and_ignores_helper_and_switcher(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            proc = Path(tmp)
            # Background helper & our own switcher must NOT trigger a false positive
            (proc / "101").mkdir()
            (proc / "101" / "comm").write_text("windscribe-helper\n", encoding="utf-8")
            (proc / "101" / "cmdline").write_bytes(b"/opt/windscribe/windscribe-helper\x00")
            (proc / "102").mkdir()
            (proc / "102" / "comm").write_text("ws-switcher\n", encoding="utf-8")
            (proc / "102" / "cmdline").write_bytes(b"/home/user/ws-switcher\x00check\x00")
            self.assertFalse(_is_linux_process_running(("windscribe",), proc_root=proc))

            # Actual Windscribe desktop app process IS detected
            (proc / "205").mkdir()
            (proc / "205" / "comm").write_text("Windscribe\n", encoding="utf-8")
            (proc / "205" / "cmdline").write_bytes(b"/opt/windscribe/Windscribe\x00")
            self.assertTrue(_is_linux_process_running(("windscribe",), proc_root=proc))

    def test_linux_find_windscribe_cli_ignores_windows_path(self) -> None:
        with (
            mock.patch("windscribe_switcher.windscribe.shutil.which", return_value="/usr/bin/windscribe-cli"),
            mock.patch("windscribe_switcher.windscribe.os.path.isfile", return_value=False),
        ):
            found = find_windscribe_cli(
                r"C:\Program Files\Windscribe\windscribe-cli.exe",
                platform_name="linux",
            )
        self.assertEqual(found, "/usr/bin/windscribe-cli")


class SchedulerXmlTests(unittest.TestCase):
    def test_build_task_xml_python_mode(self) -> None:
        xml = build_task_xml(
            interval_minutes=1,
            command_exe=r"C:\Program Files\Python314\pythonw.exe",
            arguments="-m windscribe_switcher check",
            working_dir=r"C:\Projects\windscribe-switcher",
            user_id=r"PC\User",
        )
        self.assertIn("<Interval>PT1M</Interval>", xml)
        self.assertIn("pythonw.exe", xml)
        self.assertIn("-m windscribe_switcher check", xml)

    def test_resolve_background_command_frozen_prefers_bg_exe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cli_exe = Path(tmp) / "ws-switcher.exe"
            bg_exe = Path(tmp) / "ws-switcher-bg.exe"
            cli_exe.write_bytes(b"")
            bg_exe.write_bytes(b"")
            with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(
                sys, "executable", str(cli_exe)
            ):
                cmd, args = resolve_background_command(platform_name="win32")
            self.assertEqual(Path(cmd).resolve(), bg_exe.resolve())
            self.assertEqual(args, "check")

    def test_resolve_background_command_frozen_fallback_without_bg_exe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            cli_exe = Path(tmp) / "ws-switcher.exe"
            cli_exe.write_bytes(b"")
            with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(
                sys, "executable", str(cli_exe)
            ):
                cmd, args = resolve_background_command(platform_name="win32")
            self.assertEqual(Path(cmd).resolve(), cli_exe.resolve())
            self.assertEqual(args, "check")

    def test_resolve_background_command_linux_frozen_and_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            lin_bin = Path(tmp) / "ws-switcher"
            lin_bin.write_bytes(b"")
            with mock.patch.object(sys, "frozen", True, create=True), mock.patch.object(
                sys, "executable", str(lin_bin)
            ):
                cmd, args = resolve_background_command(platform_name="linux")
            self.assertEqual(Path(cmd).resolve(), lin_bin.resolve())
            self.assertEqual(args, "check")

        with mock.patch.object(sys, "frozen", False, create=True):
            cmd2, args2 = resolve_background_command(platform_name="linux")
        self.assertEqual(args2, "-m windscribe_switcher check")
        self.assertTrue(cmd2)

    def test_linux_systemd_unit_and_timer_generation(self) -> None:
        svc = build_systemd_service(
            command_exe="/opt/ws/ws-switcher",
            arguments="check",
            working_dir="/opt/ws",
        )
        self.assertIn("Type=oneshot", svc)
        self.assertIn('WorkingDirectory="/opt/ws"', svc)
        self.assertIn('ExecStart="/opt/ws/ws-switcher" check', svc)

        tmr = build_systemd_timer(interval_minutes=2, service_name="windscribe-switcher.service")
        self.assertIn("OnUnitActiveSec=2min", tmr)
        self.assertIn("Unit=windscribe-switcher.service", tmr)
        self.assertIn("WantedBy=timers.target", tmr)

    def test_linux_crontab_upsert_and_remove_preserves_existing_jobs(self) -> None:
        self.assertEqual(build_cron_schedule(1), "* * * * *")
        self.assertEqual(build_cron_schedule(5), "*/5 * * * *")
        self.assertEqual(build_cron_schedule(60), "0 * * * *")

        existing = "0 3 * * * /usr/local/bin/backup.sh\n"
        updated = upsert_cron_entry(
            existing,
            interval_minutes=1,
            command_exe="/home/user/ws-switcher",
            arguments="check",
            working_dir="/home/user",
        )
        self.assertIn("/usr/local/bin/backup.sh", updated)
        self.assertIn("* * * * * cd /home/user && /home/user/ws-switcher check >/dev/null 2>&1 # windscribe-switcher", updated)

        # Updating again replaces instead of duplicating
        updated2 = upsert_cron_entry(
            updated,
            interval_minutes=5,
            command_exe="/home/user/ws-switcher",
            arguments="check",
            working_dir="/home/user",
        )
        self.assertEqual(updated2.count("# windscribe-switcher"), 1)
        self.assertIn("*/5 * * * *", updated2)

        cleaned, removed = remove_cron_entry(updated2)
        self.assertTrue(removed)
        self.assertIn("/usr/local/bin/backup.sh", cleaned)
        self.assertNotIn("# windscribe-switcher", cleaned)


class UpdaterTests(unittest.TestCase):
    def _null_logger(self) -> logging.Logger:
        logger = logging.getLogger("windscribe_switcher.updater_test")
        logger.handlers.clear()
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
        return logger

    def test_semver_comparison(self) -> None:
        self.assertEqual(parse_semver("v1.2.3"), (1, 2, 3))
        self.assertTrue(is_newer_version("v1.0.1", "1.0.0"))
        self.assertTrue(is_newer_version("v1.10.0", "v1.2.0"))
        self.assertFalse(is_newer_version("v1.0.0", "1.0.0"))
        self.assertFalse(is_newer_version("0.9.9", "1.0.0"))

    def test_update_check_throttle_and_dedup(self) -> None:
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        settings = Settings(check_updates=True, update_check_interval_hours=12.0)
        state = AppState()
        notifier = FakeNotifier()
        calls = 0

        def fake_fetch() -> Optional[ReleaseInfo]:
            nonlocal calls
            calls += 1
            return ReleaseInfo(tag="v1.1.0", version="1.1.0", url="https://github.com/example/releases/v1.1.0")

        # First check triggers fetch and notifies once
        rel1 = check_for_update_if_due(
            settings=settings,
            state=state,
            notifier=notifier,
            logger=self._null_logger(),
            now=now,
            current_version="1.0.0",
            fetcher=fake_fetch,
        )
        self.assertIsNotNone(rel1)
        self.assertEqual(calls, 1)
        self.assertEqual(len(notifier.sent), 1)

        # 6 hours later: throttled, no network fetch
        rel2 = check_for_update_if_due(
            settings=settings,
            state=state,
            notifier=notifier,
            logger=self._null_logger(),
            now=now + timedelta(hours=6),
            current_version="1.0.0",
            fetcher=fake_fetch,
        )
        self.assertIsNone(rel2)
        self.assertEqual(calls, 1)

        # 13 hours later: fetches again, but same tag v1.1.0 does NOT re-notify
        rel3 = check_for_update_if_due(
            settings=settings,
            state=state,
            notifier=notifier,
            logger=self._null_logger(),
            now=now + timedelta(hours=13),
            current_version="1.0.0",
            fetcher=fake_fetch,
        )
        self.assertIsNotNone(rel3)
        self.assertEqual(calls, 2)
        self.assertEqual(len(notifier.sent), 1)

    def test_update_check_disabled_never_fetches(self) -> None:
        settings = Settings(check_updates=False)
        state = AppState()
        notifier = FakeNotifier()
        called = False

        def fail_if_called():
            nonlocal called
            called = True
            return None

        check_for_update_if_due(
            settings=settings,
            state=state,
            notifier=notifier,
            logger=self._null_logger(),
            now=datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc),
            fetcher=fail_if_called,
        )
        self.assertFalse(called)
        self.assertEqual(len(notifier.sent), 0)


if __name__ == "__main__":
    unittest.main()
