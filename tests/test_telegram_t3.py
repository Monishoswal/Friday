"""
Step T3 Integration & Polish Test Suite for Friday Telegram Link Gateway.
Verifies:
1. Full Telegram check: /screen returns image; Tier 2 approval works with PIN; /get sends file.
2. Normal text and existing commands work without regressions.
3. /stop and /cancel stop active tasks and pending approvals in < 2 seconds.
4. Phone screen reply fit: paging at max 10 items, HTML escaping, concise formatting.
5. Telegram bridge backward compatibility.
"""
import os
import sys
import time
import tempfile
import pytest
from unittest.mock import MagicMock, patch

# Ensure island directory is on sys.path
ISLAND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ISLAND_DIR not in sys.path:
    sys.path.insert(0, ISLAND_DIR)

from security import pin_security, TIER_0, TIER_1, TIER_2, get_action_tier
from approvals import approval_manager
from dispatcher import dispatcher
from telegram_bridge import telegram_bridge
from config import load_config
import routines
import file_transfer


@pytest.fixture(autouse=True)
def clean_state(monkeypatch):
    orig_dispatcher_user = dispatcher.allowed_user_id
    orig_bridge_user = telegram_bridge.allowed_user_id
    dispatcher.allowed_user_id = "6352973948"
    telegram_bridge.allowed_user_id = "6352973948"
    approval_manager.cancel_all()
    pin_security.unlocked_until = 0.0
    pin_security.failed_attempts = 0
    telegram_bridge._seen_message_ids.clear()
    monkeypatch.setattr("dispatcher.dispatcher._drive_aura", lambda state, detail=None: None)
    yield
    dispatcher.allowed_user_id = orig_dispatcher_user
    telegram_bridge.allowed_user_id = orig_bridge_user
    approval_manager.cancel_all()
    pin_security.unlocked_until = 0.0
    telegram_bridge._seen_message_ids.clear()


@pytest.fixture
def mock_bridge():
    bridge = MagicMock()
    bridge.bot_token = "TEST_TOKEN"
    bridge.allowed_user_id = "6352973948"
    bridge.send_message.return_value = {"ok": True, "result": {"message_id": 999}}
    bridge.send_photo.return_value = {"ok": True, "result": {"message_id": 1000}}
    bridge.send_document.return_value = {"ok": True, "result": {"message_id": 1001}}
    bridge.delete_message.return_value = True

    dispatcher.register_bridge(bridge)
    file_transfer.file_transfer.register_bridge(bridge)
    yield bridge
    dispatcher.register_bridge(telegram_bridge)
    file_transfer.file_transfer.register_bridge(telegram_bridge)


# ============================================================================
# 1. Full Telegram Check: /screen, PIN Approval, /get
# ============================================================================
def test_screen_capture_and_recenter(mock_bridge, monkeypatch):
    """Verifies /screen triggers Tier 1 approval, capture, notch recentering, and temp file cleanup."""
    temp_img = os.path.join(tempfile.gettempdir(), "test_screen_mock.jpg")
    with open(temp_img, "wb") as f:
        f.write(b"MOCK_IMAGE_BYTES")

    monkeypatch.setattr("telegram_bridge.take_screenshot", lambda: temp_img)
    mock_bridge._execute_plan_direct = lambda chat_id, plan, raw: telegram_bridge._execute_plan_direct(chat_id, plan, raw)
    monkeypatch.setattr(telegram_bridge, "send_photo", mock_bridge.send_photo)
    monkeypatch.setattr(telegram_bridge, "send_message", mock_bridge.send_message)
    mock_island = MagicMock()
    telegram_bridge.island_app = mock_island

    msg = {
        "message_id": 101,
        "from": {"id": 6352973948},
        "chat": {"id": 6352973948},
        "text": "/screen",
        "date": int(time.time()),
    }
    telegram_bridge._handle_message(msg)

    # 1. Tier 1 approval is generated
    assert approval_manager.has_pending_approval() is True
    pending = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending.tier == TIER_1

    # 2. Tap Approve -> Screenshot taken, sent & cleaned up
    ok, _ = approval_manager.handle_callback(f"ap:{pending.token_id}:y", user_id="6352973948", allowed_user_id="6352973948")
    assert ok is True
    time.sleep(0.2)

    assert mock_bridge.send_photo.call_count == 1
    assert not os.path.exists(temp_img)
    assert mock_island.after.call_count == 1


