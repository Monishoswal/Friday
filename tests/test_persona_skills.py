"""
Unit Tests for Friday's 4 Core Persona Skills:
1. Flirting Skill
2. Intelligent Skill
3. Nerdy Skill
4. Savage Skill
Includes persona mode switching, zero-latency local dialogue, and Groq persona mapping.
"""
import os
import sys
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from conversation_engine import conversation_engine
from assistant_router import assistant_router
from groq_client import groq_client, PERSONA_PROMPTS


@pytest.fixture(autouse=True)
def reset_persona():
    conversation_engine.set_persona("default")
    yield
    conversation_engine.set_persona("default")


# ==========================================
# 1. Flirting Skill Tests
# ==========================================
def test_flirting_direct_prompts():
    prompts = [
        "flirt with me",
        "say something sweet",
        "give me a compliment",
        "you look gorgeous today",
        "do you love me",
        "will you be my girlfriend",
        "rizz me up",
        "hit on me"
    ]
    for p in prompts:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] == "FLIRT", f"Failed on prompt: {p}"
        assert len(plan["reply"]) > 10
        assert "Flirt" in plan["title"] or "💖" in plan.get("icon", "")


# ==========================================
# 2. Intelligent Skill Tests
# ==========================================
def test_intelligent_direct_prompts():
    prompts = [
        "be intelligent",
        "say something intelligent",
        "give me an intelligent insight",
        "think smart",
        "give me some wisdom",
        "teach me something deep",
        "philosophical thought",
        "what is entropy",
        "what is occam's razor",
        "explain the fermi paradox"
    ]
    for p in prompts:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] == "INTELLIGENT", f"Failed on prompt: {p}"
        assert len(plan["reply"]) > 15
        assert "Genius" in plan["title"] or "🧠" in plan.get("icon", "")


# ==========================================
# 3. Nerdy Skill Tests
# ==========================================
def test_nerdy_direct_prompts():
    prompts = [
        "be nerdy",
        "say something nerdy",
        "geek out",
        "nerd out",
        "give me a nerd fact",
        "geek trivia",
        "tell me a sci-fi quote",
        "talk nerdy to me",
        "may the force be with you",
        "it's over 9000",
        "what is the matrix"
    ]
    for p in prompts:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] == "NERDY", f"Failed on prompt: {p}"
        assert len(plan["reply"]) > 15
        assert "Nerdy" in plan["title"] or "🤓" in plan.get("icon", "")


# ==========================================
# 4. Savage Skill Tests
# ==========================================
def test_savage_direct_prompts():
    prompts = [
        "roast me",
        "be savage",
        "say something savage",
        "give me a roast",
        "burn me",
        "destroy me",
        "don't hold back",
        "i am so lazy today",
        "you are dumb"
    ]
    for p in prompts:
        plan = assistant_router.classify_and_route(p)
        assert plan["type"] == "SAVAGE", f"Failed on prompt: {p}"
        assert len(plan["reply"]) > 10
        assert "Savage" in plan["title"] or "Roast" in plan["title"] or "🔥" in plan.get("icon", "")


# ==========================================
# 5. Persona Mode Switching Tests
# ==========================================
def test_persona_mode_switches():
    # Flirting mode switch
    p1 = assistant_router.classify_and_route("switch to flirting mode")
    assert p1["type"] == "PERSONA_MODE"
    assert p1["persona"] == "flirting"
    assert conversation_engine.active_persona == "flirting"

    # Intelligent mode switch
    p2 = assistant_router.classify_and_route("switch to intelligent mode")
    assert p2["type"] == "PERSONA_MODE"
    assert p2["persona"] == "intelligent"
    assert conversation_engine.active_persona == "intelligent"

    # Nerdy mode switch
    p3 = assistant_router.classify_and_route("switch to nerdy mode")
    assert p3["type"] == "PERSONA_MODE"
    assert p3["persona"] == "nerdy"
    assert conversation_engine.active_persona == "nerdy"

    # Savage mode switch
    p4 = assistant_router.classify_and_route("switch to savage mode")
    assert p4["type"] == "PERSONA_MODE"
    assert p4["persona"] == "savage"
    assert conversation_engine.active_persona == "savage"

    # Reset to default mode
    p5 = assistant_router.classify_and_route("reset mode")
    assert p5["type"] == "PERSONA_MODE"
    assert p5["persona"] == "default"
    assert conversation_engine.active_persona == "default"


