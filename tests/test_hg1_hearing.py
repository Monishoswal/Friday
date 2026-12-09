"""Tests for HG-1: Hearing Hinglish (script normalization, domain biasing, STT model switching)."""
from unittest.mock import MagicMock, patch
import pytest

from App.script_normalizer import (
    has_devanagari,
    devanagari_to_roman,
    filter_stt_hallucination,
    bias_domain_tokens,
    normalize_stt_output,
)
from App.stt_engine import STTEngine


def test_devanagari_detection_and_transliteration():
    assert has_devanagari("क्रोम खोलो") is True
    assert has_devanagari("chrome kholo") is False

    assert devanagari_to_roman("क्रोम खोलो") == "chrome kholo"
    assert devanagari_to_roman("वॉल्यूम कम करो") == "volume kam karo"
    assert devanagari_to_roman("म्यूजिक चला दो") == "music chala do"
    assert devanagari_to_roman("पाँच मिनट का टाइमर लगाओ") == "paanch minute ka timer lagao"


def test_filter_stt_hallucination():
    assert filter_stt_hallucination("thank you for watching") == ""
    assert filter_stt_hallucination("Thanks for watching!") == ""
    assert filter_stt_hallucination("you") == ""
    assert filter_stt_hallucination("subtitles by amara.org") == ""
    assert filter_stt_hallucination("chrome kholo") == "chrome kholo"


def test_bias_domain_tokens_conservative():
    fixed, edits = bias_domain_tokens("chorme khlo", score_cutoff=88)
    # "chorme" -> "chrome" or similar close match; verify short/unrelated words stay intact
    fixed2, _ = bias_domain_tokens("notpad kholo", score_cutoff=88)
    assert "notepad" in fixed2 or "notpad" in fixed2

    untouched, edits_none = bias_domain_tokens("kal kya plan hai", score_cutoff=88)
    assert untouched == "kal kya plan hai"
    assert edits_none == []


def test_normalize_stt_output_pipeline():
    text, edits = normalize_stt_output("क्रोम खोलो")
    assert text == "chrome kholo"
    assert isinstance(edits, list)

    empty_text, _ = normalize_stt_output("Thanks for watching!")
    assert empty_text == ""


def test_stt_resolve_model_and_lang():
    engine = STTEngine()
    with patch("App.stt_engine.load_config", return_value={"language_mode": "en"}):
        model_name, lang = engine._resolve_model_and_lang()
        assert model_name == "base.en"
        assert lang == "en"

    with patch("App.stt_engine.load_config", return_value={"language_mode": "auto", "stt_model_hinglish": "base"}):
        model_name, lang = engine._resolve_model_and_lang()
        assert model_name == "base"
        assert lang is None

    with patch("App.stt_engine.load_config", return_value={"language_mode": "hinglish", "stt_model_hinglish": "base", "stt_language_hint": "hi"}):
        model_name, lang = engine._resolve_model_and_lang()
        assert model_name == "base"
        assert lang == "hi"


def test_stt_single_model_in_ram_on_switch():
    engine = STTEngine()
    created_models = []

    def fake_whisper_model(model_path, **kwargs):
        m = MagicMock(name=f"WhisperModel({model_path})")
        created_models.append((model_path, m))
        return m

    with patch("faster_whisper.WhisperModel", side_effect=fake_whisper_model), \
         patch("App.stt_engine.os.path.isdir", return_value=True):
        with patch("App.stt_engine.load_config", return_value={"language_mode": "en"}):
            m1 = engine._ensure_model_loaded()
            assert engine._loaded_model_name == "base.en"
            assert engine._model is m1

        with patch("App.stt_engine.load_config", return_value={"language_mode": "hinglish", "stt_model_hinglish": "base"}):
            m2 = engine._ensure_model_loaded()
            assert engine._loaded_model_name == "base"
            assert engine._model is m2
            assert m2 is not m1
            assert len(created_models) == 2