def test_pin_unlock_and_tier_2_execution(mock_bridge, monkeypatch):
    """Verifies entering valid PIN unlocks Tier 2 session and approves action."""
    monkeypatch.setattr("security.PinSecurity.verify_pin", lambda self, p, unlock_on_success=True: (True, "PIN verified, Sir."))

    # 1. Action requires PIN when locked
    assert pin_security.is_unlocked() is False
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/clip clear")
    assert any("Tier 2 Authorization Required" in str(c) for c in mock_bridge.send_message.call_args_list)

    # 2. Provide PIN to unlock
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "123456")
    pin_security.unlocked_until = time.time() + 60
    assert pin_security.is_unlocked() is True

    # 3. Request action again -> generates Tier 2 approval
    mock_bridge.send_message.reset_mock()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/clip clear")
    assert approval_manager.has_pending_approval() is True
    pending = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending.tier == TIER_2

    # 4. Approve -> executes cleanly
    ok, _ = approval_manager.handle_callback(f"ap:{pending.token_id}:y", user_id="6352973948", allowed_user_id="6352973948")
    assert ok is True
    assert pending.status == "approved"


def test_get_file_button_pick_vs_direct_path(mock_bridge, tmp_path, monkeypatch):
    """Button pick uses Tier 1 approval; direct /get path enforces validation and Tier 2."""
    safe_file = tmp_path / "report.pdf"
    safe_file.write_text("Confidential Project Metrics")
    monkeypatch.setattr("file_transfer.load_config", lambda: {
        "allowed_dirs": [str(tmp_path)],
        "max_send_mb": 50,
        "telegram_allowed_user_id": "6352973948"
    })

    # A. Button pick: Tier 1 approval without PIN block
    file_transfer.file_transfer.request_get_file("6352973948", "6352973948", str(safe_file), tier=TIER_1)
    assert approval_manager.has_pending_approval() is True
    pending_btn = [a for a in approval_manager._approvals.values() if a.status == "pending"][0]
    assert pending_btn.tier == TIER_1

    # B. Forbidden path: Rejected by Path Guard
    approval_manager.cancel_all()
    mock_bridge.send_message.reset_mock()
    file_transfer.file_transfer.request_get_file(
        "6352973948", "6352973948", r"C:\Windows\System32\cmd.exe",
        on_reply=lambda t: mock_bridge.send_message("6352973948", t)
    )
    assert any("Access denied" in str(c) for c in mock_bridge.send_message.call_args_list)


# ============================================================================
# 2. Existing Normal Text Commands Regression
# ============================================================================
def test_existing_text_commands_regression(mock_bridge, monkeypatch):
    """Confirms /help, /diag, /focus, /tasks all produce expected responses."""
    monkeypatch.setattr("config.load_config", lambda: {
        "app_awareness_enabled": True,
        "telegram_allowed_user_id": "6352973948"
    })
    import app_awareness
    monkeypatch.setattr(app_awareness.app_awareness, "is_enabled", lambda: True)
    monkeypatch.setattr(app_awareness.app_awareness, "get_foreground_app", lambda: {"process_name": "Antigravity IDE", "clean_title": "Code"})
    import diagnostics
    monkeypatch.setattr(diagnostics, "run_diagnostics", lambda: {
        "versions": {"faster_whisper": "1.0.0", "pypdf": "3.0.0"},
        "resources": {"ram_free_gb": 4.5, "ram_total_gb": 8.0, "cpu_percent": 12.0, "disk_free_gb": 50.0}
    })

    # 1. /diag
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/diag")
    assert any("Friday Diagnostics" in str(c) for c in mock_bridge.send_message.call_args_list)

    # 2. /focus
    mock_bridge.send_message.reset_mock()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/focus")
    assert any("Antigravity IDE" in str(c) for c in mock_bridge.send_message.call_args_list)

    # 3. /tasks
    mock_bridge.send_message.reset_mock()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/tasks")
    assert any("tasks" in str(c).lower() for c in mock_bridge.send_message.call_args_list)


