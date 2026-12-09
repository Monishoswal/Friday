"""Tests for HG-6: Language switches, edge cases, and final regression."""
from unittest.mock import patch

from App.assistant_router import AssistantRouter
from App.hinglish_normalizer import normalize_hinglish
from App.script_normalizer import has_devanagari


def test_voice_and_text_language_switches():
    router = AssistantRouter()
    saved = []

    def fake_set(k, v):
        saved.append((k, v))

    with patch("App.assistant_router.set_config_val", side_effect=fake_set):
        p1 = router.classify_and_route("Hinglish mein bolo")
        assert p1["title"] == "Language: Hinglish"
        assert "hinglish" in p1["reply"].lower()

        p2 = router.classify_and_route("English mein baat karo")
        assert p2["title"] == "Language: English"
        assert "english" in p2["reply"].lower()

        p3 = router.classify_and_route("language auto kar do")
        assert p3["title"] == "Language: Auto"
        assert "mirror" in p3["reply"].lower()

    assert saved == [
        ("language_mode", "hinglish"),
        ("language_mode", "en"),
        ("language_mode", "auto"),
    ]


def test_edge_cases_empty_mixed_long_rapid():
    # Empty / whitespace
    assert normalize_hinglish("")["canonical_en"] == ""
    assert normalize_hinglish("   ")["canonical_en"] == ""

    # Mixed Devanagari + Roman + English
    res_mix = normalize_hinglish("क्रोम open karo please")
    assert res_mix["lang"] == "hi"
    assert not has_devanagari(res_mix["text_roman"])
    assert res_mix["canonical_en"] == "open chrome"

    # Very long text (>500 chars) does not crash or hang
    long_txt = " ".join(["yaar"] * 120) + " chrome kholo"
    res_long = normalize_hinglish(long_txt)
    assert res_long["canonical_en"] == "open chrome"

    # Rapid switching
    router = AssistantRouter()
    assert router.classify_and_route("open chrome")["type"] == "APP_LAUNCH"
    assert router.classify_and_route("volume 40 kar do")["type"] == "VOLUME_SET"
    assert router.classify_and_route("what time is it")["type"] == "TIME"
    assert router.classify_and_route("क्रोम खोलो")["type"] == "APP_LAUNCH"
