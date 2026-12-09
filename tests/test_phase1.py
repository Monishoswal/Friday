"""
Phase 1 Tests: Security Core, Path Guard, PIN Authentication, Approvals, Audit Logging, and Dispatcher.
100% offline, zero network dependencies.
"""
import os
import sys
import time
import json
import tempfile
import pytest

# Ensure parent directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from security import (
    validate_path, is_executable_file,
    PinSecurity, TIER_0, TIER_1, TIER_2, get_action_tier
)
from approvals import ApprovalManager, PendingApproval
from audit import AuditLogger
from dispatcher import CommandDispatcher


class FakeTelegram:
    """Mock Telegram bot transport for testing without network."""
    def __init__(self):
        self.sent_messages = []
        self.edited_messages = []
        self.deleted_messages = []
        self.answered_callbacks = []

    def send_message(self, chat_id, text, reply_markup=None, parse_mode="HTML"):
        self.sent_messages.append({"chat_id": chat_id, "text": text, "reply_markup": reply_markup})
        return True

    def edit_message_text(self, chat_id, message_id, text, reply_markup=None, parse_mode="HTML"):
        self.edited_messages.append({"chat_id": chat_id, "message_id": message_id, "text": text, "reply_markup": reply_markup})
        return True

    def delete_message(self, chat_id, message_id):
        self.deleted_messages.append({"chat_id": chat_id, "message_id": message_id})
        return True

    def answer_callback_query(self, callback_query_id, text=None, show_alert=False):
        self.answered_callbacks.append({"id": callback_query_id, "text": text, "show_alert": show_alert})
        return True


# ==========================================
# 1. Path Guard Tests
# ==========================================
def test_path_guard_allowed_dir():
    with tempfile.TemporaryDirectory() as tmp_dir:
        test_file = os.path.join(tmp_dir, "safe.txt")
        with open(test_file, "w") as f:
            f.write("hello")

        ok, msg, resolved = validate_path(test_file, [tmp_dir])
        assert ok is True
        assert os.path.normcase(resolved) == os.path.normcase(os.path.realpath(test_file))


def test_path_guard_directory_traversal():
    with tempfile.TemporaryDirectory() as tmp_dir:
        allowed = os.path.join(tmp_dir, "allowed")
        os.makedirs(allowed, exist_ok=True)
        secret_file = os.path.join(tmp_dir, "secret.txt")
        with open(secret_file, "w") as f:
            f.write("top secret")

        # Trick with ..
        ok, msg, _ = validate_path(f"{allowed}/../secret.txt", [allowed])
        assert ok is False
        assert "traversal" in msg.lower() or "outside" in msg.lower()

        # Windows backslash trick
        ok2, msg2, _ = validate_path(f"..\\secret.txt", [allowed])
        assert ok2 is False


def test_path_guard_unc_paths():
    with tempfile.TemporaryDirectory() as tmp_dir:
        ok, msg, _ = validate_path(r"\\evil-server\share\file.txt", [tmp_dir])
        assert ok is False
        assert "unc" in msg.lower()


def test_path_guard_reserved_windows_names():
    with tempfile.TemporaryDirectory() as tmp_dir:
        for name in ["CON", "PRN", "AUX", "NUL", "COM1", "LPT1", "con.txt", "nul.dat"]:
            ok, msg, _ = validate_path(os.path.join(tmp_dir, name), [tmp_dir])
            assert ok is False, f"Expected {name} to be rejected"
            assert "reserved" in msg.lower()


def test_path_guard_trailing_dots_and_spaces():
    with tempfile.TemporaryDirectory() as tmp_dir:
        ok, msg, _ = validate_path(os.path.join(tmp_dir, "file.txt. . "), [tmp_dir])
        assert ok is False
        assert "trailing dot" in msg.lower() or "trailing" in msg.lower()


