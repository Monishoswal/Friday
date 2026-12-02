"""
Unit tests for 'Friday hide yourself' and 'Friday show yourself' voice & text commands.
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from assistant_router import assistant_router


def test_hide_yourself_variations():
    phrases = [
        "friday hide yourself",
        "friday hide urself",
        "hide yourself",
        "hide urself",
        "friday hide",
        "hide friday",
        "friday disappear",
        "disappear",
        "friday vanish",
        "vanish",
    ]
    for p in phrases:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] == "FRIDAY_HIDE", f"Failed for '{p}', got {plan['type']}"
        assert "hid" in plan["title"].lower()


def test_show_yourself_variations():
    phrases = [
        "friday show yourself",
        "friday show urself",
        "show yourself",
        "show urself",
        "friday show yourselves.",
        "friday show",
        "show friday",
        "friday reappear",
        "reappear",
        "friday come back",
        "come back",
        "unhide yourself",
        "unhide",
        "reveal yourself",
        "show up",
        "bring friday back",
        "bring yourself back",
        "show notch",
        "unhide notch",
    ]
    for p in phrases:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] == "FRIDAY_SHOW", f"Failed for '{p}', got {plan['type']}"
        assert "online" in plan["title"].lower() or "friday" in plan["title"].lower()


def test_hell_does_not_shutdown():
    # Make sure casual or rhetorical exclamations do not kill Friday
    phrases = [
        "what the hell",
        "hell no",
    ]
    for p in phrases:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] != "FRIDAY_SHUTDOWN", f"Shutdown falsely triggered by '{p}'"


def test_hell_shutdown_variations():
    # Verify all natural shutdown / kill switch variants trigger FRIDAY_SHUTDOWN
    shutdown_phrases = [
        "hell",
        "Hell",
        "go to hell",
        "go to hell friday",
        "friday go to hell",
        "friday listen, just go to hell",
        "to hell with you",
        "just go to hell",
        "/hell",
    ]
    for p in shutdown_phrases:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] == "FRIDAY_SHUTDOWN", f"Expected shutdown for '{p}', got {plan.get('type')}"


def test_negative_cases_do_not_trigger_hide_or_show():
    negatives = [
        "show me the weather",
        "show desktop",
        "show files",
        "hide files",
        "hide desktop icons",
    ]
    for p in negatives:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] not in ("FRIDAY_HIDE", "FRIDAY_SHOW"), f"False positive for '{p}'"
