"""
Unit tests for Telegram Link Step T2 - Actions with Approval.
Commands tested:
1. /do <name> (palette execution, adopting target tier, single vs ambiguous choice buttons)
2. /run <routine> (routine execution, composite tier, Tier 2 PIN gate enforcement)
3. /get <button> (button pick from search results, Tier 1 inline approval without PIN)
4. /clip family (/clip, /clip search, /clip copy, /clip pin, /clip delete [Tier 1], /clip clear [Tier 2])
5. /memory & /memory forget <n> (Tier 1 approval, numbered facts display & deletion)
"""
import os
import time
import html
import pytest
from unittest.mock import MagicMock, patch

from security import get_action_tier, pin_security, TIER_0, TIER_1, TIER_2
from approvals import approval_manager
from dispatcher import dispatcher
from telegram_bridge import telegram_bridge
from clipboard_manager import clipboard_manager
from conversation_memory import conversation_memory
from routines import routine_manager
from file_transfer import file_transfer


@pytest.fixture(autouse=True)
def setup_environment(monkeypatch):
    dispatcher.allowed_user_id = "6352973948"
    mock_bridge = MagicMock()
    dispatcher.register_bridge(mock_bridge)
    approval_manager.register_telegram(mock_bridge)
    approval_manager.cancel_all()
    pin_security.lock_session()
    monkeypatch.setattr(dispatcher, "_drive_aura", lambda state, text="": None)

    with patch.object(telegram_bridge, "send_message", mock_bridge.send_message):
        yield mock_bridge

    approval_manager.cancel_all()


# ============================================================================
# 1. Action Risk Tier Verification for Step T2
# ============================================================================
def test_t2_command_tiers():
    """Verify exact Risk Tiers assigned to all T2 commands in security.py."""
    # /clip family
    assert get_action_tier("/clip") == TIER_1
    assert get_action_tier("/clip search test") == TIER_1
    assert get_action_tier("/clip copy 1") == TIER_1
    assert get_action_tier("/clip pin 1") == TIER_1
    assert get_action_tier("/clip delete 1") == TIER_1
    assert get_action_tier("/clip clear") == TIER_2

    # /memory family
    assert get_action_tier("/memory") == TIER_1
    assert get_action_tier("/memory forget 1") == TIER_1

    # /get button pick vs direct
    assert get_action_tier("pick_file") == TIER_1
    assert get_action_tier("/get") == TIER_2

    # /do adopts tier of target action
    assert get_action_tier("/do", {"command": "open spotify"}) == TIER_0
    assert get_action_tier("/do", {"command": "screenshot"}) == TIER_1
    assert get_action_tier("/do", {"command": "shutdown pc"}) == TIER_2

    # /run adopts highest tier of any step in routine
    assert get_action_tier("/run", {"steps": [{"action": "play music"}]}) == TIER_0
    assert get_action_tier("/run", {"steps": [{"action": "screenshot"}]}) == TIER_1
    assert get_action_tier("/run", {"steps": [{"action": "open app"}, {"action": "shutdown"}]}) == TIER_2


# ============================================================================
# 2. /do <name> Palette Lookup & Ambiguous Buttons Flow
# ============================================================================
def test_do_command_usage_and_not_found(setup_environment):
    mock_bridge = setup_environment

    # Empty /do -> shows usage
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/do")
    assert any("Usage: <code>/do &lt;command name&gt;</code>" in str(c) for c in mock_bridge.send_message.call_args_list)

    # Not found in palette
    mock_bridge.send_message.reset_mock()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/do non_existent_palette_command_xyz")
    assert any("No command matching" in str(c) for c in mock_bridge.send_message.call_args_list)


def test_do_command_exact_and_ambiguous(setup_environment, monkeypatch):
    mock_bridge = setup_environment

    # Exact or unambiguous match: "lock workstation" -> executes directly via dispatcher
    dispatched = []
    orig_dispatch = dispatcher.dispatch_remote_command

    def mock_dispatch(user_id, chat_id, text, source="telegram", on_reply=None, message_id=None):
        dispatched.append(text)
        return orig_dispatch(user_id, chat_id, text, source=source, on_reply=on_reply, message_id=message_id)

    monkeypatch.setattr(dispatcher, "dispatch_remote_command", mock_dispatch)

    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/do lock workstation")
    assert "lock pc" in dispatched

    # Ambiguous match: "timer" matches multiple timer commands -> shows up to 5 choice buttons
    mock_bridge.send_message.reset_mock()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/do timer")
    assert mock_bridge.send_message.call_count > 0
    call_args = mock_bridge.send_message.call_args
    assert "Ambiguous command" in call_args[0][1]
    reply_markup = call_args[1].get("reply_markup") or {}
    buttons = reply_markup.get("inline_keyboard", [])
    assert len(buttons) > 1
    assert buttons[0][0]["callback_data"].startswith("act:do_cmd:")


