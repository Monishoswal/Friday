"""Tests for HG-5: Hinglish TTS Option B (phonetic respelling + clean_text_for_speech)."""
from App.tts_engine import TTSEngine
from App.hinglish_lexicon import respell_hinglish_for_tts
from App.config import DEFAULT_CONFIG


def test_clean_text_for_speech_preserves_devanagari_and_strips_emojis():
    tts = TTSEngine()
    out = tts.clean_text_for_speech("नमस्ते Friday 😊 **Chrome** khol rahi hoon!")
    assert "नमस्ते" in out
    assert "😊" not in out
    assert "**" not in out


def test_respell_hinglish_for_tts():
    res = respell_hinglish_for_tts("Chrome khol rahi hoon, Sir.")
    assert "kho-l" in res
    assert "ruh-hee" in res
    assert "Chrome" in res


def test_default_config_has_tts_hinglish_mode():
    assert DEFAULT_CONFIG.get("tts_hinglish_mode") == "hindi_voice"
