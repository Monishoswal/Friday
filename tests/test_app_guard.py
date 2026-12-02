"""
Unit tests for App Launch Intent Guard & Conversational Isolation.
Prevents false-positive app launches on common conversational English words,
pronouns, idioms, and speech recognition artifacts.
"""
import pytest
from assistant_router import assistant_router
from app_launcher import app_launcher, COMMON_STOP_WORDS

def test_stop_words_never_resolve_to_apps():
    """Single conversational stop words must never resolve to an app in app_launcher."""
    test_words = [
        "it", "so", "can", "done", "open", "like", "you", "now", "what",
        "on", "is", "a", "to", "go", "run", "files", "desktop", "help", "time", "away", "sleep"
    ]
    for w in test_words:
        assert app_launcher.find_app(w) is None, f"Expected None for stop word '{w}'"


def test_conversational_phrases_never_trigger_app_launch():
    """Natural dialogue and questions must fall through to conversational engine."""
    phrases = [
        "it is randomly opening things for me . fix this",
        "so can i run it now",
        "can it be dun from those desktop files",
        "is everything done",
        "hello how are you",
        "what is the weather",
        "can you help me",
        "open your eyes",
        "start over",
        "run a test for me",
        "what time is it",
        "how do you do"
    ]
    for p in phrases:
        plan = assistant_router.classify_and_route(p)
        assert plan is not None
        assert plan.get("type") not in ("APP_LAUNCH", "APP_NOT_FOUND"), (
            f"Phrase '{p}' was mistakenly classified as {plan.get('type')}: {plan.get('title')}"
        )


def test_legitimate_app_launch_commands_succeed():
    """Explicit launch commands and standalone app names must still launch properly."""
    explicit_cases = [
        ("open chrome", "Chrome"),
        ("open calculator", "Calculator"),
        ("launch spotify", "Spotify"),
        ("start discord", "Discord"),
        ("open notepad", "Notepad"),
        ("chrome", "Chrome"),
        ("spotify", "Spotify"),
        ("calculator", "Calculator"),
        ("notepad", "Notepad"),
    ]
    for cmd, expected_name in explicit_cases:
        plan = assistant_router.classify_and_route(cmd)
        assert plan is not None
        assert plan.get("type") == "APP_LAUNCH", f"Expected APP_LAUNCH for '{cmd}', got {plan.get('type')}"
        assert expected_name.lower() in plan.get("display_name", "").lower()


def test_typo_tolerant_launch_commands():
    """Explicit launch verbs should still tolerate minor typos in app names."""
    typo_cases = [
        ("open chrom", "Chrome"),
        ("open spotfy", "Spotify"),
    ]
    for cmd, expected_name in typo_cases:
        plan = assistant_router.classify_and_route(cmd)
        assert plan is not None
        assert plan.get("type") == "APP_LAUNCH", f"Expected APP_LAUNCH for '{cmd}', got {plan.get('type')}"
