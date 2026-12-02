"""
Phase 3 Tests: Phone Alerts (Long tasks, Downloads, Battery, Quiet hours, Rate limiting)
and Clipboard Sync (/clip, /setclip, secret filtering, auto-sync debounce).
100% offline, zero network dependencies.
"""
import os
import sys
import time
import datetime
import tempfile
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from notifier import (
    QuietHoursManager, RateLimiter, AlertNotifier
)
from clipboard_sync import (
    calculate_shannon_entropy, looks_like_secret, ClipboardSyncManager
)
from security import TIER_1
from approvals import approval_manager


class FakeTelegram:
    def __init__(self):
        self.sent_messages = []

    def send_message(self, chat_id, text, reply_markup=None, parse_mode="HTML"):
        self.sent_messages.append({"chat_id": chat_id, "text": text, "reply_markup": reply_markup})
        return True


# ==========================================
# 1. Quiet Hours Midnight Rollover Tests
# ==========================================
def test_quiet_hours_midnight_rollover():
    window = "23:30-07:00"

    # 23:45 -> In quiet hours
    t1 = datetime.time(23, 45)
    assert QuietHoursManager.is_in_quiet_hours(window, t1) is True

    # 02:30 -> In quiet hours
    t2 = datetime.time(2, 30)
    assert QuietHoursManager.is_in_quiet_hours(window, t2) is True

    # 06:59 -> In quiet hours
    t3 = datetime.time(6, 59)
    assert QuietHoursManager.is_in_quiet_hours(window, t3) is True

    # 12:00 noon -> NOT in quiet hours
    t4 = datetime.time(12, 0)
    assert QuietHoursManager.is_in_quiet_hours(window, t4) is False

    # 23:15 -> NOT in quiet hours
    t5 = datetime.time(23, 15)
    assert QuietHoursManager.is_in_quiet_hours(window, t5) is False

    # Disabled
    assert QuietHoursManager.is_in_quiet_hours("off", t1) is False
    assert QuietHoursManager.is_in_quiet_hours("", t1) is False


# ==========================================
# 2. Dual Rate Limiter Tests
# ==========================================
def test_rate_limiter_cooldown_and_hourly_cap():
    limiter = RateLimiter(type_cooldown_sec=60.0, hourly_max=3)
    base_t = 1000.0

    # 1. First send of type A allowed
    assert limiter.can_send("type_a", now=base_t) is True
    limiter.record_sent("type_a", now=base_t)

    # 2. Immediate second send of type A blocked by 60s cooldown
    assert limiter.can_send("type_a", now=base_t + 10.0) is False

    # 3. Type B allowed immediately (different alert type)
    assert limiter.can_send("type_b", now=base_t + 10.0) is True
    limiter.record_sent("type_b", now=base_t + 10.0)

    # 4. Third event (type C) allowed
    assert limiter.can_send("type_c", now=base_t + 20.0) is True
    limiter.record_sent("type_c", now=base_t + 20.0)

    # 5. Fourth event blocked by hourly cap of 3
    assert limiter.can_send("type_d", now=base_t + 70.0) is False

    # 6. After 1 hour (3601s), history rolls off, allowing sends again
    assert limiter.can_send("type_a", now=base_t + 3601.0) is True


# ==========================================
# 3. Long Task Alerts
# ==========================================
def test_notify_long_task(monkeypatch):
    fake = FakeTelegram()
    notif = AlertNotifier(bot_bridge=fake)

    # Mock config to ensure alerts are enabled and telegram user is present
    monkeypatch.setattr("notifier.load_config", lambda: {
        "telegram_allowed_user_id": "6352973948",
        "alerts": {"enabled": True, "long_task_seconds": 10, "quiet_hours": "23:30-07:00"}
    })

    # Mock quiet hours to return False (daytime)
    monkeypatch.setattr(QuietHoursManager, "is_in_quiet_hours", lambda w, ct=None: False)

    # Task under 10s -> No alert
    res1 = notif.notify_long_task("Quick Search", duration_sec=4.2)
    assert res1 is False
    assert len(fake.sent_messages) == 0

    # Task over 10s -> Alert sent!
    res2 = notif.notify_long_task("Antigravity Codebase Build", duration_sec=14.5)
    assert res2 is True
    assert len(fake.sent_messages) == 1
    assert "Task Complete" in fake.sent_messages[0]["text"]
    assert "14.5s" in fake.sent_messages[0]["text"]


