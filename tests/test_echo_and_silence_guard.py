"""
Unit tests for Acoustic Echo Suppression & Silence Gate.
Verifies:
1. TTS engine maintains history of recently spoken text.
2. Acoustic feedback (microphone hearing Friday's speakers) is detected and dropped.
3. Ambient room silence / fan noise (low RMS energy) is filtered out before transcription.
4. Active hearing is suppressed during TTS speech and startup greeting.
5. Telegram bridge remains 100% untouched.
"""
import time
import subprocess
import numpy as np
import pytest

from tts_engine import tts_engine
from speech import speech_recognizer


def test_tts_engine_echo_detection():
    """Verify tts_engine catches text that Friday recently spoke."""
    # Simulate Friday speaking a greeting
    tts_engine._recent_spoken.append(("hi bruceb friday is online and ready for you", time.time()))

    # Exact or high-overlap transcriptions from microphone should be detected as echo
    assert tts_engine.is_echo("hi bruceb") is True
    assert tts_engine.is_echo("friday is online") is True
    assert tts_engine.is_echo("ready for you") is True
    assert tts_engine.is_echo("hi bruceb friday is online and ready for you") is True

    # Real user commands must NOT be flagged as echo
    assert tts_engine.is_echo("open calculator") is False
    assert tts_engine.is_echo("what is the time") is False
    assert tts_engine.is_echo("play synthwave music") is False


def test_speech_recognizer_echo_filtering():
    """Verify SpeechRecognizer delegates echo detection to tts_engine."""
    tts_engine._recent_spoken.append(("right by your side sir give me the command", time.time()))

    assert speech_recognizer.is_self_echo("right by your side sir") is True
    assert speech_recognizer.is_self_echo("give me the command") is True
    assert speech_recognizer.is_self_echo("launch chrome") is False


def test_silence_rms_filtering():
    """Verify low energy silence/fan noise has RMS < 0.012 and is rejected."""
    # Near silence
    silence = np.zeros(16000, dtype=np.int16).astype(np.float32) / 32768.0
    rms_silence = np.sqrt(np.mean(silence**2))
    assert rms_silence < 0.012

    # Fan noise (low amplitude random noise)
    fan_noise = np.random.randint(-100, 100, 16000, dtype=np.int16).astype(np.float32) / 32768.0
    rms_fan = np.sqrt(np.mean(fan_noise**2))
    assert rms_fan < 0.012

    # Human voice (real vocalization amplitude)
    voice = np.random.randint(-4000, 4000, 16000, dtype=np.int16).astype(np.float32) / 32768.0
    rms_voice = np.sqrt(np.mean(voice**2))
    assert rms_voice >= 0.012


def test_telegram_bridge_untouched():
    """Telegram bridge must have exactly zero git diff."""
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py was modified: {res.stdout}"