# ============================================================================
# 3. /run <routine> Risk Tiers & PIN Enforcement
# ============================================================================
def test_run_routine_tier_2_pin_enforcement(setup_environment):
    mock_bridge = setup_environment

    # Create a routine containing a Tier 2 step ("shutdown")
    tier2_routine = {
        "id": "test_t2_routine",
        "name": "Test Tier 2 Routine",
        "safe": False,
        "steps": [
            {"action": "open app", "args": {"app": "notepad"}},
            {"action": "shutdown", "args": {"delay": 60}}
        ]
    }
    routine_manager._routines["test_t2_routine"] = tier2_routine

    # 1. When session is locked, running Tier 2 routine must be gated by PIN
    assert pin_security.is_unlocked() is False
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/run test_t2_routine")
    assert any("Tier 2 Authorization Required" in str(c) for c in mock_bridge.send_message.call_args_list)
    assert approval_manager.has_pending_approval() is False

    # 2. Unlock session with PIN -> Now creates Tier 2 approval with inline Approve/Deny
    pin_security.unlocked_until = time.time() + 300
    mock_bridge.send_message.reset_mock()

    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/run test_t2_routine")
    assert approval_manager.has_pending_approval() is True
    pending = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending.tier == TIER_2

    # Deny approval -> status becomes denied, routine does not run
    ok, _ = approval_manager.handle_callback(f"ap:{pending.token_id}:n", user_id="6352973948", allowed_user_id="6352973948")
    assert ok is True
    assert pending.status == "denied"


# ============================================================================
# 4. /get <button> (Pick from /find or /findin) Tier 1 Approval
# ============================================================================
def test_get_button_pick_tier_1_flow(setup_environment, tmp_path):
    mock_bridge = setup_environment
    test_file = tmp_path / "report.pdf"
    test_file.write_text("Confidential analysis report content")

    # Pick button callback uses Tier 1 without requiring PIN unlock
    assert pin_security.is_unlocked() is False
    file_transfer.register_bridge(mock_bridge)
    file_transfer.request_get_file(
        user_id="6352973948",
        chat_id="6352973948",
        target_query=str(test_file),
        allowed_dirs=[str(tmp_path)],
        tier=TIER_1
    )

    # Must create Tier 1 approval without PIN block
    assert approval_manager.has_pending_approval() is True
    pending = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending.tier == TIER_1

    # Approve Tier 1 -> File is transmitted
    with patch.object(mock_bridge, "send_document") as mock_send_doc:
        ok, _ = approval_manager.handle_callback(f"ap:{pending.token_id}:y", user_id="6352973948", allowed_user_id="6352973948")
        assert ok is True
        assert pending.status == "approved"
        assert mock_send_doc.call_count == 1


# ============================================================================
# 5. /clip Family (History, Search, Copy, Pin, Delete, Clear, Secret Filter)
# ============================================================================
def test_clip_disabled_reply(setup_environment, monkeypatch):
    mock_bridge = setup_environment
    from config import load_config
    monkeypatch.setattr("dispatcher.load_config", lambda: {"clipboard_history_enabled": False, "telegram_allowed_user_id": "6352973948"})

    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/clip")
    assert any("Clipboard history is off. Turn it on in Friday settings." in str(c) for c in mock_bridge.send_message.call_args_list)


def test_clip_history_and_secret_redaction(setup_environment, monkeypatch):
    mock_bridge = setup_environment
    monkeypatch.setattr("dispatcher.load_config", lambda: {"clipboard_history_enabled": True, "telegram_allowed_user_id": "6352973948"})

    # Seed history with both normal text and a sensitive token
    clipboard_manager.history_store.clear(keep_pinned=False)
    import sqlite3
    con = sqlite3.connect(clipboard_manager.history_store.db_path)
    cur = con.cursor()
    cur.execute("INSERT OR REPLACE INTO clipboard_items (id, text, tag, timestamp, is_pinned) VALUES (1, 'https://github.com/project', 'URL', 1000.0, 0)")
    cur.execute("INSERT OR REPLACE INTO clipboard_items (id, text, tag, timestamp, is_pinned) VALUES (2, 'ghp_super_secret_github_personal_token_xyz123', 'TEXT', 1001.0, 0)")
    cur.execute("INSERT OR REPLACE INTO clipboard_items (id, text, tag, timestamp, is_pinned) VALUES (3, 'Normal python snippet print(1)', 'CODE', 1002.0, 0)")
    con.commit()
    con.close()

    # /clip triggers Tier 1 approval
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/clip")
    assert approval_manager.has_pending_approval() is True
    pending = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending.tier == TIER_1

    # Approve -> Shows history, but sensitive token is strictly excluded
    mock_bridge.send_message.reset_mock()
    ok, _ = approval_manager.handle_callback(f"ap:{pending.token_id}:y", user_id="6352973948", allowed_user_id="6352973948")
    assert ok is True
    time.sleep(0.15)
    assert mock_bridge.send_message.call_count > 0
    reply_text = mock_bridge.send_message.call_args[0][1]
    assert "https://github.com/project" in reply_text
    assert "Normal python snippet" in reply_text
    assert "ghp_super_secret" not in reply_text


