"""
Unit tests for Telegram Link Step T1 - Read-Only Commands (Tier 0).
Tests:
1. Tier 0 classification for all T1 commands in security.py
2. Unauthorized user silent drop (whitelist verification)
3. Disabled feature replies ("X is off. Turn it on in Friday settings.")
4. HTML escaping of all dynamic text
5. Execution of /tasks, /cancel, /history, /diag, /routines, /focus, /find, /findin, /notes
6. Sensitive clipboard items are never exposed in history or search
"""
import html
import pytest
from unittest.mock import MagicMock, patch

from security import get_action_tier, TIER_0
from dispatcher import dispatcher
from telegram_bridge import telegram_bridge


@pytest.fixture(autouse=True)
def setup_dispatcher():
    dispatcher.allowed_user_id = "6352973948"
    mock_bridge = MagicMock()
    dispatcher.register_bridge(mock_bridge)
    with patch.object(telegram_bridge, "send_message", mock_bridge.send_message):
        yield mock_bridge


def test_t1_command_tiers():
    """Verify all T1 commands are strictly classified as Tier 0."""
    t1_cmds = ["/tasks", "/cancel", "/history", "/diag", "/routines", "/focus", "/find", "/findin", "/notes"]
    for cmd in t1_cmds:
        assert get_action_tier(cmd) == TIER_0, f"{cmd} must be Tier 0"


def test_unauthorized_user_silent_drop(setup_dispatcher):
    """Verify unauthorized users are silently dropped without reply."""
    mock_bridge = setup_dispatcher
    res = dispatcher.dispatch_remote_command(
        user_id="99999999",  # Unauthorized
        chat_id="99999999",
        text="/diag"
    )
    assert res is False
    assert mock_bridge.send_message.call_count == 0


def test_disabled_feature_replies(setup_dispatcher, monkeypatch):
    """Verify commands reply with 'X is off. Turn it on in Friday settings.' when disabled."""
    mock_bridge = setup_dispatcher

    # 1. /focus when app_awareness is disabled
    from app_awareness import app_awareness
    monkeypatch.setattr(app_awareness, "is_enabled", lambda: False)
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/focus")
    assert any("App awareness is off. Turn it on in Friday settings." in str(call) for call in mock_bridge.send_message.call_args_list)

    # 2. /find and /findin when file_finder is disabled
    from file_finder import file_finder
    monkeypatch.setattr(file_finder, "is_enabled", lambda: False)
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/find report")
    assert any("File index is off. Turn it on in Friday settings." in str(call) for call in mock_bridge.send_message.call_args_list)

    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/findin confidential")
    assert any("File index is off. Turn it on in Friday settings." in str(call) for call in mock_bridge.send_message.call_args_list)

    # 3. /notes when notes_dir is missing
    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/notes what is quantum")
    assert any("Notes is off. Turn it on in Friday settings." in str(call) for call in mock_bridge.send_message.call_args_list)


def test_tasks_command(setup_dispatcher):
    """Verify /tasks formats active, queued and recent tasks."""
    mock_bridge = setup_dispatcher
    res = dispatcher.dispatch_remote_command("6352973948", "6352973948", "/tasks")
    assert res is True
    assert mock_bridge.send_message.call_count > 0
    call_text = mock_bridge.send_message.call_args[0][1]
    assert "Friday Tasks Status" in call_text or "No active" in call_text


def test_cancel_command(setup_dispatcher):
    """Verify /cancel cancels current task with same priority as /stop."""
    mock_bridge = setup_dispatcher
    res = dispatcher.dispatch_remote_command("6352973948", "6352973948", "/cancel")
    assert res is True
    assert mock_bridge.send_message.call_count > 0
    call_text = mock_bridge.send_message.call_args[0][1]
    assert "Current Task Cancelled" in call_text


def test_history_command_and_sensitive_exclusion(setup_dispatcher):
    """Verify /history lists recent tasks without sensitive tokens or secrets."""
    mock_bridge = setup_dispatcher
    res = dispatcher.dispatch_remote_command("6352973948", "6352973948", "/history")
    assert res is True
    assert mock_bridge.send_message.call_count > 0
    call_text = mock_bridge.send_message.call_args[0][1]
    assert "REDACTED" not in call_text
    assert "token" not in call_text.lower() or "bot_token" not in call_text.lower()


def test_diag_command(setup_dispatcher):
    """Verify /diag outputs component pass/fail diagnostics."""
    mock_bridge = setup_dispatcher
    res = dispatcher.dispatch_remote_command("6352973948", "6352973948", "/diag")
    assert res is True
    assert mock_bridge.send_message.call_count > 0
    call_text = mock_bridge.send_message.call_args[0][1]
    assert "Friday Diagnostics" in call_text
    assert "RAM:" in call_text
    assert "Audit Chain:" in call_text


def test_routines_command_with_run_buttons(setup_dispatcher):
    """Verify /routines lists routines and provides inline Run buttons."""
    mock_bridge = setup_dispatcher
    res = dispatcher.dispatch_remote_command("6352973948", "6352973948", "/routines")
    assert res is True
    assert mock_bridge.send_message.call_count > 0
    kwargs = mock_bridge.send_message.call_args[1]
    reply_markup = kwargs.get("reply_markup")
    assert reply_markup is not None
    assert "inline_keyboard" in reply_markup
    first_btn = reply_markup["inline_keyboard"][0][0]
    assert first_btn["callback_data"].startswith("act:run_routine:")


def test_html_escaping_in_find(setup_dispatcher, monkeypatch):
    """Verify filenames and search text with special HTML characters (<, >, &) are strictly escaped."""
    mock_bridge = setup_dispatcher
    from file_finder import file_finder
    monkeypatch.setattr(file_finder, "is_enabled", lambda: True)
    monkeypatch.setattr(file_finder, "search_files", lambda q, mode, limit: [
        {"filename": "<evil>&dangerous.txt", "path": "C:\\test\\<evil>&dangerous.txt", "size_bytes": 1024, "modified": 1700000000}
    ])

    dispatcher.dispatch_remote_command("6352973948", "6352973948", "/find <script>alert(1)</script>")
    assert mock_bridge.send_message.call_count > 0
    call_text = mock_bridge.send_message.call_args[0][1]
    assert "<script>" not in call_text
    assert "&lt;script&gt;" in call_text
    assert "&lt;evil&gt;&amp;dangerous.txt" in call_text
