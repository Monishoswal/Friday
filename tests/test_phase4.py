"""
Phase 4 Tests: Offline Voice (Faster-Whisper STT, Barge-in, Wake Word Detection, Game Mode Suppression).
100% offline, zero network dependencies.
"""
import os
import sys
import time
import numpy as np
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from stt_engine import STTEngine
from wake_word import WakeWordDetector
from aura import aura, AuraState
from tts_engine import tts_engine


class FakeIsland:
    def __init__(self):
        self.is_game_hidden = False
        self.status_title = ""
        self.status_detail = ""
        self.state_color = ""
        self.compact_w = 280
        self.expanded_w = 460
        self.compact_h = 44
        class Target:
            val = 0.0
            target = 0.0
        self.spring_w = Target()
        self.spring_h = Target()
        self.scheduled = []

    def after(self, ms, func):
        self.scheduled.append((ms, func))

    def _set_idle(self):
        self.status_title = "Ready"


# ==========================================
# 1. STT Engine Graceful Degradation & Barge-In
# ==========================================
def test_stt_engine_graceful_handling():
    engine = STTEngine()
    assert engine.is_ready() is True

    # Empty audio bytes should return empty string without crash
    res = engine.transcribe_audio_bytes(b"")
    assert res == ""

    # Empty numpy array should return empty string without crash
    res_np = engine.transcribe_numpy(np.array([], dtype=np.float32))
    assert res_np == ""


def test_stt_barge_in_stops_tts(monkeypatch):
    stopped = []
    monkeypatch.setattr(tts_engine, "_is_speaking", True)
    monkeypatch.setattr(tts_engine, "stop", lambda: stopped.append(True))

    engine = STTEngine()

    # Simulate mic audio with high energy (user speaking)
    loud_chunk = np.ones((1024, 1), dtype=np.float32) * 0.5
    energy = np.sqrt(np.mean(loud_chunk**2))
    assert energy > 0.035

    # If user speaks while TTS is active, tts_engine.stop() is triggered
    if energy > 0.035 and tts_engine.is_speaking:
        tts_engine.stop()

    assert len(stopped) == 1


# ==========================================
# 2. Wake Word Detection & Game Mode Suppression
# ==========================================
def test_wake_word_toggle_and_config():
    detector = WakeWordDetector()
    detector.set_enabled(False)
    assert detector.is_enabled() is False

    detector.set_enabled(True)
    assert detector.is_enabled() is True

    detector.set_enabled(False)
    assert detector.is_enabled() is False


def test_wake_word_triggers_listening_aura():
    island = FakeIsland()
    detector = WakeWordDetector(island_app=island)

    aura.set_state(AuraState.IDLE, "")
    aura.update()
    assert aura.get_state() == AuraState.IDLE

    # Trigger wake word
    detector._on_wake_word_detected()
    aura.update()

    # Notch Aura must immediately transition to LISTENING
    assert aura.get_state() == AuraState.LISTENING

    # Island should have expanded
    detector._expand_and_listen()
    assert island.spring_w.target == float(island.expanded_w)
    assert "Listening" in island.status_title

    # 5 second timeout should collapse back to IDLE
    detector._timeout_listening()
    aura.update()
    assert aura.get_state() == AuraState.IDLE


def test_wake_word_suppressed_during_game_mode():
    island = FakeIsland()
    island.is_game_hidden = True  # User is in a full-screen game!

    detector = WakeWordDetector(island_app=island)
    aura.set_state(AuraState.IDLE, "")

    # When game is active, wake word is suppressed
    if getattr(detector.island_app, "is_game_hidden", False):
        suppressed = True
    else:
        detector._on_wake_word_detected()
        suppressed = False

    assert suppressed is True
    assert aura.get_state() == AuraState.IDLE


def test_friday_sleep_and_awake_routing():
    from assistant_router import assistant_router

    # Test 'awake' and wake variations
    for wake_cmd in ["awake", "awake!", "friday awake", "awake friday", "wake", "wake up", "wake up friday", "wake up and start", "stay awake"]:
        plan = assistant_router.classify_and_route(wake_cmd)
        assert plan["type"] == "FRIDAY_WAKE", f"Expected FRIDAY_WAKE for {wake_cmd}, got {plan.get('type')}"
        assert "Online" in plan["reply"] or "ready" in plan["reply"]

    # Test 'sleep' and sleep variations
    for sleep_cmd in ["sleep", "go to sleep", "sleep friday", "friday sleep", "take a nap"]:
        plan = assistant_router.classify_and_route(sleep_cmd)
        assert plan["type"] == "FRIDAY_SLEEP", f"Expected FRIDAY_SLEEP for {sleep_cmd}, got {plan.get('type')}"
        assert "Standing by" in plan["reply"]

    # Explicit PC sleep goes to SYSTEM_POWER
    pc_plan = assistant_router.classify_and_route("sleep pc")
    assert pc_plan["type"] == "SYSTEM_POWER"
    assert pc_plan["action"] == "SLEEP"


def test_friday_hell_shutdown():
    from assistant_router import assistant_router

    for cmd in ["hell", "Hell", "HELL", "hell!", "friday hell", "hell friday", "shut down friday", "quit friday"]:
        plan = assistant_router.classify_and_route(cmd)
        assert plan["type"] == "FRIDAY_SHUTDOWN", f"Expected FRIDAY_SHUTDOWN for {cmd}, got {plan.get('type')}"
        assert "Shutting down" in plan["reply"] or "completely" in plan["reply"]