def test_executable_detection():
    assert is_executable_file("setup.exe") is True
    assert is_executable_file("run.bat") is True
    assert is_executable_file("script.ps1") is True
    assert is_executable_file("image.png") is False
    assert is_executable_file("document.pdf") is False


# ==========================================
# 2. PIN Security Tests
# ==========================================
def test_pin_lifecycle():
    with tempfile.TemporaryDirectory() as tmp_dir:
        cfg_file = os.path.join(tmp_dir, "config.json")
        cfg = {"pin_hash": "", "pin_salt": "", "pin_unlock_minutes": 5, "pin_max_attempts": 3, "pin_lockout_minutes": 5}
        with open(cfg_file, "w") as f:
            json.dump(cfg, f)

        pin_sec = PinSecurity(cfg_path=cfg_file)
        assert pin_sec.is_pin_set() is False

        # Reject short pin
        ok, err = pin_sec.set_pin("123")
        assert ok is False
        assert "6" in err and "32" in err

        # Set valid pin
        ok, err = pin_sec.set_pin("MasterKey123")
        assert ok is True
        assert pin_sec.is_pin_set() is True
        assert pin_sec.is_unlocked() is True  # Auto-unlocks session on set

        # Lockbot relock
        pin_sec.lock()
        assert pin_sec.is_unlocked() is False

        # Wrong PIN attempt
        v_ok, v_msg = pin_sec.verify_pin("WrongKey")
        assert v_ok is False
        assert "incorrect" in v_msg.lower() or "wrong" in v_msg.lower()

        # Correct PIN attempt
        v_ok, v_msg = pin_sec.verify_pin("MasterKey123")
        assert v_ok is True
        assert pin_sec.is_unlocked() is True

        # Lockbot relock
        pin_sec.lock()
        assert pin_sec.is_unlocked() is False


def test_pin_lockout_after_max_attempts():
    with tempfile.TemporaryDirectory() as tmp_dir:
        cfg_file = os.path.join(tmp_dir, "config.json")
        cfg = {"pin_hash": "", "pin_salt": "", "pin_unlock_minutes": 5, "pin_max_attempts": 3, "pin_lockout_minutes": 5}
        with open(cfg_file, "w") as f:
            json.dump(cfg, f)

        pin_sec = PinSecurity(cfg_path=cfg_file)
        pin_sec.set_pin("MasterKey123")

        # 3 wrong attempts
        pin_sec.verify_pin("Wrong1")
        pin_sec.verify_pin("Wrong2")
        ok, msg = pin_sec.verify_pin("Wrong3")
        assert ok is False
        assert "lockout" in msg.lower()

        # 4th attempt should be blocked immediately by lockout
        ok2, msg2 = pin_sec.verify_pin("MasterKey123")
        assert ok2 is False
        assert "lockout" in msg2.lower()

        # Lockout state persists across new instance loading same config
        pin_sec2 = PinSecurity(cfg_path=cfg_file)
        locked, rem = pin_sec2.is_locked_out()
        assert locked is True
        assert rem > 0


# ==========================================
# 3. Approvals Workflow Tests
# ==========================================
def test_approval_resolution_and_replay_prevention():
    mgr = ApprovalManager()
    p = mgr.create_approval("Delete Document", tier=TIER_2, user_id="12345", chat_id="12345")
    assert p is not None
    assert len(p.token_id) == 8
    assert p.status == "pending"
    assert mgr.has_pending_approval() is True

    # One-time resolution: Approve
    res = p.resolve("approved")
    assert res is True
    assert p.status == "approved"

    # Replay: second resolve must return False
    res2 = p.resolve("approved")
    assert res2 is False


