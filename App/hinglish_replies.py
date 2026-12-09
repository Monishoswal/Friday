"""HG-4: Hinglish reply bank with ring-buffer rotation, gender agreement, and plan localization."""
import datetime
import re
from collections import deque
from typing import Any, Deque, Dict, List, Optional

_RECENT_BY_FAMILY: Dict[str, Deque[str]] = {}

REPLY_BANK: Dict[str, List[str]] = {
    "done": [
        "Ho gaya, Sir.",
        "Kar diya.",
        "Ye lo, ho gaya.",
        "Done, Sir.",
        "Kaam ho gaya, BruceB.",
    ],
    "opening": [
        "{target} khol rahi hoon.",
        "Abhi kholti hoon, Sir.",
        "{target} khul gaya.",
        "Lo, {target} open kar diya.",
    ],
    "closing": [
        "{target} band kar rahi hoon.",
        "{target} close kar diya, Sir.",
        "Band kar diya.",
        "Ho gaya, {target} band.",
    ],
    "volume": [
        "Volume {level} kar diya.",
        "Awaaz adjust kar di, Sir.",
        "Volume set ho gaya.",
        "Done, awaaz update kar di.",
    ],
    "brightness": [
        "Brightness {level} kar di, Sir.",
        "Screen light adjust kar di.",
        "Ho gaya, brightness set kar di.",
        "Brightness update kar di, Sir.",
    ],
    "timer": [
        "{duration} ka timer laga diya.",
        "Timer set ho gaya, Sir.",
        "Done, {duration} baad bata dungi.",
        "Timer start kar diya, Sir.",
    ],
    "timer_done": [
        "Timer khatam, Sir.",
        "Time up ho gaya, Sir.",
        "Timer poora ho gaya.",
        "Lo, timer baj gaya, Sir.",
    ],
    "music_play": [
        "Music chala rahi hoon, Sir.",
        "Gaana play kar diya.",
        "Abhi bajati hoon.",
        "Lo, music start ho gaya.",
    ],
    "music_pause": [
        "Music rok diya, Sir.",
        "Gaana pause kar diya.",
        "Band kar diya music.",
        "Pause ho gaya, Sir.",
    ],
    "battery": [
        "Battery abhi {pct} percent hai, Sir.",
        "Laptop mein {pct} percent battery bachi hai.",
        "Abhi {pct} percent charge hai.",
        "{pct} percent battery bachi hai, Sir.",
    ],
    "screenshot": [
        "Screenshot le liya, Sir.",
        "Screen capture kar liya.",
        "Ho gaya, screenshot save kar diya.",
        "Ye lo, screenshot le liya.",
    ],
    "not_found": [
        "Mujhe wo app nahi mila. Naam phir se bataoge?",
        "Ye app system pe nahi mil raha, Sir.",
        "Nahi mila mujhe, ek baar naam check karein?",
        "Wo app nahi mila, Sir.",
    ],
    "not_understood": [
        "Samajh nahi aaya, Sir. Ek baar phir se bolo?",
        "Thoda clearly bolo na, Sir.",
        "Ye samajh nahi aaya mujhe.",
        "Phir se bolna, Sir?",
    ],
    "confirm": [
        "Pakka band karna hai, Sir?",
        "Sure ho na? Haan ya nahi bolo.",
        "Confirm kar do, Sir — karun ya rehne doon?",
        "Sach mein karna hai, Sir?",
    ],
    "cancelled": [
        "Theek hai, nahi kar rahi.",
        "Chhod diya, Sir.",
        "Okay, cancel kar diya.",
        "Rehne diya, Sir.",
    ],
    "greeting_morning": [
        "Good morning, Sir! Aaj kya plan hai?",
        "Subah bakhair, BruceB! Bataiye aaj kya karna hai?",
        "Good morning! Ready hoon Sir, bolo.",
        "Morning Sir, main sun rahi hoon.",
    ],
    "greeting_afternoon": [
        "Good afternoon, Sir! Kaise ho?",
        "Hello BruceB, kya kaam hai aaj?",
        "Afternoon Sir, bataiye kya madad karun?",
        "Hey Sir, main ready hoon.",
    ],
    "greeting_evening": [
        "Good evening, Sir! Din kaisa raha?",
        "Evening BruceB! Kya chal raha hai?",
        "Hello Sir, sham ko kya plan hai?",
        "Good evening! Bolo kya karna hai.",
    ],
    "thanks": [
        "Koi baat nahi, Sir!",
        "Anytime, BruceB!",
        "Khushi hui help karke.",
        "Welcome, Sir!",
    ],
    "small_talk": [
        "Main ekdum mast hoon, Sir! Aap batao?",
        "Sab badhiya chal raha hai, BruceB. Aaj kya kaam hai?",
        "Main yahin hoon Sir, bilkul ready.",
        "Mast hoon! Tum sunao kya chal raha hai?",
    ],
    "goodbye": [
        "Bye Sir, phir milte hain!",
        "Take care Sir, jab chaho bula lena.",
        "Alvida BruceB, apna dhyan rakhna.",
        "Chalti hoon Sir, milte hain.",
    ],
    "error": [
        "Mujhe samajh nahi aaya, Sir. Phir se bolo?",
        "Kuch gadbad ho gayi, ek baar phir try karein?",
        "Ye kaam abhi nahi ho paaya, Sir.",
        "Thoda issue aa gaya, Sir.",
    ],
    "waiting": [
        "Ek second, Sir...",
        "Abhi dekh rahi hoon.",
        "Ruko, check kar rahi hoon.",
        "Bas ek pal, Sir.",
    ],
    "groq_limit": [
        "Internet nahi chal raha, local mode mein hoon.",
        "Cloud limit ho gayi, abhi offline jawab de rahi hoon.",
        "Abhi local mode pe hoon, Sir.",
        "Network slow hai, local dimaag use kar rahi hoon.",
    ],
}

