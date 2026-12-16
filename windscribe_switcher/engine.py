"""Core failover evaluation, cooldown management, and account switching engine."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Optional

from .config import Account, FailedAccountInfo, Settings, Storage
from .notify import Notifier
from .parser import (
    DataUsage,
    WindscribeStatus,
    classify_error_text,
    extract_connect_candidates,
)
from .updater import check_for_update_if_due
from .windscribe import WindscribeCLI


@dataclass
class FailoverTrigger:
    should_switch: bool
    category: str = ""
    reason: str = ""
    needs_confirmation: bool = False


@dataclass
class EngineOutcome:
    action: str  # ok, skipped, switched, failed, dry_run
    message: str
    from_account: Optional[str] = None
    to_account: Optional[str] = None
    reason: str = ""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso_format(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def parse_iso(ts: str) -> Optional[datetime]:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


def check_data_usage_trigger(usage: Optional[DataUsage], settings: Settings) -> Optional[FailoverTrigger]:
    """Return a FailoverTrigger if data usage reached or exceeded threshold_percent."""
    if usage is None or usage.unlimited:
        return None
    pct = usage.percent_used
    if pct is not None and settings.threshold_percent > 0 and pct >= settings.threshold_percent:
        return FailoverTrigger(
            should_switch=True,
            category="out_of_data",
            reason=f"Data usage reached {pct:.1f}% ({usage.raw})",
            needs_confirmation=False,
        )
    return None


def evaluate_status(status: WindscribeStatus, settings: Settings) -> FailoverTrigger:
    """Evaluate a parsed WindscribeStatus against quota (>= 95%) and account error triggers."""
    if status.is_internet_unavailable:
        return FailoverTrigger(
            should_switch=False,
            category="network_error",
            reason="Internet is unavailable; skipping failover",
        )

    if status.login_error:
        cat = classify_error_text(status.login_error)
        if cat in ("network_error", "transient_cli", "unknown_error"):
            return FailoverTrigger(
                should_switch=False,
                category=cat,
                reason=f"Non-account login error ({cat}), not switching: {status.login_error}",
            )
        return FailoverTrigger(
            should_switch=True,
            category=cat,
            reason=f"Login error: {status.login_error}",
            needs_confirmation=(cat != "out_of_data"),
        )

    if status.is_logged_out:
        if settings.failover_on_logged_out:
            return FailoverTrigger(
                should_switch=True,
                category="account_error",
                reason="Windscribe is logged out",
                needs_confirmation=True,
            )
        return FailoverTrigger(should_switch=False, reason="Logged out (failover_on_logged_out=False)")

    if status.connection_error:
        cat = classify_error_text(status.connection_error)
        if cat in ("out_of_data", "account_error"):
            return FailoverTrigger(
                should_switch=True,
                category=cat,
                reason=f"Connection error: {status.connection_error}",
                needs_confirmation=(cat != "out_of_data"),
            )

    quota_trigger = check_data_usage_trigger(status.data_usage, settings)
    if quota_trigger is not None:
        return quota_trigger

    return FailoverTrigger(should_switch=False, reason="Account healthy")


class FailoverEngine:
    """Coordinates status checks, cooldown tracking, account switching, and notifications."""

    def __init__(
        self,
        storage: Storage,
        cli: Optional[WindscribeCLI] = None,
        notifier: Optional[Notifier] = None,
        logger: Optional[logging.Logger] = None,
        now_fn: Callable[[], datetime] = utc_now,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        self.storage = storage
        self.logger = logger or storage.create_logger()
        self.settings = storage.load_settings()
        self.accounts = storage.load_accounts()
        self.state = storage.load_state()
        self.cli = cli or WindscribeCLI(cli_path=self.settings.windscribe_cli_path)
        self.notifier = notifier or Notifier(enabled=self.settings.notifications, logger=self.logger)
        self._now = now_fn
        self._sleep = sleep_fn

    def _active_username(self) -> Optional[str]:
        if self.state.active_account:
            return self.state.active_account
        return self.accounts[0].username if self.accounts else None

    def _is_in_cooldown(self, username: str, now: datetime) -> bool:
        info = self.state.failed_accounts.get(username)
        if not info:
            return False
        retry_at = parse_iso(info.retry_after)
        if retry_at is None:
            return False
        if now >= retry_at:
            self.state.failed_accounts.pop(username, None)
            return False
        return True

    def _mark_failed(
        self,
        username: str,
        category: str,
        reason: str,
        *,
        needs_manual_action: bool = False,
    ) -> None:
        now = self._now()
        hours = (
            self.settings.data_cooldown_hours
            if category == "out_of_data"
            else self.settings.error_cooldown_hours
        )
        retry_at = now + timedelta(hours=max(0.1, hours))
        self.state.failed_accounts[username] = FailedAccountInfo(
            reason=reason,
            category=category,
            since=iso_format(now),
            retry_after=iso_format(retry_at),
            needs_manual_action=needs_manual_action,
        )

    def _notify_once(
        self,
        key: str,
        title: str,
        message: str,
        cooldown_minutes: int = 60,
        *,
        urgent: bool = False,
    ) -> None:
        now = self._now()
        last_ts = parse_iso(self.state.notified_keys.get(key, ""))
        if last_ts is not None and (now - last_ts) < timedelta(minutes=cooldown_minutes):
            return
        self.notifier.send(title, message, urgent=urgent)
        self.state.notified_keys[key] = iso_format(now)

    def _ordered_candidates(self, exclude: set[str], target_username: Optional[str] = None) -> list[Account]:
        now = self._now()
        if target_username:
            return [a for a in self.accounts if a.username == target_username]

        current = self._active_username()
        start_idx = 0
        for idx, acc in enumerate(self.accounts):
            if acc.username == current:
                start_idx = (idx + 1) % len(self.accounts)
                break
        rotated = self.accounts[start_idx:] + self.accounts[:start_idx]

        eligible: list[Account] = []
        for acc in rotated:
            if acc.username in exclude:
                continue
            if self._is_in_cooldown(acc.username, now):
                self.logger.info(
                    "Skipping account '%s' (in cooldown until %s)",
                    acc.username,
                    self.state.failed_accounts[acc.username].retry_after,
                )
                continue
            eligible.append(acc)
        return eligible

    def _touch_last_check(self) -> None:
        self.state.last_check = iso_format(self._now())

    def run_check(self, *, dry_run: bool = False) -> EngineOutcome:
        """Run one automated health/quota check and failover if triggered."""
        if not self.accounts:
            msg = f"No accounts found in {self.storage.accounts_path}. Add lines as username:password."
            self.logger.warning(msg)
            return EngineOutcome(action="skipped", message=msg)

        if self.settings.skip_when_app_not_running and not self.cli.is_app_running():
            msg = "Windscribe app is not running; skipping check (will not auto-launch)."
            self.logger.debug(msg)
            return EngineOutcome(action="skipped", message=msg)

        if not self.state.active_account:
            self.state.active_account = self._active_username()

        res, status = self.cli.status()
        if status is None:
            err_text = res.combined or "Unknown windscribe-cli error"
            cat = classify_error_text(err_text)
            self.state.consecutive_ipc_errors += 1
            self.state.last_check = iso_format(self._now())
            self.logger.warning(
                "Could not read Windscribe status (%s, count=%d): %s",
                cat,
                self.state.consecutive_ipc_errors,
                err_text,
            )
            if self.state.consecutive_ipc_errors >= 3:
                self._notify_once(
                    "ipc_error",
                    "Windscribe Switcher Warning",
                    f"Cannot reach Windscribe CLI ({self.state.consecutive_ipc_errors}x): {err_text[:140]}",
                    cooldown_minutes=60,
                )
            if not dry_run:
                self.storage.save_state(self.state)
            return EngineOutcome(action="failed", message=f"CLI status error: {err_text}")

        self.state.consecutive_ipc_errors = 0
        self._touch_last_check()

        if status.is_busy:
            msg = f"Windscribe is busy ({status.login} / {status.connection}); skipping this check."
            self.logger.info(msg)
            if not dry_run:
                self.storage.save_state(self.state)
            return EngineOutcome(action="skipped", message=msg)

        trigger = evaluate_status(status, self.settings)
        if not trigger.should_switch:
            if trigger.category in ("network_error", "transient_cli", "unknown_error"):
                msg = f"Skipped ({self.state.active_account}): {trigger.reason}"
                self.logger.warning(msg)
                if not dry_run:
                    self.storage.save_state(self.state)
                return EngineOutcome(action="skipped", message=msg)

            if self.state.active_account and self.state.active_account in self.state.failed_accounts:
                self.state.failed_accounts.pop(self.state.active_account, None)
            self.state.notified_keys.pop("all_failed", None)
            usage_str = status.data_usage.raw if status.data_usage else "n/a"
            msg = f"OK ({self.state.active_account}): {status.login} | {status.connection or 'No tunnel'} | Data: {usage_str}"
            self.logger.debug(msg)
            if not dry_run:
                check_for_update_if_due(
                    settings=self.settings,
                    state=self.state,
                    notifier=self.notifier,
                    logger=self.logger,
                    now=self._now(),
                )
                self.storage.save_state(self.state)
            return EngineOutcome(action="ok", message=msg)

        if trigger.needs_confirmation and self.settings.recheck_delay_seconds > 0 and not dry_run:
            self.logger.info(
                "Potential failover trigger (%s); rechecking in %ds...",
                trigger.reason,
                self.settings.recheck_delay_seconds,
            )
            self._sleep(self.settings.recheck_delay_seconds)
            _, status2 = self.cli.status()
            if status2 is not None and not status2.is_busy:
                status = status2
                self._touch_last_check()
                trigger = evaluate_status(status, self.settings)
                if not trigger.should_switch:
                    msg = f"Transient issue resolved on recheck ({self.state.active_account})."
                    self.logger.info(msg)
                    self.storage.save_state(self.state)
                    return EngineOutcome(action="ok", message=msg)

        self.logger.warning(
            "Failover triggered on '%s' [%s]: %s",
            self.state.active_account,
            trigger.category,
            trigger.reason,
        )

        if dry_run:
            candidates = self._ordered_candidates(exclude={self.state.active_account or ""})
            next_user = candidates[0].username if candidates else "(none available)"
            return EngineOutcome(
                action="dry_run",
                message=f"[DRY RUN] Would switch from '{self.state.active_account}' to '{next_user}' because: {trigger.reason}",
                from_account=self.state.active_account,
                to_account=candidates[0].username if candidates else None,
                reason=trigger.reason,
            )

        return self._perform_failover(
            previous_status=status,
            trigger_category=trigger.category,
            trigger_reason=trigger.reason,
            mark_current_failed=True,
        )

    def manual_switch(self, target_username: Optional[str] = None, *, dry_run: bool = False) -> EngineOutcome:
        """Manually switch to a specific username or the next account in accounts.txt."""
        if not self.accounts:
            return EngineOutcome(action="failed", message=f"No accounts found in {self.storage.accounts_path}.")

        if target_username and not any(a.username == target_username for a in self.accounts):
            return EngineOutcome(action="failed", message=f"Account '{target_username}' not found in accounts.txt.")

        effective_target = target_username
        if effective_target is None and self.state.active_account is None and len(self.accounts) == 1:
            effective_target = self.accounts[0].username

        _, status = self.cli.status()
        if status is not None:
            self._touch_last_check()

        if dry_run:
            exclude = set() if effective_target else {self._active_username() or ""}
            candidates = self._ordered_candidates(exclude=exclude, target_username=effective_target)
            if not candidates and effective_target:
                candidates = [a for a in self.accounts if a.username == effective_target]
            next_user = candidates[0].username if candidates else "(none available)"
            return EngineOutcome(
                action="dry_run",
                message=f"[DRY RUN] Would manually switch from '{self.state.active_account or self._active_username()}' to '{next_user}'.",
                from_account=self.state.active_account or self._active_username(),
                to_account=candidates[0].username if candidates else None,
                reason="Manual switch",
            )

        return self._perform_failover(
            previous_status=status,
            trigger_category="manual",
            trigger_reason="Manual switch",
            mark_current_failed=False,
            target_username=effective_target,
        )

    def _perform_failover(
        self,
        *,
        previous_status: Optional[WindscribeStatus],
        trigger_category: str,
        trigger_reason: str,
        mark_current_failed: bool,
        target_username: Optional[str] = None,
    ) -> EngineOutcome:
        current = self._active_username()
        was_connected = bool(previous_status and previous_status.is_connected)
        prev_location = previous_status.connected_location_raw if previous_status else None
        keep_firewall = bool(previous_status and previous_status.firewall_enabled)

        if mark_current_failed and current:
            self._mark_failed(current, trigger_category, trigger_reason)

        exclude = set() if target_username else ({current} if current else set())
        candidates = self._ordered_candidates(exclude=exclude, target_username=target_username)
        if not candidates:
            if len(self.accounts) == 1 and current == self.accounts[0].username and not target_username:
                msg = (
                    f"Only 1 account in accounts.txt ('{current}' is already active). "
                    "Add another account to switch."
                )
            else:
                msg = f"No eligible backup account available! Trigger: {trigger_reason}"
            if trigger_category == "manual":
                self.logger.warning(msg)
            else:
                self.logger.error(msg)
                self._notify_once(
                    "all_failed",
                    "Windscribe Switcher: Action Required",
                    f"All backup accounts are exhausted or in cooldown. ({trigger_reason})",
                    cooldown_minutes=60,
                    urgent=True,
                )
            self.storage.save_state(self.state)
            return EngineOutcome(
                action="failed",
                message=msg,
                from_account=current,
                reason=trigger_reason,
            )

        if previous_status is None or not previous_status.is_logged_out:
            self.logger.info("Logging out current Windscribe session (keep_firewall=%s)...", keep_firewall)
            logout_res = self.cli.logout(keep_firewall=keep_firewall)
            if not logout_res.ok and "already logged out" not in logout_res.combined.lower():
                self.logger.warning("Logout returned non-zero (%s): %s", logout_res.returncode, logout_res.combined)

        errors: list[str] = []
        for candidate in candidates:
            def _notify_possible_captcha(user: str = candidate.username) -> None:
                self.logger.warning(
                    "Login to '%s' is taking longer than usual — possible CAPTCHA puzzle in Windscribe GUI.",
                    user,
                )
                self.notifier.send(
                    f"Windscribe: Check CAPTCHA ({user})",
                    "Login is waiting. Open the Windscribe window and slide the puzzle if shown.",
                    urgent=True,
                )

            self.logger.info("Logging in to '%s'...", candidate.username)
            login_res = self.cli.login(
                candidate.username,
                candidate.password,
                on_slow_login=_notify_possible_captcha,
            )
            if not login_res.ok:
                err_out = login_res.combined or f"Exit code {login_res.returncode}"
                cat = classify_error_text(err_out)
                if cat in ("network_error", "transient_cli"):
                    msg = (
                        f"Network/API error while logging in to '{candidate.username}' ({err_out}); "
                        "aborting switch without putting backup account in cooldown."
                    )
                    self.logger.warning(msg)
                    self.storage.save_state(self.state)
                    return EngineOutcome(
                        action="skipped",
                        message=msg,
                        from_account=current,
                        reason=err_out,
                    )
                needs_manual = cat == "captcha_required" or "incorrect" in err_out.lower()
                self.logger.error("Login failed for '%s' [%s]: %s", candidate.username, cat, err_out)
                errors.append(f"{candidate.username}: {err_out}")
                self._mark_failed(candidate.username, cat, err_out, needs_manual_action=needs_manual)
                if cat == "captcha_required":
                    self._notify_once(
                        f"captcha:{candidate.username}",
                        "Windscribe Switcher: CAPTCHA Required",
                        f"Account '{candidate.username}' requires manual CAPTCHA login.",
                        cooldown_minutes=60,
                        urgent=True,
                    )
                continue

            _, new_status = self.cli.status()
            if new_status is not None:
                self._touch_last_check()
                if trigger_category != "manual":
                    quota_issue = check_data_usage_trigger(new_status.data_usage, self.settings)
                    if quota_issue is not None:
                        self.logger.warning(
                            "Backup account '%s' is also over data threshold: %s",
                            candidate.username,
                            quota_issue.reason,
                        )
                        errors.append(f"{candidate.username}: {quota_issue.reason}")
                        self._mark_failed(candidate.username, "out_of_data", quota_issue.reason)
                        self.cli.logout(keep_firewall=keep_firewall)
                        continue

            from_account = (
                self.state.active_account
                if self.state.active_account is not None
                else (None if current == candidate.username else current)
            )
            self.state.active_account = candidate.username
            self.state.failed_accounts.pop(candidate.username, None)
            self.state.notified_keys.pop("all_failed", None)
            self.state.last_switch = {
                "timestamp": iso_format(self._now()),
                "from": from_account,
                "to": candidate.username,
                "category": trigger_category,
                "reason": trigger_reason,
            }

            connect_note = ""
            if was_connected or self.settings.auto_connect_after_switch:
                connect_note = self._reconnect(prev_location)

            self.storage.save_state(self.state)
            if from_account and from_account != candidate.username:
                summary = f"Switched from '{from_account}' to '{candidate.username}' ({trigger_reason})."
            else:
                summary = f"Switched to '{candidate.username}' ({trigger_reason})."
            if connect_note:
                summary += f" {connect_note}"
            self.logger.info(summary)
            self.notifier.send(
                f"Windscribe Switched -> {candidate.username}",
                f"Reason: {trigger_reason}" + (f"\n{connect_note}" if connect_note else ""),
            )
            return EngineOutcome(
                action="switched",
                message=summary,
                from_account=from_account,
                to_account=candidate.username,
                reason=trigger_reason,
            )

        msg = "Failover failed for all candidate accounts: " + " | ".join(errors)
        self.logger.error(msg)
        if trigger_category != "manual":
            self._notify_once(
                "all_failed",
                "Windscribe Switcher Failed",
                "Could not switch to any backup account. Check switcher.log for details.",
                cooldown_minutes=60,
                urgent=True,
            )
        self.storage.save_state(self.state)
        return EngineOutcome(
            action="failed",
            message=msg,
            from_account=current,
            reason=trigger_reason,
        )

    def _reconnect(self, previous_location: Optional[str]) -> str:
        protocol = self.settings.protocol or None
        targets: list[str] = []
        if self.settings.preserve_location and previous_location:
            targets.extend(extract_connect_candidates(previous_location))
        if self.settings.location:
            targets.append(self.settings.location)
        if "best" not in [t.lower() for t in targets]:
            targets.append("best")

        ordered_targets = list(dict.fromkeys(t for t in targets if t))
        for loc in ordered_targets:
            self.logger.info("Connecting to '%s' (protocol=%s)...", loc, protocol or "default")
            res = self.cli.connect(loc, protocol)
            if res.ok:
                _, post_status = self.cli.status()
                if post_status is not None:
                    self._touch_last_check()
                    return f"Connected: {post_status.connection}"
                return f"Connected to {loc}"
            self.logger.warning("Connect to '%s' failed: %s", loc, res.combined)

        if protocol:
            res = self.cli.connect("best", None)
            if res.ok:
                return "Connected to best (default protocol)"
        return "Warning: logged in, but automatic reconnect failed."