def test_clip_clear_tier_2_approval(setup_environment, monkeypatch):
    mock_bridge = setup_environment
    monkeypatch.setattr("dispatcher.load_config", lambda: {"clipboard_history_enabled": True, "telegram_allowed_user_id": "6352973948"})

    # Locked -> demands PIN
    assert pin_security.is_unlocked() is False
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/clip clear")
    assert any("Tier 2 Authorization Required" in str(c) for c in mock_bridge.send_message.call_args_list)

    # Unlocked -> Creates Tier 2 approval
    pin_security.unlocked_until = time.time() + 300
    mock_bridge.send_message.reset_mock()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/clip clear")

    assert approval_manager.has_pending_approval() is True
    pending = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending.tier == TIER_2

    # Approve -> Clears clipboard history
    ok, _ = approval_manager.handle_callback(f"ap:{pending.token_id}:y", user_id="6352973948", allowed_user_id="6352973948")
    assert ok is True
    assert pending.status == "approved"
    for _ in range(10):
        if any("Clipboard History Cleared" in str(c) for c in mock_bridge.send_message.call_args_list):
            break
        time.sleep(0.05)
    assert any("Clipboard History Cleared" in str(c) for c in mock_bridge.send_message.call_args_list)


# ============================================================================
# 6. /memory & /memory forget <n> Flow
# ============================================================================
def test_memory_disabled_reply(setup_environment, monkeypatch):
    mock_bridge = setup_environment
    monkeypatch.setattr(conversation_memory, "is_enabled", lambda: False)

    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/memory")
    assert any("Memory is off. Turn it on in Friday settings." in str(c) for c in mock_bridge.send_message.call_args_list)


def test_memory_show_and_forget_approval_flow(setup_environment):
    mock_bridge = setup_environment

    # Seed memories
    conversation_memory.remember_fact("favorite_color", "Dark Navy")
    conversation_memory.remember_fact("work_ide", "Antigravity")

    # 1. /memory triggers Tier 1 approval
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/memory")
    assert approval_manager.has_pending_approval() is True
    pending = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending.tier == TIER_1

    # Approve -> Displays numbered facts
    mock_bridge.send_message.reset_mock()
    ok, _ = approval_manager.handle_callback(f"ap:{pending.token_id}:y", user_id="6352973948", allowed_user_id="6352973948")
    assert ok is True
    time.sleep(0.15)
    assert mock_bridge.send_message.call_count > 0
    call_text = mock_bridge.send_message.call_args[0][1]
    assert "Friday Memory Bank" in call_text
    assert "Favorite Color" in call_text
    assert "Dark Navy" in call_text

    # 2. /memory forget 1 triggers Tier 1 approval
    approval_manager.cancel_all()
    mock_bridge.send_message.reset_mock()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/memory forget 1")
    assert approval_manager.has_pending_approval() is True
    pending_forget = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending_forget.tier == TIER_1

    # Deny approval -> Fact is NOT deleted
    ok_deny, _ = approval_manager.handle_callback(f"ap:{pending_forget.token_id}:n", user_id="6352973948", allowed_user_id="6352973948")
    assert ok_deny is True
    assert pending_forget.status == "denied"
    assert "favorite_color" in conversation_memory.facts

    # Approve -> Fact is deleted
    approval_manager.cancel_all()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/memory forget 1")
    pending_forget2 = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    ok_approve, _ = approval_manager.handle_callback(f"ap:{pending_forget2.token_id}:y", user_id="6352973948", allowed_user_id="6352973948")
    assert ok_approve is True
    time.sleep(0.15)
    assert "favorite_color" not in conversation_memory.facts
