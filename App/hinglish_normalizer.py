"""Hinglish normalizer for HG-2: converts Hinglish/Devanagari into canonical English commands.

Outputs a structured dict:
{text_roman, canonical_en, lang, negated, is_question, needs_confirmation, confidence, matched_rules}
"""
import re
from typing import Dict, List, Optional, Tuple

from script_normalizer import devanagari_to_roman, has_devanagari
from lang_detect import detect_language
from hinglish_lexicon import (
    FILLERS_AND_ADDRESS,
    VARIANT_TO_CANONICAL,
    NUMBER_WORDS,
    UNIT_WORDS,
    NEGATION_WORDS,
    NEGATION_PHRASES,
    ABILITY_QUESTION_MARKERS,
    DANGEROUS_CANONICALS,
)

# App name aliases -> canonical English app name
_APP_ALIASES: Dict[str, str] = {
    "chrome": "chrome",
    "google": "chrome",
    "notepad": "notepad",
    "spotify": "spotify",
    "vscode": "vscode",
    "vs code": "vscode",
    "code": "vscode",
    "calculator": "calculator",
    "calc": "calculator",
    "edge": "edge",
    "youtube": "youtube",
    "downloads": "downloads",
    "download": "downloads",
}

_CHAT_MARKERS: Tuple[str, ...] = (
    "kaisi ho", "kaise ho", "kya haal", "haal chaal", "neend aa rahi",
    "thak gaya", "thak gayi", "tumhara naam", "tum kaun ho", "kaun ho tum",
    "thank you", "shukriya", "thanks", "bohot smart", "smart ho",
    "aaj ka din", "good morning", "good night", "good evening",
    "bore ho raha", "bhook lagi", "khana khaya", "hello", "hi friday", "hey friday",
    "kya kar rahi ho", "kya chal raha", "mast", "badhiya", "miss you", "love you",
    "bye", "alvida", "chalta hoon", "sone ja raha",
)


def _collapse_variants(tokens: List[str]) -> List[str]:
    return [VARIANT_TO_CANONICAL.get(t, t) for t in tokens]


def _normalize_numbers_and_time(text: str) -> Tuple[str, List[str]]:
    """Normalize Hindi number words and colloquial time phrases; disambiguate 'do'."""
    rules: List[str] = []
    out = text

    # Compound time phrases first
    def _sawa_baje(m: re.Match) -> str:
        word = m.group(1)
        num = int(NUMBER_WORDS.get(word, word)) if (word in NUMBER_WORDS or word.isdigit()) else None
        if num is not None:
            rules.append("time_sawa")
            return f"{num}:15"
        return m.group(0)

    def _paun_baje(m: re.Match) -> str:
        word = m.group(1)
        num = int(NUMBER_WORDS.get(word, word)) if (word in NUMBER_WORDS or word.isdigit()) else None
        if num is not None:
            rules.append("time_paun")
            prev_h = 12 if num == 1 else num - 1
            return f"{prev_h}:45"
        return m.group(0)

    def _saadhe_baje(m: re.Match) -> str:
        word = m.group(1)
        num = int(NUMBER_WORDS.get(word, word)) if (word in NUMBER_WORDS or word.isdigit()) else None
        if num is not None:
            rules.append("time_saadhe")
            return f"{num}:30"
        return m.group(0)

    out = re.sub(r"\bsawa\s+(\w+)\s+baje\b", _sawa_baje, out)
    out = re.sub(r"\bpaun\s+(\w+)\s+baje\b", _paun_baje, out)
    out = re.sub(r"\bsaadhe\s+(\w+)\s+baje\b", _saadhe_baje, out)

    if re.search(r"\bdedh\s+ghante?\b", out):
        out = re.sub(r"\bdedh\s+ghante?\b", "1 hour 30 minutes", out)
        rules.append("duration_dedh")
    if re.search(r"\bdhai\s+ghante?\b", out):
        out = re.sub(r"\bdhai\s+ghante?\b", "2 hours 30 minutes", out)
        rules.append("duration_dhai")
    if re.search(r"\baadha\s+ghante?\b", out):
        out = re.sub(r"\baadha\s+ghante?\b", "30 minutes", out)
        rules.append("duration_aadha")

    # Token-level number replacement with 'do' disambiguation
    toks = out.split()
    new_toks: List[str] = []
    for i, tok in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if tok == "do":
            if nxt in UNIT_WORDS:
                new_toks.append("2")
                rules.append("num_do_unit")
            else:
                new_toks.append("do")
        elif tok in NUMBER_WORDS:
            val = NUMBER_WORDS[tok]
            new_toks.append(str(int(val)) if val == int(val) else str(val))
            rules.append(f"num_{tok}")
        else:
            new_toks.append(tok)

    return " ".join(new_toks), rules


