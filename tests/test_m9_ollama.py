"""
Unit tests for Milestone M9: Optional Local AI (Ollama)
1. Default configuration: local_ai_enabled=False, 3B-class model, localhost address
2. Zero-crash graceful fallback when Ollama is disabled, offline, or missing
3. Safe structured JSON intent parsing and mapping to existing Friday plan types
4. Rejection of invalid intents and malformed model outputs (never executes raw model text)
5. Honest benchmark & diagnostics reporting
6. Telegram bridge zero-diff regression check
"""
import os
import subprocess
import pytest

from config import load_config
from llm_router import llm_router, LLMRouter
from assistant_router import assistant_router


def test_default_config_disabled():
    """Local AI must default to disabled with llama3.2:3b and localhost address."""
    cfg = load_config()
    assert cfg.get("local_ai_enabled") is False
    assert cfg.get("local_ai_model") == "llama3.2:3b"
    assert cfg.get("local_ai_host") == "http://localhost:11434"

    router = LLMRouter()
    assert router.is_enabled() is False
    assert router.get_model_name() == "llama3.2:3b"
    assert router.get_host() == "http://localhost:11434"


def test_offline_graceful_fallback(monkeypatch):
    """When disabled or offline, Friday falls back cleanly to deterministic conversational engine."""
    monkeypatch.setattr("llm_router.load_config", lambda: {
        "local_ai_enabled": False,
        "local_ai_model": "llama3.2:3b",
        "local_ai_host": "http://localhost:11434"
    })
    res = llm_router.route_unmatched_prompt("tell me a philosophy theory")
    assert res is None

    # Full assistant router fallback test
    plan = assistant_router.classify_and_route("completely unknown random gibberish statement xyz123")
    assert plan is not None
    assert plan["type"] in ("CHITCHAT", "TALK", "GREETING", "SAVAGE", "FLIRTING", "FLIRT", "INTELLIGENT", "NERDY")


def test_ollama_structured_json_intent_mapping(monkeypatch):
    """Local LLM output is strictly parsed as JSON and mapped to existing plan types."""
    router = LLMRouter()
    monkeypatch.setattr(router, "is_enabled", lambda: True)
    monkeypatch.setattr(router, "is_server_available", lambda: True)

    class MockClient:
        def __init__(self, host=None):
            pass

        def chat(self, model, messages, format, keep_alive, options):
            user_msg = messages[-1]["content"]
            if "calculator" in user_msg:
                content = '{"intent": "open_app", "arg": "calculator"}'
            elif "music" in user_msg:
                content = '{"intent": "play_music", "arg": "synthwave"}'
            elif "timer" in user_msg:
                content = '{"intent": "timer", "arg": "25m"}'
            else:
                content = '{"intent": "chat", "arg": "I am standing by, Sir."}'
            return {"message": {"content": content}}

    monkeypatch.setattr("llm_router.ollama.Client", MockClient)

    # 1. Open App
    plan_app = router.route_unmatched_prompt("could you launch calculator")
    assert plan_app is not None
    assert plan_app["type"] == "APP_LAUNCH"
    assert plan_app["app_query"] == "calculator"

    # 2. Play Music
    plan_music = router.route_unmatched_prompt("put on some music")
    assert plan_music is not None
    assert plan_music["type"] == "SPOTIFY_PLAY"
    assert plan_music["query"] == "synthwave"

    # 3. Timer
    plan_timer = router.route_unmatched_prompt("start a focus timer for 25m")
    assert plan_timer is not None
    assert plan_timer["type"] == "TIMER"
    assert plan_timer["duration_str"] == "25m"

    # 4. Chat
    plan_chat = router.route_unmatched_prompt("what is your purpose")
    assert plan_chat is not None
    assert plan_chat["type"] == "TALK"
    assert "standing by" in plan_chat["reply"]


def test_invalid_intent_and_malformed_json_fallback(monkeypatch):
    """Malformed JSON, hallucinated text, and unauthorized intents are safely discarded."""
    router = LLMRouter()
    monkeypatch.setattr(router, "is_enabled", lambda: True)
    monkeypatch.setattr(router, "is_server_available", lambda: True)

    class MalformedClient:
        def __init__(self, host=None):
            pass

        def chat(self, *args, **kwargs):
            # Model hallucinated markdown or invalid JSON
            return {"message": {"content": "Sure, I can help you with that!"}}

    monkeypatch.setattr("llm_router.ollama.Client", MalformedClient)
    assert router.route_unmatched_prompt("help me") is None

    class UnauthorizedIntentClient:
        def __init__(self, host=None):
            pass

        def chat(self, *args, **kwargs):
            # Unauthorized intent not in allowed set
            return {"message": {"content": '{"intent": "delete_hard_drive", "arg": "C:\\\\"}'}}

    monkeypatch.setattr("llm_router.ollama.Client", UnauthorizedIntentClient)
    assert router.route_unmatched_prompt("wipe drive") is None


def test_benchmark_local_ai_honest_reporting():
    """Benchmark reports honest offline status and recommendations when Ollama is unconfigured."""
    report = llm_router.benchmark_local_ai()
    assert isinstance(report, dict)
    assert "status" in report
    if report["status"] == "offline":
        assert report["available"] is False
        assert "100% offline" in report["reason"]


def test_telegram_bridge_untouched():
    """Telegram bridge must have exactly zero git diff across all milestones."""
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py was modified: {res.stdout}"
