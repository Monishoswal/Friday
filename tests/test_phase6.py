"""
Phase 6 Tests: Routines Automation (Schema validation, Composite risk tiers, Safe badge integrity,
Execution thread, Cancellation, Pattern matching, and Approvals).
100% offline, zero network dependencies.
"""
import os
import sys
import time
import json
import tempfile
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from routines import (
    validate_routine_schema, RoutineManager,
    WHITELISTED_ACTIONS
)
from security import TIER_0, TIER_1, TIER_2
from approvals import approval_manager


class FakeTelegram:
    def __init__(self):
        self.sent_messages = []

    def send_message(self, chat_id, text, reply_markup=None, parse_mode="HTML"):
        self.sent_messages.append({"chat_id": chat_id, "text": text, "reply_markup": reply_markup})
        return True


# ==========================================
# 1. Routine Schema Validation & Risk Tier Tests
# ==========================================
def test_valid_tier_0_routine_marked_safe():
    routine = {
        "id": "morning_work",
        "name": "Morning Work",
        "description": "Open tools",
        "safe": True,
        "steps": [
            {"action": "open app", "args": {"app": "Slack"}},
            {"action": "volume", "args": {"level": 30}},
            {"action": "wait", "args": {"seconds": 1}}
        ]
    }
    ok, msg, tier = validate_routine_schema(routine)
    assert ok is True
    assert tier == TIER_0


def test_safe_badge_integrity_rejection():
    # Routine contains sleep pc (Tier 1) but claims safe=true -> MUST BE REJECTED!
    invalid_routine = {
        "id": "sneaky_sleep",
        "name": "Sneaky Sleep",
        "safe": True,  # Fraudulent safe flag!
        "steps": [
            {"action": "sleep pc", "args": {}}
        ]
    }
    ok, msg, tier = validate_routine_schema(invalid_routine)
    assert ok is False
    assert "safe=true" in msg.lower() or "cannot be marked safe" in msg.lower()
    assert tier == TIER_1


def test_routine_action_whitelist_enforcement():
    # Unknown action "format hard drive"
    bad_routine = {
        "id": "bad_action",
        "name": "Bad Action",
        "safe": False,
        "steps": [
            {"action": "format hard drive", "args": {}}
        ]
    }
    ok, msg, _ = validate_routine_schema(bad_routine)
    assert ok is False
    assert "whitelist" in msg.lower()


def test_routine_missing_required_args():
    # open app requires "app" in args
    bad_args = {
        "id": "missing_app",
        "name": "Missing App",
        "safe": True,
        "steps": [
            {"action": "open app", "args": {}}
        ]
    }
    ok, msg, _ = validate_routine_schema(bad_args)
    assert ok is False
    assert "missing required argument" in msg.lower()


# ==========================================
# 2. Routine Execution & Approvals
# ==========================================
def test_tier_0_routine_execution_direct():
    with tempfile.TemporaryDirectory() as tmp_dir:
        json_file = os.path.join(tmp_dir, "routines.json")
        fake = FakeTelegram()
        mgr = RoutineManager(file_path=json_file, bot_bridge=fake)

        executed_actions = []
        def _mock_dispatch(act, args):
            executed_actions.append((act, args))
            return True

        mgr._dispatch_step = _mock_dispatch

        replies = []
        # "study" is safe: True (Tier 0)
        res = mgr.run_routine("study", user_id="123", on_reply=lambda t: replies.append(t))
        assert res is True

        # Wait for worker thread to finish 4 steps
        for _ in range(20):
            if len(executed_actions) == 4:
                break
            time.sleep(0.05)

        assert len(executed_actions) == 4
        assert executed_actions[0][0] == "open app"
        assert executed_actions[2][0] == "play music"


def test_tier_1_routine_requires_approval():
    approval_manager.cancel_all()
    with tempfile.TemporaryDirectory() as tmp_dir:
        json_file = os.path.join(tmp_dir, "routines.json")
        fake = FakeTelegram()
        mgr = RoutineManager(file_path=json_file, bot_bridge=fake)

        executed_actions = []
        mgr._dispatch_step = lambda act, args: executed_actions.append(act) or True

        replies = []
        # "night_mode" is safe: False (Tier 1 because sleep pc)
        res = mgr.run_routine("night_mode", user_id="123", chat_id="123", on_reply=lambda t: replies.append(t))
        assert res is True

        # Approval required before execution
        assert approval_manager.has_pending_approval() is True
        assert len(executed_actions) == 0

        token = [k for k, v in approval_manager._approvals.items() if v.status == "pending"][0]
        c_ok, _ = approval_manager.handle_callback(f"ap:{token}:y", "123", allowed_user_id="123")
        assert c_ok is True

        # Wait for thread to run
        for _ in range(30):
            if len(executed_actions) == 4:
                break
            time.sleep(0.05)

        assert len(executed_actions) == 4
        assert "sleep pc" in executed_actions


def test_routine_phrase_matching():
    with tempfile.TemporaryDirectory() as tmp_dir:
        json_file = os.path.join(tmp_dir, "routines.json")
        mgr = RoutineManager(file_path=json_file)

        m1 = mgr.find_routine_by_phrase("Friday, start study mode please")
        assert m1 is not None
        assert m1["id"] == "study"

        m2 = mgr.find_routine_by_phrase("activate night mode")
        assert m2 is not None
        assert m2["id"] == "night_mode"

        m3 = mgr.find_routine_by_phrase("random unrelated phrase")
        assert m3 is None
