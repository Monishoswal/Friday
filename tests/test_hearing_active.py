"""
Tests for Friday's Active Hearing & Speech Recognition System.
Validates:
1. SpeechRecognizer initialization with dynamic energy threshold.
2. Sensitivity bounds suitable for Windows laptop built-in microphones (40.0 - 120.0).
3. Availability of start_continuous_listening, start_active_hearing, stop_continuous_listening, cancel.
4. Flexible callback signatures (optional status & interrupt callbacks).
5. Voice barge-in interrupt keywords detection.
6. Echo suppression integration.
7. Cancel one-shot listening session flag handling.
"""
import pytest
from unittest.mock import MagicMock, patch
from speech import speech_recognizer, SpeechRecognizer, INTERRUPT_KEYWORDS
from tts_engine import tts_engine


def test_recognizer_initialization_and_thresholds():
    """Verify that SpeechRecognizer initializes with dynamic threshold and sensitive bounds."""
    rec = SpeechRecognizer()
    assert rec._recognizer.dynamic_energy_threshold is True
    assert 40.0 <= rec._recognizer.energy_threshold <= 120.0
    assert rec._recognizer.pause_threshold == 0.8
    assert rec._recognizer.phrase_threshold == 0.2
    assert rec._recognizer.non_speaking_duration == 0.4


def test_cancel_method():
    """Verify cancel method resets listening state safely."""
    rec = SpeechRecognizer()
    rec.is_listening = True
    rec.cancel()
    assert rec.is_listening is False


def test_start_continuous_listening_alias_and_signatures():
    """Verify start_continuous_listening exists as an alias for start_active_hearing and accepts 1, 2, or 3 args."""
    rec = SpeechRecognizer()

    with patch("threading.Thread") as mock_thread:
        # Call with 1 argument (as island.py historically did)
        dummy_cb = lambda text: None
        rec.start_continuous_listening(dummy_cb)
        assert rec.is_active_hearing is True
        assert rec.is_paused is False
        mock_thread.assert_called_once()

    rec.stop_continuous_listening()
    assert rec.is_active_hearing is False

    with patch("threading.Thread") as mock_thread:
        # Call with 3 arguments
        dummy_status = lambda s, m: None
        dummy_interrupt = lambda: None
        rec.start_active_hearing(dummy_cb, dummy_status, callback_on_interrupt=dummy_interrupt)
        assert rec.is_active_hearing is True
        assert rec._on_interrupt is dummy_interrupt

    rec.stop_active_hearing()
    assert rec.is_active_hearing is False


def test_interrupt_keywords_detection():
    """Verify speech barge-in interrupt keywords are reliably recognized."""
    rec = SpeechRecognizer()
    assert rec.is_interrupt_text("stop") is True
    assert rec.is_interrupt_text("Friday stop") is True
    assert rec.is_interrupt_text("please cancel that") is True
    assert rec.is_interrupt_text("shut up") is True
    assert rec.is_interrupt_text("quiet please") is True
    assert rec.is_interrupt_text("wait") is True
    assert rec.is_interrupt_text("hold on") is True

    # Normal commands must NOT trigger interrupt
    assert rec.is_interrupt_text("open whatsapp") is False
    assert rec.is_interrupt_text("play music on spotify") is False
    assert rec.is_interrupt_text("what is the time") is False


def test_pause_and_resume_listening():
    """Verify pausing and resuming state transitions."""
    rec = SpeechRecognizer()
    rec.pause_listening()
    assert rec.is_paused is True
    rec.resume_listening()
    assert rec.is_paused is False


def test_is_self_echo_delegation():
    """Verify is_self_echo identifies TTS speech."""
    tts_engine._recent_spoken.append(("opening whatsapp for you sir", 9999999999.0))
    rec = SpeechRecognizer()
    assert rec.is_self_echo("opening whatsapp for you sir") is True
    assert rec.is_self_echo("play my favorite playlist") is False