def _detect_negation(norm_text: str, raw_lower: str) -> bool:
    # "ye nahi doosra wala" means "not this, the other one" (selection, not negation)
    if re.search(r"\b(dusra|doosra)\s+wala\b", norm_text):
        return False
    for p in NEGATION_PHRASES:
        pat = rf"\b{re.escape(p)}\b"
        if re.search(pat, norm_text) or re.search(pat, raw_lower):
            return True
    toks = set(norm_text.split())
    if toks & NEGATION_WORDS:
        return True
    if re.search(r"\bna\s+(kholo|karo|chalao|bhejo|band|lagao)\b", norm_text):
        return True
    return False


def _detect_question(norm_text: str, raw_text: str) -> bool:
    if "?" in raw_text:
        return True
    q_words = {"kya", "kaun", "kaise", "kab", "kahan", "kyun", "kitna", "kitni", "kitne"}
    toks = set(norm_text.split())
    if toks & q_words:
        return True
    if any(m in norm_text for m in ABILITY_QUESTION_MARKERS):
        return True
    return False


def _extract_duration_phrase(norm_text: str) -> Optional[str]:
    m_hm = re.search(r"\b(\d+)\s+hours?\s+(\d+)\s+minutes?\b", norm_text)
    if m_hm:
        h, mins = int(m_hm.group(1)), int(m_hm.group(2))
        h_u = "hour" if h == 1 else "hours"
        return f"{h} {h_u} {mins} minutes"
    m_min = re.search(r"\b(\d+)\s+(minute|minutes|min|mins)\b", norm_text)
    if m_min:
        n = int(m_min.group(1))
        return f"{n} {'minute' if n == 1 else 'minutes'}"
    m_sec = re.search(r"\b(\d+)\s+(second|seconds|sec|secs)\b", norm_text)
    if m_sec:
        n = int(m_sec.group(1))
        return f"{n} {'second' if n == 1 else 'seconds'}"
    m_hr = re.search(r"\b(\d+)\s+(ghante|ghanta|hour|hours)\b", norm_text)
    if m_hr:
        n = int(m_hr.group(1))
        return f"{n} {'hour' if n == 1 else 'hours'}"
    return None