# ==========================================
# 4. Download Monitor Tests (3-Tick Size Stabilization)
# ==========================================
def test_download_monitor_three_tick_stabilization(monkeypatch):
    fake = FakeTelegram()
    notif = AlertNotifier(bot_bridge=fake)
    monkeypatch.setattr("notifier.load_config", lambda: {
        "telegram_allowed_user_id": "6352973948",
        "alerts": {"enabled": True, "long_task_seconds": 10, "quiet_hours": "23:30-07:00"}
    })
    monkeypatch.setattr(QuietHoursManager, "is_in_quiet_hours", lambda w, ct=None: False)

    with tempfile.TemporaryDirectory() as tmp_dl:
        monkeypatch.setattr(notif, "_get_downloads_dir", lambda: tmp_dl)

        target_file = os.path.join(tmp_dl, "dataset.zip")
        with open(target_file, "w") as f:
            f.write("partial 1")

        # Tick 1: seen size 9
        notif._check_downloads()
        assert len(fake.sent_messages) == 0

        # File grows
        with open(target_file, "w") as f:
            f.write("partial 2 - bigger content")

        # Tick 2: size changed
        notif._check_downloads()
        assert len(fake.sent_messages) == 0

        # Tick 3: size stable (1st stable count)
        notif._check_downloads()
        assert len(fake.sent_messages) == 0

        # Tick 4: size stable (3rd consecutive tick of identical size 27 -> Emits!)
        notif._check_downloads()
        assert len(fake.sent_messages) == 1
        assert "Download Complete" in fake.sent_messages[0]["text"]
        assert "dataset.zip" in fake.sent_messages[0]["text"]

        # Tick 5: should not re-alert on already seen download
        notif._check_downloads()
        assert len(fake.sent_messages) == 1


def test_download_monitor_ignores_temp_extensions(monkeypatch):
    fake = FakeTelegram()
    notif = AlertNotifier(bot_bridge=fake)
    monkeypatch.setattr(QuietHoursManager, "is_in_quiet_hours", lambda w, ct=None: False)

    with tempfile.TemporaryDirectory() as tmp_dl:
        monkeypatch.setattr(notif, "_get_downloads_dir", lambda: tmp_dl)

        cr_file = os.path.join(tmp_dl, "movie.mp4.crdownload")
        part_file = os.path.join(tmp_dl, "archive.7z.part")
        with open(cr_file, "w") as f:
            f.write("data")
        with open(part_file, "w") as f:
            f.write("data")

        for _ in range(5):
            notif._check_downloads()

        assert len(fake.sent_messages) == 0


# ==========================================
# 5. Clipboard Sync & Secret Filter Tests
# ==========================================
def test_secret_detection():
    # SSH / PEM Private Key
    assert looks_like_secret("-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA0...") is True

    # GitHub Token
    assert looks_like_secret("ghp_ABC1234567890123456789012345678901234") is True

    # Google API Key
    assert looks_like_secret("AIzaSyB1234567890abcdefghijklmnopqrstuv") is True

    # High entropy password without spaces
    high_entropy_pass = "k9#Jz!92LmQx$8wPq2"
    assert looks_like_secret(high_entropy_pass) is True

    # Normal code snippet (NOT secret)
    normal_text = "def calculate_total(price, tax):\n    return price * (1 + tax)"
    assert looks_like_secret(normal_text) is False

    # Normal prose (NOT secret)
    normal_prose = "Here is the summary of yesterday's architecture meeting, Sir."
    assert looks_like_secret(normal_prose) is False


def test_set_clip_approval_flow():
    approval_manager.cancel_all()
    fake = FakeTelegram()
    clip_mgr = ClipboardSyncManager(bot_bridge=fake)

    replies = []
    clip_mgr.request_set_clip("123", "123", "New text from Telegram", on_reply=lambda t: replies.append(t))

    assert approval_manager.has_pending_approval() is True
    token = [k for k, v in approval_manager._approvals.items() if v.status == "pending"][0]

    # Approve Tier 1
    c_ok, _ = approval_manager.handle_callback(f"ap:{token}:y", "123", allowed_user_id="123")
    assert c_ok is True

    # Wait up to 1s for background thread to update clipboard
    for _ in range(20):
        ok, val = clip_mgr.get_clipboard_text()
        if ok and val == "New text from Telegram":
            break
        time.sleep(0.05)

    ok, val = clip_mgr.get_clipboard_text()
    assert ok is True
    assert val == "New text from Telegram"
