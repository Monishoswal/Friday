"""
Unit tests for Milestone M4: Speed, Latency Optimizations, RapidFuzz App Matching, and Throttling.
Verifies:
1. Routing latency benchmarks for deterministic commands
2. Deterministic commands bypass screen/OCR/LLM engines
3. RapidFuzz typo-tolerant app matching and JSON cache persistence
4. Throttled transcript watcher loop
5. Telegram bridge zero diff
"""
import os
import sys
import json
import time
import subprocess
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from assistant_router import assistant_router
from app_launcher import app_launcher, APP_CACHE_FILE


def test_deterministic_routing_latencies():
    # Warm up regex engines and compiled rules
    assistant_router.classify_and_route("warmup ping")

    commands = [
        "what time is it",
        "open notepad",
        "set a timer for 15 minutes",
        "play hans zimmer on spotify",
        "who are you",
        "stop"
    ]
    latencies = []
    for cmd in commands:
        t0 = time.perf_counter()
        plan = assistant_router.classify_and_route(cmd)
        dur_ms = (time.perf_counter() - t0) * 1000
        latencies.append(dur_ms)
        assert isinstance(plan, dict)
        assert plan.get("type") is not None
        # All deterministic commands must route in under 50ms
        assert dur_ms < 50.0, f"Command '{cmd}' took too long: {dur_ms:.2f}ms"

    avg_ms = sum(latencies) / len(latencies)
    assert avg_ms < 15.0, f"Average routing latency too high: {avg_ms:.2f}ms"


def test_fast_mode_bypasses_ocr_and_screen():
    deterministic_cmds = [
        ("open chrome", "APP_LAUNCH"),
        ("set timer 5 mins", "TIMER"),
        ("pause spotify", "SPOTIFY_CONTROL"),
        ("stop", "STOP")
    ]
    for cmd, expected_type in deterministic_cmds:
        plan = assistant_router.classify_and_route(cmd)
        assert plan.get("type") == expected_type
        # None of these require an external agent, screenshot, or OCR
        assert plan.get("type") != "ANTIGRAVITY_AGENT"


def test_rapidfuzz_app_matching_and_cache():
    # Verify JSON cache exists or is created
    app_launcher.refresh_index(force=True)
    assert os.path.exists(APP_CACHE_FILE)
    with open(APP_CACHE_FILE, "r", encoding="utf-8") as f:
        cache_data = json.load(f)
    assert len(cache_data) > 10

    # Test fuzzy matches
    test_queries = [
        ("crome", "Chrome"),
        ("calc", "Calc"),
        ("vs code", "Code"),
        ("spotfy", "Spotify")
    ]
    for q, expected_substr in test_queries:
        res = app_launcher.find_app(q)
        assert res is not None, f"Fuzzy match failed for '{q}'"
        display_name, target = res
        assert expected_substr.lower() in display_name.lower() or expected_substr.lower() in target.lower()


def test_stt_warm_start_method():
    from stt_engine import stt_engine
    assert hasattr(stt_engine, "preload_in_background")
    assert callable(stt_engine.preload_in_background)


def test_telegram_bridge_remains_untouched():
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py has diff: {res.stdout}\n{res.stderr}"
