"""Tests for HG-4: Hinglish reply bank, persona prompt, gender agreement, and sanitizer."""
from App.hinglish_replies import (
    pick_hinglish_reply,
    genderize_hinglish,
    choose_reply_language,
    localize_plan_reply,
)
from App.hinglish_persona import (
    FEW_SHOT_EXAMPLES,
    build_hinglish_messages,
    sanitize_hinglish_reply,
)
from App.conversation_engine import conversation_engine
from App.assistant_router import AssistantRouter
from App.script_normalizer import has_devanagari


def test_ring_buffer_never_repeats_back_to_back():
    picks = [pick_hinglish_reply("done") for _ in range(6)]
    for i in range(1, len(picks)):
        assert picks[i] != picks[i - 1]


def test_gender_agreement_female_and_male():
    fem = "Chrome khol rahi hoon, main samajh gayi."
    assert genderize_hinglish(fem, gender="female") == fem
    male = genderize_hinglish(fem, gender="male")
    assert "raha hoon" in male
    assert "gaya" in male


def test_choose_reply_language_modes():
    assert choose_reply_language("en", "auto") == "en"
    assert choose_reply_language("hinglish", "auto") == "hinglish"
    assert choose_reply_language("hi", "auto") == "hinglish"
    assert choose_reply_language("hinglish", "en") == "en"
    assert choose_reply_language("en", "hinglish") == "hinglish"


def test_persona_few_shots_and_sanitizer():
    assert len(FEW_SHOT_EXAMPLES) == 8
    msgs = build_hinglish_messages("kaisi ho?", history=[{"role": "user", "content": "hi"}], facts={"name": "BruceB"})
    assert msgs[0]["role"] == "system"
    assert msgs[-1]["content"] == "kaisi ho?"

    dirty = "**Ho gaya**, Sir! 😊 क्रोम खोल दिया। Sentence two here. Sentence three should be dropped."
    clean = sanitize_hinglish_reply(dirty)
    assert not has_devanagari(clean)
    assert "**" not in clean
    assert "😊" not in clean
    assert "Sentence three" not in clean


def test_conversation_engine_no_false_ram_claim_and_hinglish_fallback():
    import inspect
    src = inspect.getsource(conversation_engine.__class__)
    assert "32 gigs of RAM" not in src

    res = conversation_engine.get_hinglish_fallback("ek joke sunao")
    assert res["type"] == "JOKE"
    assert not has_devanagari(res["reply"])


def test_router_hinglish_reply_localization():
    router = AssistantRouter()
    p = router.classify_and_route("chrome kholo")
    assert p["type"] == "APP_LAUNCH"
    assert not has_devanagari(p["reply"])
    assert "khol" in p["reply"].lower() or "open" in p["reply"].lower()