def _map_to_canonical_en(norm_text: str, is_question: bool, negated: bool) -> Tuple[str, float, List[str]]:
    """Map normalized Hinglish text to a canonical English command."""
    rules: List[str] = []

    if negated:
        return "none", 0.95, ["negation_guard"]

    # Compound: "notepad mein <msg> likho" or "notepad kholo aur usme <msg> likho"
    m_note_type = re.search(r"\bnotepad\b.*?\b(?:mein|usme|me)\s+(.+?)\s+(?:likho|type)\b", norm_text)
    if m_note_type:
        typed = m_note_type.group(1).strip()
        return f"open notepad and type {typed}", 0.95, ["compound_notepad_type"]

    # Dangerous / Tier-1 commands (must confirm)
    if re.search(r"\b(laptop|pc|system|computer)\s+band\b|\bshutdown\b|\bband kar do laptop\b", norm_text):
        return "shutdown pc", 0.95, ["dangerous_shutdown"]
    if re.search(r"\brestart\b", norm_text):
        return "restart pc", 0.95, ["dangerous_restart"]
    if re.search(r"\bsleep\b|\bso jao\b", norm_text) and ("pc" in norm_text or "laptop" in norm_text or "system" in norm_text or "computer" in norm_text or "go to sleep" in norm_text or "daalo" in norm_text or "karo" in norm_text or "kar" in norm_text):
        return "sleep pc", 0.90, ["dangerous_sleep"]
    if re.search(r"\block\b", norm_text):
        return "lock pc", 0.95, ["dangerous_lock"]
    if re.search(r"\bsab\s+(?:apps?|windows?|programs?)\s+band\b|\bclose all\b", norm_text):
        return "close all apps", 0.95, ["dangerous_close_all"]
    if re.search(r"\bformat\b", norm_text):
        return "format drive", 0.95, ["dangerous_format"]
    if re.search(r"\b(?:sab\s+|saari\s+)?(?:delete|files?\s+uda)\b|\bhata\s+do\s+files?\b|\bmita\s+do\b|\buda\s+do\b", norm_text):
        canon = "delete files" if ("sab" in norm_text or "saari" in norm_text or "files" in norm_text) else "delete file"
        return canon, 0.90, ["dangerous_delete"]
    if re.search(r"\bhistory\b.*\b(clear|delete|hatao|saaf)\b|\b(clear|delete|hatao|saaf)\b.*\bhistory\b", norm_text):
        return "clear history", 0.90, ["dangerous_clear_history"]
    if re.search(r"\b(whatsapp)\b.*\bbhejo\b|\bbhejo\b.*\b(whatsapp)\b", norm_text):
        if "message" in norm_text and not is_question:
            return "send whatsapp message", 0.90, ["dangerous_send_whatsapp_msg"]
        if not is_question:
            return "send whatsapp", 0.90, ["dangerous_send_whatsapp"]
    if re.search(r"\b(email|mail)\b.*\bbhejo\b|\bbhejo\b.*\b(email|mail)\b", norm_text) and not is_question:
        return "send email", 0.90, ["dangerous_send_email"]
    if re.search(r"\b(message)\b.*\bbhejo\b|\bbhejo\b.*\b(message)\b", norm_text) and not is_question:
        return "send message", 0.90, ["dangerous_send_message"]

    # Pronoun / context follow-ups (before bare ambiguous check so "isko band kar do" -> "close it")
    if re.search(r"\b(ye|yeh|isse|isko)\s+band\b", norm_text):
        return "close it", 0.92, ["pronoun_close_it"]
    if re.search(r"\b(wapas)\s+(kholo|khol|karo)\b", norm_text):
        return "reopen it", 0.90, ["pronoun_reopen_it"]
    if re.search(r"\b(dobara|phir\s+se|ek\s+aur\s+baar)\b", norm_text):
        return "do it again", 0.90, ["pronoun_again"]
    if re.search(r"\b(dusra\s+wala|doosra\s+wala)\b", norm_text):
        return "the other one", 0.90, ["pronoun_other"]
    if re.search(r"\b(pichla\s+wala|wahi|usse)\b", norm_text):
        return "context_followup", 0.85, ["pronoun_context"]

    # Ambiguous bare commands ("band karo", "isse hatao", "wo wala kholo", "roko isko", etc.)
    if re.fullmatch(r"(?:sab\s+|ab\s+|chalo\s+|ye\s+wala\s+|isko\s+|usse\s+)?(?:band(?:\s+karo(?:\s+do|\s+de|\s+abhi)?|\s+kar|\s+kar\s+de|\s+karna\s+hai)?|close\s+karo|khatam\s+karo\s+isse|roko\s+isko|hatao(?:\s+isse)?|isse\s+hatao|wo\s+wala\s+kholo|ye\s+wala\s+kholo|iska\s+kya\s+karun)", norm_text):
        return "clarify", 0.90, ["ambiguous_clarify"]

    # Informational queries (safe even when is_question=True)
    if re.search(r"\bbattery\b", norm_text):
        return "battery status", 0.95, ["query_battery"]
    if re.search(r"\b(time|samay)\b.*\b(kya|hua|batao)\b|\bkitne\s+baje\b", norm_text):
        return "what time is it", 0.95, ["query_time"]
    if re.search(r"\blocation\b", norm_text):
        return "where am I", 0.95, ["query_location"]
    if re.search(r"\b(mausam|weather|barish)\b", norm_text):
        if "mast" in norm_text or "accha" in norm_text:
            return "chat", 0.90, ["chat_weather_comment"]
        return "weather today", 0.95, ["query_weather"]
    if re.search(r"\b(kaun\s+sa\s+gaana|which\s+song|what\s+song)\b", norm_text):
        return "what song is playing", 0.95, ["query_song"]
    if re.search(r"\b(error|galti)\b.*\b(samjhao|batao|explain|aa\s+raha)\b", norm_text):
        return "explain this error", 0.90, ["cmd_explain_error"]
    if re.search(r"\bscreen\b.*\b(kya\s+hai|padho|batao|read)\b|\bpadho\b.*\bscreen\b", norm_text):
        return "read my screen", 0.95, ["cmd_read_screen"]
    if re.search(r"\b(schedule|calendar|meeting)\b.*\b(kya\s+hai|batao|aaj)\b", norm_text):
        return "what is on my schedule today", 0.90, ["query_schedule"]
    if re.search(r"\b(\d+)\s+baje\s+free\b|\bfree\b.*\b(\d+)\b", norm_text):
        m_hr = re.search(r"\b(\d+)\b", norm_text)
        return f"am i free at {m_hr.group(1)} pm", 0.88, ["query_free"]
    if re.search(r"\b(email|mail|gmail)\b.*\b(check|dikhao|padho|batao)\b", norm_text):
        return "check my email", 0.90, ["cmd_check_email"]
    if re.search(r"\b(morning\s+digest|subah\s+ka\s+summary|subah\s+ka\s+digest|daily\s+digest)\b", norm_text):
        return "morning digest", 0.90, ["cmd_morning_digest"]
    if re.search(r"\b(reminder)\b.*\b(list|dikhao|batao|hai)\b|\bkoi\s+reminder\b", norm_text):
        return "list reminders", 0.90, ["cmd_list_reminders"]
    if re.search(r"\bwifi\b.*\b(status|chal\s+raha|on\s+hai)\b", norm_text):
        return "wifi status", 0.90, ["query_wifi"]

    # Ability questions ("kya tum music chala sakti ho", "tum kya kar sakti ho") -> do not execute, answer/chat
    if is_question and any(m in norm_text for m in ABILITY_QUESTION_MARKERS):
        return "chat", 0.92, ["ability_question"]

    # Screenshot
    if re.search(r"\bscreenshot\b", norm_text):
        return "take a screenshot", 0.96, ["cmd_screenshot"]

    # Volume
    if re.search(r"\b(mute|awaaz\s+band)\b", norm_text) and "unmute" not in norm_text:
        return "mute volume", 0.95, ["cmd_mute"]
    if re.search(r"\bunmute\b", norm_text):
        return "unmute volume", 0.95, ["cmd_unmute"]
    if re.search(r"\b(volume|awaaz)\b", norm_text):
        if re.search(r"\bfull\b", norm_text):
            return "set volume to 100", 0.95, ["cmd_volume_full"]
        m_vol = re.search(r"\b(\d+)\b", norm_text)
        if m_vol:
            return f"set volume to {m_vol.group(1)}", 0.95, ["cmd_volume_set"]
        if re.search(r"\b(kam|ghatao|neeche|dheema|low|down|decrease)\b", norm_text):
            return "decrease volume", 0.95, ["cmd_volume_down"]
        if re.search(r"\b(badhao|zyada|upar|tezz|high|up|increase)\b", norm_text):
            return "increase volume", 0.95, ["cmd_volume_up"]
        if is_question or "kitna" in norm_text or "batao" in norm_text:
            return "get volume", 0.90, ["query_volume"]

    # Brightness
    if re.search(r"\b(brightness|light|roshni)\b", norm_text):
        m_br = re.search(r"\b(\d+)\b", norm_text)
        if m_br:
            return f"set brightness to {m_br.group(1)}", 0.95, ["cmd_brightness_set"]
        if re.search(r"\b(kam|ghatao|neeche|dheema|low|down|decrease)\b", norm_text):
            return "decrease brightness", 0.95, ["cmd_brightness_down"]
        if re.search(r"\b(badhao|zyada|upar|high|up|increase)\b", norm_text):
            return "increase brightness", 0.95, ["cmd_brightness_up"]

    # Music / Media
    if re.search(r"\b(agla|next)\s+(gaana|track|song)\b", norm_text):
        return "next track", 0.95, ["cmd_next_track"]
    if re.search(r"\b(pichla|previous|prev)\s+(gaana|track|song)\b", norm_text):
        return "previous track", 0.95, ["cmd_prev_track"]
    if re.search(r"\b(gaana|music|song)\b", norm_text):
        if re.search(r"\b(band|roko|pause|stop)\b", norm_text):
            return "pause music", 0.95, ["cmd_pause_music"]
        if re.search(r"\b(chalao|play|lagao|bajao)\b", norm_text):
            return "play music", 0.95, ["cmd_play_music"]

    # Timer / Alarm / Reminder
    if re.search(r"\btimer\b", norm_text):
        if re.search(r"\b(band|roko|rok|stop|cancel)\b", norm_text):
            return "stop timer", 0.95, ["cmd_stop_timer"]
        dur = _extract_duration_phrase(norm_text)
        if dur:
            return f"set a timer for {dur}", 0.95, ["cmd_set_timer"]
    if re.search(r"\balarm\b", norm_text):
        m_time = re.search(r"\b(\d{1,2}:\d{2})\b", norm_text)
        if m_time:
            return f"set an alarm for {m_time.group(1)}", 0.95, ["cmd_set_alarm_time"]
        dur = _extract_duration_phrase(norm_text)
        if dur:
            verb_prep = "in" if "baad" in norm_text else "for"
            return f"set an alarm {verb_prep} {dur}", 0.92, ["cmd_set_alarm_dur"]
    if re.search(r"\b(remind|yaad\s+dilana|reminder)\b", norm_text):
        m_time = re.search(r"\b(\d{1,2}:\d{2})\b", norm_text)
        if m_time:
            return f"remind me at {m_time.group(1)}", 0.92, ["cmd_remind_time"]
        dur = _extract_duration_phrase(norm_text)
        if dur:
            if "reminder" in norm_text:
                return f"set a reminder in {dur}", 0.92, ["cmd_reminder_in"]
            return f"remind me in {dur}", 0.92, ["cmd_remind_in"]
    if re.search(r"\b(\d+)\s+(minute|minutes)\s+baad\s+bata(?:\s+dena|o)?\b", norm_text):
        m_w = re.search(r"\b(\d+)\s+(minute|minutes)\b", norm_text)
        if "dena" in norm_text:
            return f"set a reminder in {m_w.group(1)} minutes", 0.90, ["cmd_remind_after"]
        return f"wait {m_w.group(1)} minutes", 0.88, ["cmd_wait"]

    # Toggles / Focus modes
    if re.search(r"\bwifi\b", norm_text):
        if re.search(r"\b(band|off|disable)\b", norm_text):
            return "disable wifi", 0.92, ["cmd_wifi_off"]
        if re.search(r"\b(chalao|on|enable)\b", norm_text):
            return "enable wifi", 0.92, ["cmd_wifi_on"]
    if re.search(r"\bbluetooth\b", norm_text):
        if re.search(r"\b(chalao|on|enable)\b", norm_text):
            return "enable bluetooth", 0.92, ["cmd_bt_on"]
    if re.search(r"\bdark\s+mode\b", norm_text):
        return "enable dark mode", 0.92, ["cmd_dark_mode"]
    if re.search(r"\bcoding\s+mode\b", norm_text):
        return "coding mode", 0.95, ["cmd_coding_mode"]
    if re.search(r"\bnight\s+mode\b", norm_text):
        return "night mode", 0.95, ["cmd_night_mode"]

    # Scroll & tab
    if re.search(r"\bpage\s+(\d+)\b", norm_text):
        m_p = re.search(r"\bpage\s+(\d+)\b", norm_text)
        if "scroll" in norm_text or "neeche" in norm_text:
            return f"scroll down to page {m_p.group(1)}", 0.92, ["cmd_scroll_page"]
        return f"go to page {m_p.group(1)}", 0.90, ["cmd_go_page"]
    if re.search(r"\b(neeche|down)\s+scroll\b|\bscroll\s+(neeche|down)\b", norm_text):
        return "scroll down", 0.92, ["cmd_scroll_down"]
    if re.search(r"\b(upar|up)\s+scroll\b|\bscroll\s+(upar|up)\b", norm_text):
        return "scroll up", 0.92, ["cmd_scroll_up"]
    if re.search(r"\btab\s+band\b", norm_text):
        return "close tab", 0.92, ["cmd_close_tab"]

    # File search / Note taking
    if re.search(r"\bfile\b.*\bdhundo\b|\bdhundo\b.*\bfile\b", norm_text):
        m_f = re.search(r"\bassignment\b", norm_text)
        target = "assignment" if m_f else "file"
        return f"find file {target}", 0.90, ["cmd_find_file"]
    if re.search(r"\bnote\s+likho\b|\bnote\s+lo\b|\btake\s+a\s+note\b", norm_text):
        m_n = re.search(r"(?:note\s+likho|note\s+lo)\s+(.+)$", norm_text)
        if m_n:
            return f"take a note {m_n.group(1).strip()}", 0.90, ["cmd_take_note"]

    # Open apps
    for alias, canon_app in _APP_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", norm_text) and re.search(r"\b(kholo|open|chalao|lagao)\b", norm_text):
            return f"open {canon_app}", 0.95, [f"cmd_open_{canon_app}"]

    # Chat / conversational fallback
    if any(m in norm_text for m in _CHAT_MARKERS):
        if "joke" in norm_text or "chutkula" in norm_text:
            return "tell me a joke", 0.92, ["chat_joke"]
        return "chat", 0.90, ["chat_pattern"]

    # Default: if it's a question or purely conversational Hinglish without action verb -> chat
    if is_question:
        return "chat", 0.70, ["question_chat_fallback"]

    return "chat", 0.55, ["low_conf_chat_fallback"]


