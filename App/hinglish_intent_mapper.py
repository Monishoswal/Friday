"""HG-3: Hinglish confirmation parser, entity tie-breaker, and schema-validated LLM intent mapper."""
import json
import re
from typing import Any, Dict, List, Optional

from hinglish_lexicon import CONFIRM_WORDS, DENY_WORDS

ALLOWED_INTENTS = {
    "open_app",
    "close_app",
    "play_music",
    "pause_music",
    "next_track",
    "previous_track",
    "volume_set",
    "volume_up",
    "volume_down",
    "mute",
    "timer",
    "alarm",
    "screenshot",
    "battery_status",
    "weather",
    "time",
    "read_screen",
    "coding_mode",
    "night_mode",
    "take_note",
    "chat",
}

_SYSTEM_INTENT_PROMPT = (
    "You are an intent classifier for a Windows desktop assistant named Friday. "
    "The user speaks Hinglish (Hindi in Roman script + English). "
    "Return ONLY valid JSON with keys: intent, args, confidence, needs_confirmation. "
    f"Allowed intents: {sorted(ALLOWED_INTENTS)}. "
    "confidence is a float 0.0-1.0. needs_confirmation is bool (true for destructive/send/power actions). "
    "Do not include any markdown or explanation."
)


def parse_hinglish_confirmation(text: str) -> Optional[bool]:
    """Return True for Hinglish yes, False for Hinglish no, or None if not a confirmation reply."""
    clean = re.sub(r"[?!.,\"']+", " ", (text or "").strip().lower()).strip()
    if not clean:
        return None
    if clean in CONFIRM_WORDS:
        return True
    if clean in DENY_WORDS:
        return False
    toks = set(clean.split())
    if toks & CONFIRM_WORDS and not (toks & DENY_WORDS):
        return True
    if toks & DENY_WORDS and not (toks & CONFIRM_WORDS):
        return False
    return None


def resolve_entity_match(
    query: str,
    candidates: List[str],
    cutoff: int = 80,
    tie_gap: int = 5,
) -> Dict[str, Any]:
    """Resolve an app/contact/folder name with rapidfuzz, flagging close ties."""
    q = (query or "").strip()
    if not q or not candidates:
        return {"status": "none"}
    try:
        from rapidfuzz import fuzz, process
    except ImportError:
        for c in candidates:
            if c.lower() == q.lower():
                return {"status": "unique", "match": c}
        return {"status": "none"}

    results = process.extract(q.lower(), [c.lower() for c in candidates], scorer=fuzz.ratio, limit=2)
    if not results:
        return {"status": "none"}

    _, best_score, best_idx = results[0]
    if best_score < cutoff:
        return {"status": "none"}

    if len(results) >= 2:
        _, second_score, second_idx = results[1]
        if second_score >= cutoff and (best_score - second_score) < tie_gap:
            return {
                "status": "tie",
                "options": [candidates[best_idx], candidates[second_idx]],
            }

    return {"status": "unique", "match": candidates[best_idx]}


def validate_intent_payload(raw_json: str) -> Optional[Dict[str, Any]]:
    """Strictly validate LLM JSON output against schema and confidence >= 0.7."""
    if not raw_json:
        return None
    txt = raw_json.strip()
    if txt.startswith("```"):
        txt = re.sub(r"^```(?:json)?\s*|\s*```$", "", txt, flags=re.IGNORECASE | re.DOTALL).strip()
    try:
        data = json.loads(txt)
    except Exception:
        return None
    if not isinstance(data, dict):
        return None

    intent = str(data.get("intent", "")).strip()
    args = data.get("args", {})
    confidence = data.get("confidence", 0.0)
    needs_conf = data.get("needs_confirmation", False)

    if intent not in ALLOWED_INTENTS:
        return None
    if not isinstance(args, dict):
        return None
    if not isinstance(needs_conf, bool):
        return None
    try:
        conf_val = float(confidence)
    except Exception:
        return None
    if conf_val < 0.7:
        return None

    return {
        "intent": intent,
        "args": args,
        "confidence": conf_val,
        "needs_confirmation": needs_conf,
    }


def intent_payload_to_canonical(payload: Dict[str, Any]) -> Optional[str]:
    """Convert a validated LLM intent payload into a canonical English command string."""
    intent = payload["intent"]
    args = payload.get("args") or {}
    if intent == "open_app" and args.get("app"):
        return f"open {str(args['app']).strip()}"
    if intent == "close_app" and args.get("app"):
        return f"close {str(args['app']).strip()}"
    if intent == "play_music":
        return "play music"
    if intent == "pause_music":
        return "pause music"
    if intent == "next_track":
        return "next track"
    if intent == "previous_track":
        return "previous track"
    if intent == "volume_set" and args.get("level") is not None:
        return f"set volume to {int(args['level'])}"
    if intent == "volume_up":
        return "increase volume"
    if intent == "volume_down":
        return "decrease volume"
    if intent == "mute":
        return "mute volume"
    if intent == "timer" and args.get("minutes"):
        return f"set a timer for {int(args['minutes'])} minutes"
    if intent == "alarm" and args.get("time"):
        return f"set an alarm for {str(args['time']).strip()}"
    if intent == "screenshot":
        return "take a screenshot"
    if intent == "battery_status":
        return "battery status"
    if intent == "weather":
        return "weather today"
    if intent == "time":
        return "what time is it"
    if intent == "read_screen":
        return "read my screen"
    if intent == "coding_mode":
        return "coding mode"
    if intent == "night_mode":
        return "night mode"
    if intent == "take_note" and args.get("text"):
        return f"take a note {str(args['text']).strip()}"
    return None


def map_hinglish_intent_with_llm(raw_text: str, timeout_s: float = 6.0) -> Optional[Dict[str, Any]]:
    """Fallback-only LLM intent mapper (1 call max, 6s timeout, schema-validated)."""
    prompt = f"{_SYSTEM_INTENT_PROMPT}\nUser utterance: {raw_text}"
    raw_resp = None

    try:
        from groq_client import groq_client
        if groq_client.is_enabled():
            if hasattr(groq_client, "complete_json"):
                raw_resp = groq_client.complete_json(prompt, timeout=timeout_s)
            elif hasattr(groq_client, "chat"):
                raw_resp = groq_client.chat(prompt, persona="default")
    except Exception:
        raw_resp = None

    if not raw_resp:
        try:
            from llm_router import llm_router
            if llm_router.is_enabled() and hasattr(llm_router, "generate_raw"):
                raw_resp = llm_router.generate_raw(prompt, timeout=timeout_s)
        except Exception:
            raw_resp = None

    if not raw_resp or not isinstance(raw_resp, str):
        return None
    return validate_intent_payload(raw_resp)
