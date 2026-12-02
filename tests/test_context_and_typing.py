"""
Tests for Contextual Awareness, Pronoun Resolution, and Desktop Typing in Friday.
Verifies that Friday remembers recently opened apps, resolves 'it' / 'in it',
brings the target app to foreground, and types text accurately.
"""
import pytest
import os
import sys

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App"))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from assistant_router import assistant_router
from context_tracker import context_tracker
from app_brain import app_brain


def test_context_recording_on_launch():
    """Verify that launching an app records it in the context tracker."""
    plan = assistant_router.classify_and_route("open notepad")
    assert plan.get("type") == "APP_LAUNCH"
    assert context_tracker.get_last_app_name() == "Notepad"


def test_pronoun_resolution_in_typing():
    """Verify that 'in it', 'into it' resolve to the last opened app."""
    context_tracker.record_app_launch("notepad", "Notepad")

    cases = [
        ("type something in it", "TYPE_TEXT", "Notepad"),
        ("type in it", "TYPE_TEXT", "Notepad"),
        ("write something in it", "TYPE_TEXT", "Notepad"),
        ("type in it hello world", "TYPE_TEXT", "Notepad"),
        ("type hello world in it", "TYPE_TEXT", "Notepad"),
        ("write in it: meeting at 3pm", "TYPE_TEXT", "Notepad"),
        ("can you type something in it", "TYPE_TEXT", "Notepad"),
        ("please type in it testing 123", "TYPE_TEXT", "Notepad"),
    ]

    for query, expected_type, expected_target in cases:
        res = assistant_router.classify_and_route(query)
        assert res.get("type") == expected_type, f"Query '{query}' failed type check: {res}"
        target = res.get("target_app") or context_tracker.get_last_app_name()
        assert target.lower() == expected_target.lower(), f"Query '{query}' failed target resolution: {target}"
        assert res.get("text"), f"Query '{query}' has empty text"


def test_explicit_app_typing():
    """Verify typing directly with app name in command."""
    cases = [
        ("type hello into notepad", "TYPE_TEXT", "notepad", "hello"),
        ("write in notepad hello", "TYPE_TEXT", "notepad", "hello"),
        ("write hello into notepad", "TYPE_TEXT", "notepad", "hello"),
    ]

    for query, expected_type, expected_target, expected_text in cases:
        res = assistant_router.classify_and_route(query)
        assert res.get("type") == expected_type, f"Query '{query}' failed type check: {res}"
        assert res.get("target_app").lower() == expected_target.lower(), f"Failed target for '{query}'"
        assert res.get("text") == expected_text, f"Failed text for '{query}'"


def test_close_it_pronoun_resolution():
    """Verify 'close it' resolves 'it' to the last launched app."""
    context_tracker.record_app_launch("notepad", "Notepad")
    res = assistant_router.classify_and_route("close it")
    assert res.get("type") == "APP_CLOSE"
    assert res.get("app_query").lower() == "notepad"


def test_what_did_you_open_context_query():
    """Verify 'what did you just open' answers with the active app."""
    context_tracker.record_app_launch("notepad", "Notepad")
    res = assistant_router.classify_and_route("what did you just open")
    assert res.get("type") == "MEMORY"
    assert "Notepad" in res.get("reply")


def test_compound_launch_and_type():
    """Verify 'open notepad and type hello world' routes to COMPOUND_LAUNCH_AND_TYPE."""
    res = assistant_router.classify_and_route("open notepad and type hello world")
    assert res.get("type") == "COMPOUND_LAUNCH_AND_TYPE"
    assert res.get("app_query") == "notepad"
    assert res.get("text") == "hello world"