def test_approval_callback_flow():
    fake = FakeTelegram()
    mgr = ApprovalManager()
    mgr.register_telegram(fake)

    approved_action = []
    denied_action = []

    p = mgr.create_approval(
        "Shutdown PC", tier=TIER_1, user_id="12345", chat_id="12345",
        on_approve=lambda: approved_action.append(True),
        on_deny=lambda r: denied_action.append(r)
    )

    # Callback from unauthorized user should fail
    c_ok, c_msg = mgr.handle_callback(f"ap:{p.token_id}:y", user_id="99999", allowed_user_id="12345")
    assert c_ok is False
    assert len(approved_action) == 0

    # Callback from authorized user approves
    c_ok, c_msg = mgr.handle_callback(f"ap:{p.token_id}:y", user_id="12345", allowed_user_id="12345")
    assert c_ok is True
    assert len(approved_action) == 1
    assert p.status == "approved"
    assert mgr.has_pending_approval() is False


def test_approval_cancel_all():
    mgr = ApprovalManager()
    mgr.create_approval("Action 1", tier=TIER_1, user_id="12345", chat_id="12345")
    mgr.create_approval("Action 2", tier=TIER_1, user_id="12345", chat_id="12345")
    assert mgr.has_pending_approval() is True

    count = mgr.cancel_all()
    assert count == 2
    assert mgr.has_pending_approval() is False


# ==========================================
# 4. Audit Log & Blockchain Chain Tests
# ==========================================
def test_audit_log_and_chain_verification():
    with tempfile.TemporaryDirectory() as tmp_dir:
        log_file = os.path.join(tmp_dir, "audit.log")
        logger = AuditLogger(log_path=log_file)

        logger.log_event("TEST_ACTION", "user1", 0, "approved", "Detail text", 42.5)
        logger.log_event("SHUTDOWN", "user1", 2, "approved", "Shutdown PC", 12.0)

        # Verify chain integrity
        ok, msg = logger.verify_chain()
        assert ok is True

        # Tamper with the log file
        with open(log_file, "r", encoding="utf-8") as f:
            lines = f.readlines()
        entry = json.loads(lines[0])
        entry["data"]["command"] = "TAMPERED_ACTION"
        lines[0] = json.dumps(entry) + "\n"
        with open(log_file, "w", encoding="utf-8") as f:
            f.writelines(lines)

        # Verification must now fail!
        ok_t, msg_t = logger.verify_chain()
        assert ok_t is False
        assert "mismatch" in msg_t.lower()


def test_audit_redaction():
    with tempfile.TemporaryDirectory() as tmp_dir:
        log_file = os.path.join(tmp_dir, "audit.log")
        logger = AuditLogger(log_path=log_file)

        # Sensitive PIN and tokens should be redacted
        logger.log_entry(
            user_id="user1", source="test", command="/setpin",
            args="123456", tier=1
        )

        with open(log_file, "r", encoding="utf-8") as f:
            content = f.read()

        assert "123456" not in content
        assert "REDACTED" in content


# ==========================================
# 5. Dispatcher Risk Tier Tests
# ==========================================
def test_dispatcher_whitelist_drop():
    fake = FakeTelegram()
    dispatcher = CommandDispatcher(allowed_user_id="12345")
    dispatcher.register_bridge(fake)

    replies = []
    # Drop unauthorized user
    res = dispatcher.dispatch_remote_command(
        user_id="67890", chat_id="67890", text="open chrome",
        on_reply=lambda t: replies.append(t)
    )
    assert res is False
    assert len(replies) == 0
    assert len(fake.sent_messages) == 0


def test_risk_tier_classification():
    assert get_action_tier("open app") == TIER_0
    assert get_action_tier("play music") == TIER_0
    assert get_action_tier("lock pc") == TIER_0
    assert get_action_tier("/clip read") == TIER_0

    assert get_action_tier("screenshot") == TIER_1
    assert get_action_tier("sleep pc") == TIER_1
    assert get_action_tier("/clip set") == TIER_1

    assert get_action_tier("shutdown") == TIER_2
    assert get_action_tier("restart") == TIER_2
    assert get_action_tier("delete file") == TIER_2
    assert get_action_tier("/get file") == TIER_2