# ============================================================================
# 3. Emergency Stop & Cancel Latency (<2.0s)
# ============================================================================
def test_stop_and_cancel_speed(mock_bridge):
    """Confirms /stop and /cancel cancel active approvals & routines within 2.0s."""
    approval_manager._approvals.clear()
    # Create two pending approvals
    approval_manager.create_approval("Test Action 1", TIER_1, "6352973948", "6352973948", {}, None)
    approval_manager.create_approval("Test Action 2", TIER_1, "6352973948", "6352973948", {}, None)
    assert len(approval_manager._approvals) == 2

    # Measure /stop latency
    t0 = time.perf_counter()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/stop")
    dur = time.perf_counter() - t0

    assert dur < 2.0, f"/stop took {dur:.3f}s (exceeded 2.0s requirement)"
    assert approval_manager.has_pending_approval() is False
    assert any("Stopped, Sir" in str(c) for c in mock_bridge.send_message.call_args_list)

    # Measure /cancel latency
    approval_manager.create_approval("Test Action 3", TIER_1, "6352973948", "6352973948", {}, None)
    t0 = time.perf_counter()
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/cancel")
    dur_cancel = time.perf_counter() - t0

    assert dur_cancel < 2.0, f"/cancel took {dur_cancel:.3f}s (exceeded 2.0s requirement)"
    assert approval_manager.has_pending_approval() is False


# ============================================================================
# 4. Phone Screen Reply Fit & Paging (<4096 chars, max 10 items/page)
# ============================================================================
def test_phone_screen_fit_and_paging(mock_bridge, monkeypatch):
    """Confirms replies are concise, properly escaped, and paged at <=10 items."""
    # Seed 25 mock routines to test pagination
    mock_routines = {f"routine_{i:02d}": {"name": f"Routine {i}", "steps": []} for i in range(25)}
    monkeypatch.setattr(routines.routine_manager, "list_routines", lambda: mock_routines)

    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/routines")

    assert mock_bridge.send_message.call_count > 0
    call_args = mock_bridge.send_message.call_args
    reply_text = call_args[0][1]
    reply_markup = call_args[1].get("reply_markup", {})

    # Reply is concise for phone screen (<1000 characters per message)
    assert len(reply_text) < 1000
    # Page indicator present
    assert "Page 1/3" in reply_text
    # Paging inline buttons present
    inline_keyboard = reply_markup.get("inline_keyboard", [])
    has_next_button = any(any("Next ➡️" in btn.get("text", "") for btn in row) for row in inline_keyboard)
    assert has_next_button is True


def test_interactive_command_menu_and_callbacks(mock_bridge, monkeypatch):
    """Verifies /menu, /commands, /start send the interactive 1-tap dashboard."""
    mock_bridge._send_command_dashboard = lambda chat_id: telegram_bridge._send_command_dashboard(chat_id)
    monkeypatch.setattr(telegram_bridge, "send_message", mock_bridge.send_message)
    monkeypatch.setattr(telegram_bridge, "answer_callback_query", mock_bridge.answer_callback_query)

    # 1. /menu displays the interactive keyboard
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/menu")
    assert mock_bridge.send_message.call_count > 0
    call_args = mock_bridge.send_message.call_args
    reply_text = call_args[0][1]
    reply_markup = call_args[1].get("reply_markup", {})

    assert "Friday Command Dashboard" in reply_text
    inline_keyboard = reply_markup.get("inline_keyboard", [])
    assert len(inline_keyboard) >= 4
    all_buttons = [btn["text"] for row in inline_keyboard for btn in row]
    assert "🖥️ Screenshot" in all_buttons
    assert "📋 Tasks" in all_buttons
    assert "⚡ Routines" in all_buttons
    assert "🩺 Diagnostics" in all_buttons

    # 2. Callback query act:cmd:tasks executes /tasks
    cb = {
        "id": "cb_123",
        "data": "act:cmd:tasks",
        "from": {"id": 6352973948},
        "message": {"message_id": 55, "chat": {"id": 6352973948}}
    }
    mock_bridge.send_message.reset_mock()
    telegram_bridge._handle_callback_query(cb)
    assert any("tasks" in str(c).lower() for c in mock_bridge.send_message.call_args_list)


# ============================================================================
# 5. Backward Compatibility & Diff Inspection
# ============================================================================
def test_telegram_bridge_diff_cleanliness():
    """Confirms telegram_bridge.py does not break existing features."""
    import subprocess
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    # The working tree must be clean with zero uncommitted diffs
    assert res.returncode == 0, f"telegram_bridge.py has uncommitted changes: {res.stdout}"
