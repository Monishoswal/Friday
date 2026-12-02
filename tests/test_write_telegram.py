import os
import tempfile
import pytest
from unittest.mock import patch, MagicMock

from assistant_router import assistant_router
from security import get_action_tier, TIER_0
from dispatcher import dispatcher
from telegram_bridge import telegram_bridge


def test_antigravity_prompt_routing_variants():
    """Verify various conversational phrasings correctly route to ANTIGRAVITY_AGENT."""
    queries = [
        ('give antigravity this prompt "hi"', 'hi'),
        ('write this prompt in antigravity "fix those outer loops"', 'fix those outer loops'),
        ('write in antigravity fix this', 'fix this'),
        ('write to antigravity "test something"', 'test something'),
        ('send to antigravity fix the test', 'fix the test'),
        ('send this prompt to antigravity check memory', 'check memory'),
        ('tell antigravity to fix the bug', 'fix the bug'),
        ('prompt antigravity to optimize this function', 'optimize this function'),
        ('/prompt fix the styling', 'fix the styling'),
        ('antigravity: build a dashboard', 'build a dashboard'),
        ('open antigravity and type this prompt "hello"', 'hello'),
        ('in antigravity type "run tests"', 'run tests'),
    ]

    for q, expected_prompt in queries:
        res = assistant_router.classify_and_route(q)
        assert res.get("type") == "ANTIGRAVITY_AGENT", f"Query failed to route to ANTIGRAVITY_AGENT: {q}"
        assert res.get("prompt") == expected_prompt, f"Expected prompt '{expected_prompt}', got '{res.get('prompt')}' for query: {q}"


def test_type_and_write_routing():
    """Verify typing and writing requests route to TYPE_TEXT."""
    queries = [
        ('type fix this', 'fix this'),
        ('type hello world', 'hello world'),
        ('/type hello', 'hello'),
        ('/write document text', 'document text'),
        ('write: hello there', 'hello there'),
        ('type text "def foo(): pass"', 'def foo(): pass'),
    ]

    for q, expected_text in queries:
        res = assistant_router.classify_and_route(q)
        assert res.get("type") == "TYPE_TEXT", f"Query failed to route to TYPE_TEXT: {q}"
        assert res.get("text") == expected_text, f"Expected text '{expected_text}', got '{res.get('text')}' for query: {q}"


def test_note_creation_routing():
    """Verify note creation phrasings route to NOTE_CREATE."""
    queries = [
        ('write note buy milk', 'buy milk'),
        ('write a note call doctor', 'call doctor'),
        ('/note meeting at 3pm', 'meeting at 3pm'),
        ('save note review pull request', 'review pull request'),
    ]

    for q, expected_content in queries:
        res = assistant_router.classify_and_route(q)
        assert res.get("type") == "NOTE_CREATE", f"Query failed to route to NOTE_CREATE: {q}"
        assert res.get("content") == expected_content, f"Expected content '{expected_content}', got '{res.get('content')}' for query: {q}"


def test_security_tiers():
    """Verify writing, typing, and prompting actions are classified as Tier 0."""
    actions = [
        "/prompt", "prompt", "antigravity_agent",
        "/type", "type", "/write", "write", "type_text",
        "/note", "note_create"
    ]
    for act in actions:
        assert get_action_tier(act) == TIER_0, f"Action '{act}' must be TIER_0"


@patch("bridge.inject_prompt_to_antigravity", return_value=True)
def test_dispatch_prompt_command(mock_inject):
    """Verify /prompt command triggers Antigravity injection and sends confirmation."""
    orig_allowed = dispatcher.allowed_user_id
    orig_bridge = dispatcher.bot_bridge
    try:
        dispatcher.allowed_user_id = "allowed_test_user"
        dispatcher.bot_bridge = None
        replies = []
        with patch.object(dispatcher, "allowed_user_id", "allowed_test_user"):
            with patch("dispatcher.load_config", return_value={"telegram_allowed_user_id": "allowed_test_user"}):
                dispatcher.dispatch_remote_command(
                    user_id="allowed_test_user",
                    chat_id="12345",
                    text="/prompt fix the broken navbar",
                    on_reply=lambda r: replies.append(r)
                )

        mock_inject.assert_called_once_with("fix the broken navbar")
        assert any("Prompt Sent to Antigravity" in r for r in replies)
    finally:
        dispatcher.allowed_user_id = orig_allowed
        dispatcher.bot_bridge = orig_bridge