_FEMALE_TO_MALE = [
    (r"\brahi hoon\b", "raha hoon"),
    (r"\brahi\b", "raha"),
    (r"\bkholti hoon\b", "kholta hoon"),
    (r"\bbajati hoon\b", "bajata hoon"),
    (r"\bchalti hoon\b", "chalta hoon"),
    (r"\bdungi\b", "dunga"),
    (r"\bkarungi\b", "karunga"),
    (r"\bgayi\b", "gaya"),
    (r"\bsakti hoon\b", "sakta hoon"),
]


def genderize_hinglish(text: str, gender: str = "female") -> str:
    """Adjust first-person Hindi verb forms for 'female' (default) or 'male'."""
    if not text or str(gender).lower() != "male":
        return text
    out = text
    for pat, repl in _FEMALE_TO_MALE:
        out = re.sub(pat, repl, out)
    return out


def pick_hinglish_reply(family: str, gender: str = "female", **kwargs: Any) -> str:
    """Pick a variant from REPLY_BANK without repeating recent picks."""
    options = REPLY_BANK.get(family) or REPLY_BANK["done"]
    recent = _RECENT_BY_FAMILY.setdefault(family, deque(maxlen=max(1, len(options) - 1)))
    candidates = [opt for opt in options if opt not in recent] or list(options)
    chosen = candidates[0]
    recent.append(chosen)
    try:
        rendered = chosen.format(**kwargs)
    except Exception:
        rendered = chosen
    return genderize_hinglish(rendered, gender=gender)


def choose_reply_language(user_lang: str, language_mode: str = "auto") -> str:
    """Decide reply language ('en' or 'hinglish') from user_lang and config language_mode."""
    mode = (language_mode or "auto").lower()
    if mode == "en":
        return "en"
    if mode == "hinglish":
        return "hinglish"
    return "hinglish" if user_lang in ("hinglish", "hi") else "en"


def _greeting_family_for_hour(hour: Optional[int] = None) -> str:
    h = datetime.datetime.now().hour if hour is None else hour
    if h < 12:
        return "greeting_morning"
    if h < 17:
        return "greeting_afternoon"
    return "greeting_evening"


def localize_plan_reply(plan: Dict[str, Any], reply_lang: str, gender: str = "female") -> Dict[str, Any]:
    """Localize deterministic ActionPlan reply to natural Hinglish when reply_lang == 'hinglish'."""
    if not isinstance(plan, dict) or reply_lang != "hinglish":
        return plan

    ptype = str(plan.get("type", ""))
    if ptype == "APP_LAUNCH":
        target = plan.get("display_name") or plan.get("app_query") or "App"
        plan["reply"] = pick_hinglish_reply("opening", gender=gender, target=str(target).title())
    elif ptype == "APP_CLOSE":
        target = plan.get("app_query") or "App"
        plan["reply"] = pick_hinglish_reply("closing", gender=gender, target=str(target).title())
    elif ptype in ("VOLUME_SET", "VOLUME_UP", "VOLUME_DOWN", "VOLUME_MUTE", "VOLUME_UNMUTE"):
        lvl = plan.get("level") or plan.get("volume") or "adjust"
        plan["reply"] = pick_hinglish_reply("volume", gender=gender, level=lvl)
    elif ptype in ("BRIGHTNESS_SET", "BRIGHTNESS_UP", "BRIGHTNESS_DOWN"):
        lvl = plan.get("level") or "adjust"
        plan["reply"] = pick_hinglish_reply("brightness", gender=gender, level=lvl)
    elif ptype == "TIMER":
        dur = plan.get("duration_str") or f"{plan.get('minutes', 5)} minute"
        plan["reply"] = pick_hinglish_reply("timer", gender=gender, duration=dur)
    elif ptype == "SPOTIFY_PLAY":
        plan["reply"] = pick_hinglish_reply("music_play", gender=gender)
    elif ptype == "SPOTIFY_CONTROL":
        act = str(plan.get("action", "")).lower()
        if act in ("pause", "stop"):
            plan["reply"] = pick_hinglish_reply("music_pause", gender=gender)
        else:
            plan["reply"] = pick_hinglish_reply("done", gender=gender)
    elif ptype == "SCREENSHOT":
        plan["reply"] = pick_hinglish_reply("screenshot", gender=gender)
    elif ptype == "GREETING":
        plan["reply"] = pick_hinglish_reply(_greeting_family_for_hour(), gender=gender)
    elif ptype == "STOP":
        plan["reply"] = pick_hinglish_reply("cancelled", gender=gender)
    elif plan.get("reply"):
        plan["reply"] = genderize_hinglish(str(plan["reply"]), gender=gender)

    return plan