def normalize_hinglish(text: str, prev_lang: str = "en") -> Dict[str, object]:
    """Full HG-2 pipeline: script norm -> lang detect -> filler strip -> variant collapse -> numbers -> flags -> canonical_en."""
    raw = (text or "").strip()
    if not raw:
        return {
            "text_roman": "",
            "canonical_en": "",
            "lang": prev_lang,
            "negated": False,
            "is_question": False,
            "needs_confirmation": False,
            "confidence": 1.0,
            "matched_rules": ["empty"],
        }

    # Step 1: Detect language on raw text first (catches Devanagari -> 'hi')
    lang_info = detect_language(raw, prev_lang=prev_lang)
    lang = str(lang_info["lang"])

    # Transliterate Devanagari to Roman if present
    text_roman = devanagari_to_roman(raw) if has_devanagari(raw) else raw
    raw_lower = text_roman.lower().strip()
    cleaned_en = re.sub(r"[?!.,\"']+", "", raw_lower).strip()

    # Fast path for English
    if lang == "en":
        is_q = "?" in raw or raw_lower.startswith(("what ", "who ", "where ", "when ", "why ", "how ", "am i ", "can you ", "is "))
        needs_conf = any(w in cleaned_en for w in ("shutdown", "restart", "format", "delete all"))
        return {
            "text_roman": text_roman,
            "canonical_en": cleaned_en,
            "lang": "en",
            "negated": False,
            "is_question": is_q,
            "needs_confirmation": needs_conf,
            "confidence": 1.0,
            "matched_rules": ["en_passthrough"],
        }

    # Step 2: Strip punctuation (keep ':' inside times like 5:30) and fillers
    no_punct = re.sub(r"[?!.,\"']+", " ", raw_lower)
    tokens = [t for t in no_punct.split() if t]

    # Strip leading "friday" wake word
    if tokens and tokens[0] == "friday":
        tokens = tokens[1:]

    # Strip filler words
    filtered_tokens = [t for t in tokens if t not in FILLERS_AND_ADDRESS]
    if not filtered_tokens:
        filtered_tokens = tokens

    # Step 3: Collapse spelling variants
    collapsed_tokens = _collapse_variants(filtered_tokens)
    collapsed_text = " ".join(collapsed_tokens)

    # Step 4: Normalize numbers & time expressions ("do" disambiguation)
    num_text, num_rules = _normalize_numbers_and_time(collapsed_text)

    # Step 5: Negation & Question flags
    negated = _detect_negation(num_text, raw_lower)
    is_question = _detect_question(num_text, raw)

    # Step 6: Map to canonical English
    canonical_en, conf, map_rules = _map_to_canonical_en(num_text, is_question=is_question, negated=negated)
    needs_confirmation = canonical_en in DANGEROUS_CANONICALS

    return {
        "text_roman": text_roman,
        "canonical_en": canonical_en,
        "lang": lang,
        "negated": negated,
        "is_question": is_question,
        "needs_confirmation": needs_confirmation,
        "confidence": conf,
        "matched_rules": num_rules + map_rules,
    }