@patch("pyperclip.copy")
@patch("ctypes.windll.user32.GetForegroundWindow", return_value=123)
@patch("ctypes.windll.user32.GetWindowTextW")
@patch("ctypes.windll.user32.keybd_event")
def test_dispatch_type_command(mock_kb, mock_title, mock_hwnd, mock_copy):
    """Verify /type command copies to clipboard and triggers paste."""
    def set_title(hwnd, buf, size):
        buf.value = "Notepad"
        return 7
    mock_title.side_effect = set_title

    orig_allowed = dispatcher.allowed_user_id
    orig_bridge = dispatcher.bot_bridge
    try:
        dispatcher.allowed_user_id = "allowed_test_user"
        dispatcher.bot_bridge = None
        replies = []
        with patch.object(dispatcher, "allowed_user_id", "allowed_test_user"):
            with patch("dispatcher.load_config", return_value={"telegram_allowed_user_id": "allowed_test_user"}):
                dispatcher.dispatch_remote_command(
                    user_id="allowed_test_user",
                    chat_id="12345",
                    text="/type Hello World",
                    on_reply=lambda r: replies.append(r)
                )

        mock_copy.assert_called_once_with("Hello World")
        assert any("Typed into Notepad" in r for r in replies)
    finally:
        dispatcher.allowed_user_id = orig_allowed
        dispatcher.bot_bridge = orig_bridge


def test_dispatch_note_command(tmp_path):
    """Verify /note command writes note to Quick_Notes.txt."""
    notes_dir = tmp_path / "notes"
    notes_dir.mkdir()

    orig_allowed = dispatcher.allowed_user_id
    orig_bridge = dispatcher.bot_bridge
    try:
        dispatcher.allowed_user_id = "allowed_test_user"
        dispatcher.bot_bridge = None
        replies = []
        with patch.object(dispatcher, "allowed_user_id", "allowed_test_user"):
            with patch("dispatcher.load_config", return_value={"notes_dir": str(notes_dir), "telegram_allowed_user_id": "allowed_test_user"}):
                dispatcher.dispatch_remote_command(
                    user_id="allowed_test_user",
                    chat_id="12345",
                    text="/note Buy coffee beans",
                    on_reply=lambda r: replies.append(r)
                )

                note_file = notes_dir / "Quick_Notes.txt"
                assert note_file.exists()
                content = note_file.read_text(encoding="utf-8")
                assert "Buy coffee beans" in content
                assert any("Note Saved" in r for r in replies)
    finally:
        dispatcher.allowed_user_id = orig_allowed
        dispatcher.bot_bridge = orig_bridge


def test_inject_prompt_debounces_duplicate_calls():
    """Verify inject_prompt_to_antigravity debounces rapid identical calls."""
    from bridge import inject_prompt_to_antigravity
    with patch("bridge.send_prompt_silently_cdp", return_value=(True, "send_button_click")) as mock_cdp:
        # First call should succeed and call CDP
        res1 = inject_prompt_to_antigravity("hello world test unique prompt")
        assert res1 is True
        assert mock_cdp.call_count == 1

        # Second identical call immediately after should return True without calling CDP a second time
        res2 = inject_prompt_to_antigravity("hello world test unique prompt")
        assert res2 is True
        assert mock_cdp.call_count == 1  # Still 1, debounced!

        # Different prompt should execute
        res3 = inject_prompt_to_antigravity("different prompt text")
        assert res3 is True
        assert mock_cdp.call_count == 2