def test_persona_mode_deactivations():
    # Flirting deactivations (including user voice cases)
    deactivation_prompts = [
        "stop flirting",
        "stop flirting with me",
        "Stop flirting with me, you're very bad at it.",
        "stop flirting with you are bad with it",
        "don't flirt with me",
        "no more flirting",
        "quit flirting",
        "disable flirting mode",
        "turn off flirting"
    ]
    for prompt in deactivation_prompts:
        conversation_engine.set_persona("flirting")
        plan = assistant_router.classify_and_route(prompt)
        assert plan["type"] == "PERSONA_MODE", f"Failed on prompt {prompt}: got {plan.get('type')}"
        assert plan["persona"] == "default"
        assert conversation_engine.active_persona == "default"
        assert "disabled" in plan["reply"].lower() or "restored" in plan["reply"].lower()

    # Savage & roasting deactivations
    for prompt in ["stop roasting", "stop savage mode", "disable savage mode", "turn off savage"]:
        conversation_engine.set_persona("savage")
        plan = assistant_router.classify_and_route(prompt)
        assert plan["type"] == "PERSONA_MODE", f"Failed on prompt {prompt}: got {plan.get('type')}"
        assert plan["persona"] == "default"
        assert conversation_engine.active_persona == "default"

    # Nerdy & intelligent deactivations
    for prompt in ["stop nerdy mode", "disable nerdy mode", "turn off intelligent mode"]:
        conversation_engine.set_persona("nerdy")
        plan = assistant_router.classify_and_route(prompt)
        assert plan["type"] == "PERSONA_MODE"
        assert plan["persona"] == "default"
        assert conversation_engine.active_persona == "default"


def test_app_close_excludes_persona_keywords():
    from app_launcher import app_launcher

    # Ensure router never routes persona stop commands to APP_CLOSE
    plan = assistant_router.classify_and_route("stop flirting")
    assert plan["type"] != "APP_CLOSE"

    plan2 = assistant_router.classify_and_route("stop savage mode")
    assert plan2["type"] != "APP_CLOSE"

    # Ensure app_launcher rejects persona keywords safely without taskkill
    ok, name, msg = app_launcher.close_app("flirting")
    assert not ok
    assert "persona" in msg.lower()


# ==========================================
# 6. Active Persona Fallback Tests
# ==========================================
def test_active_persona_fallbacks():
    # When flirting mode is active
    conversation_engine.set_persona("flirting")
    fb_flirt = conversation_engine.get_friendly_fallback("random unknown chat")
    assert fb_flirt["type"] == "FLIRT"
    assert "💖" in fb_flirt["icon"]

    # When intelligent mode is active
    conversation_engine.set_persona("intelligent")
    fb_intel = conversation_engine.get_friendly_fallback("random unknown chat")
    assert fb_intel["type"] == "INTELLIGENT"
    assert "🧠" in fb_intel["icon"]

    # When nerdy mode is active
    conversation_engine.set_persona("nerdy")
    fb_nerd = conversation_engine.get_friendly_fallback("random unknown chat")
    assert fb_nerd["type"] == "NERDY"
    assert "🤓" in fb_nerd["icon"]

    # When savage mode is active
    conversation_engine.set_persona("savage")
    fb_savage = conversation_engine.get_friendly_fallback("random unknown chat")
    assert fb_savage["type"] == "SAVAGE"
    assert "🔥" in fb_savage["icon"]


# ==========================================
# 7. Groq Persona Prompts Verification
# ==========================================
def test_groq_persona_prompts_configured():
    assert "flirting" in PERSONA_PROMPTS
    assert "intelligent" in PERSONA_PROMPTS
    assert "nerdy" in PERSONA_PROMPTS
    assert "savage" in PERSONA_PROMPTS
    assert "default" in PERSONA_PROMPTS

    assert "Flirting" in PERSONA_PROMPTS["flirting"]
    assert "Intelligent" in PERSONA_PROMPTS["intelligent"]
    assert "Nerdy" in PERSONA_PROMPTS["nerdy"]
    assert "Savage" in PERSONA_PROMPTS["savage"]
