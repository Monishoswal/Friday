"""Tests for HG-3: Router integration, English regression, safety rules, pronouns, entities, and LLM mapper."""
import json
import os
from unittest.mock import patch

from App.assistant_router import AssistantRouter
from App.context_tracker import context_tracker
from App.hinglish_intent_mapper import (
    resolve_entity_match,
    validate_intent_payload,
    map_hinglish_intent_with_llm,
)

BASELINE_PATH = os.path.join(os.path.dirname(__file__), "hinglish", "english_baseline.json")


def test_english_baseline_regression_identical():
    with open(BASELINE_PATH, "r", encoding="utf-8") as f:
        baseline = json.load(f)

    router = AssistantRouter()
    for key, exp in baseline.items():
        if exp["text"] == "close it":
            context_tracker.record_app_launch("chrome", "Chrome", "")
        got = router.classify_and_route(exp["text"])
        assert got.get("type") == exp["type"], f"Type mismatch on {key} ({exp['text']}): {got}"
        if exp["type"] != "SCREEN_CONTEXT":
            assert got.get("title") == exp["title"], f"Title mismatch on {key} ({exp['text']}): {got}"
        if exp["type"] not in ("TIME", "DATE", "JOKE", "TALK", "SCREEN_CONTEXT"):
            assert got.get("reply") == exp["reply"], f"Reply mismatch on {key} ({exp['text']}): {got}"


def test_hinglish_core_routing():
    router = AssistantRouter()
    p1 = router.classify_and_route("friday chrome kholo")
    assert p1["type"] == "APP_LAUNCH"
    assert "chrome" in p1.get("app_query", "").lower() or "Chrome" in p1.get("title", "")

    p2 = router.classify_and_route("volume 40 kar do")
    assert p2["type"] == "VOLUME_SET"

    p3 = router.classify_and_route("music chala do")
    assert p3["type"] == "SPOTIFY_PLAY"

    p4 = router.classify_and_route("5 minute ka timer lagao")
    assert p4["type"] == "TIMER"


def test_hinglish_safety_rules():
    router = AssistantRouter()

    # 1. Negation must never execute
    p_neg = router.classify_and_route("chrome mat kholo")
    assert p_neg["type"] == "CHITCHAT"
    assert "nahi" in p_neg["reply"].lower()

    # 2. Ability question must never execute
    p_q = router.classify_and_route("kya tum music chala sakti ho?")
    assert p_q["type"] == "CHITCHAT"
    assert "kar sakti" in p_q["reply"].lower()

    # 3. Ambiguous "band karo" must ask, never shutdown
    p_amb = router.classify_and_route("band karo")
    assert p_amb["type"] == "CLARIFY"
    assert "kya band karun" in p_amb["reply"].lower()

    # 4. Dangerous command requires confirmation, then Hinglish yes/no
    p_dng = router.classify_and_route("laptop band kar do")
    assert p_dng["type"] == "CONFIRM_REQUIRED"
    assert p_dng.get("requires_confirmation") is True

    # Deny with Hinglish "nahi ruko"
    p_deny = router.classify_and_route("nahi ruko")
    assert p_deny["type"] == "CHITCHAT"
    assert "nahi" in p_deny["reply"].lower()

    # Ask again and confirm with Hinglish "haan pakka"
    p_dng2 = router.classify_and_route("laptop band kar do")
    assert p_dng2["type"] == "CONFIRM_REQUIRED"
    p_conf = router.classify_and_route("haan pakka")
    assert p_conf.get("_hg_confirmed") is True


def test_twenty_pronoun_followup_chains():
    router = AssistantRouter()
    apps = ["chrome", "notepad", "spotify", "calculator", "edge"]
    for i in range(20):
        app = apps[i % len(apps)]
        open_phrase = f"{app} kholo"
        close_phrase = "ye band kar do" if i % 2 == 0 else "isko band kar do"
        p_open = router.classify_and_route(open_phrase)
        assert p_open["type"] == "APP_LAUNCH"
        context_tracker.record_app_launch(app, app.title(), "")
        p_close = router.classify_and_route(close_phrase)
        assert p_close["type"] == "APP_CLOSE", f"Chain {i} failed for {app}: {p_close}"


def test_entity_resolution_unique_and_tie():
    contacts = ["Rohit Sharma", "Rohit Verma", "Ananya"]
    res_unique = resolve_entity_match("Ananya", contacts)
    assert res_unique == {"status": "unique", "match": "Ananya"}

    res_tie = resolve_entity_match("Rohit", ["Rohit S", "Rohit V"])
    assert res_tie["status"] == "tie"
    assert len(res_tie["options"]) == 2


def test_llm_intent_mapper_validation_and_fallback():
    # Valid JSON
    valid = validate_intent_payload('{"intent": "open_app", "args": {"app": "spotify"}, "confidence": 0.9, "needs_confirmation": false}')
    assert valid is not None
    assert valid["intent"] == "open_app"

    # Low confidence -> rejected
    assert validate_intent_payload('{"intent": "open_app", "args": {"app": "spotify"}, "confidence": 0.4, "needs_confirmation": false}') is None

    # Disallowed intent -> rejected
    assert validate_intent_payload('{"intent": "run_shell", "args": {"cmd": "rm -rf"}, "confidence": 0.99, "needs_confirmation": false}') is None

    # Invalid JSON -> rejected
    assert validate_intent_payload("open spotify please") is None

    # Router fallback with mocked LLM mapper
    router = AssistantRouter()
    with patch("App.assistant_router.map_hinglish_intent_with_llm", return_value=valid):
        p = router.classify_and_route("wo wala program shuru kar de jo kaam ka hai")
        assert p["type"] == "APP_LAUNCH"
        assert "spotify" in p.get("app_query", "").lower() or "Spotify" in p.get("title", "")

    # Router fallback when LLM fails -> asks clarifying question, never executes
    with patch("App.assistant_router.map_hinglish_intent_with_llm", return_value=None):
        p_bad = router.classify_and_route("kuch ajeeb sa kaam kar de")
        assert p_bad["type"] == "CLARIFY"
