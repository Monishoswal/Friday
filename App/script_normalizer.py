"""
Script Normalizer, Whisper Hallucination Guard & Domain Biasing (App/script_normalizer.py)
- Transliterates Devanagari script to Roman Hinglish (zero external model/RAM overhead)
- Maps English loanwords written in Devanagari back to English tokens
- Filters known Whisper silence hallucinations
- Applies conservative rapidfuzz domain biasing (>= 88) to command verbs & app names
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

_VOWELS: Dict[str, str] = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "अं": "am", "अः": "ah",
}

_MATRAS: Dict[str, str] = {
    "ा": "a", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo",
    "ृ": "ri", "े": "e", "ै": "ai", "ो": "o", "ौ": "au",
    "ं": "n", "ँ": "n", "ः": "h",
}

_CONSONANTS: Dict[str, str] = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h",
    "क़": "q", "ख़": "kh", "ग़": "gh", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f",
    "ॉ": "o", "ऑ": "o", "ॅ": "e", "ऍ": "e",
}

_DIGITS: Dict[str, str] = {
    "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
    "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
}

_DEVANAGARI_WORD_MAP: Dict[str, str] = {
    "फ्राइडे": "friday",
    "क्रोम": "chrome",
    "नोटपैड": "notepad",
    "वॉल्यूम": "volume",
    "म्यूजिक": "music",
    "स्पॉटिफाई": "spotify",
    "कैलकुलेटर": "calculator",
    "स्क्रीनशॉट": "screenshot",
    "स्क्रीन": "screen",
    "टाइमर": "timer",
    "टाइम": "time",
    "बैटरी": "battery",
    "लोकेशन": "location",
    "वाईफाई": "wifi",
    "ब्लूटूथ": "bluetooth",
    "डार्क": "dark",
    "मोड": "mode",
    "ऑन": "on",
    "ऑफ": "off",
    "खोलो": "kholo",
    "बंद": "band",
    "करो": "karo",
    "दो": "do",
    "चलाओ": "chalao",
    "चला": "chala",
    "कम": "kam",
    "बढ़ाओ": "badhao",
    "पढ़ो": "padho",
    "बताओ": "batao",
    "कितनी": "kitni",
    "कितना": "kitna",
    "क्या": "kya",
    "हुआ": "hua",
    "है": "hai",
    "हैं": "hain",
    "मेरा": "mera",
    "मौसम": "mausam",
    "कैसा": "kaisa",
    "अगला": "agla",
    "गाना": "gaana",
    "लगाओ": "lagao",
    "लो": "lo",
    "आवाज़": "awaaz",
    "आवाज": "awaaz",
    "चालीस": "chalis",
    "पचास": "pachaas",
    "पाँच": "paanch",
    "पांच": "paanch",
    "मिनट": "minute",
    "का": "ka",
    "प्लीज़": "please",
    "प्लीज": "please",
    "ज़रा": "zara",
    "जरा": "zara",
    "मत": "mat",
}

_HALLUCINATION_PHRASES = {
    "thank you for watching",
    "thanks for watching",
    "please subscribe",
    "subscribe to my channel",
    "subtitles by",
    "you",
    "bye",
    "amara.org",
}

_DOMAIN_LEXICON = [
    "friday", "chrome", "notepad", "spotify", "youtube", "calculator", "vscode",
    "discord", "telegram", "explorer", "volume", "brightness", "battery", "timer",
    "screenshot", "screen", "music", "kholo", "karo", "band", "chalao", "kam",
    "badhao", "padho", "batao", "bhejo", "likho", "dhundo", "lagao", "mute",
    "unmute", "scroll", "schedule", "digest", "coding", "night",
]


def has_devanagari(text: str) -> bool:
    return bool(re.search(r"[\u0900-\u097F]", text or ""))


def _transliterate_deva_word(word: str) -> str:
    clean_w = word.strip()
    if clean_w in _DEVANAGARI_WORD_MAP:
        return _DEVANAGARI_WORD_MAP[clean_w]

    out: List[str] = []
    i = 0
    n = len(clean_w)
    while i < n:
        ch = clean_w[i]
        # Handle nukta two-char consonants
        if i + 1 < n and clean_w[i + 1] == "़" and (ch + "़") in _CONSONANTS:
            c_roman = _CONSONANTS[ch + "़"]
            i += 2
        elif ch in _CONSONANTS:
            c_roman = _CONSONANTS[ch]
            i += 1
        elif ch in _VOWELS:
            out.append(_VOWELS[ch])
            i += 1
            continue
        elif ch in _MATRAS:
            out.append(_MATRAS[ch])
            i += 1
            continue
        elif ch in _DIGITS:
            out.append(_DIGITS[ch])
            i += 1
            continue
        elif ch == "्":
            i += 1
            continue
        else:
            out.append(ch)
            i += 1
            continue

        out.append(c_roman)
        # Look ahead for halant or matra
        if i < n and clean_w[i] == "्":
            i += 1
        elif i < n and clean_w[i] in _MATRAS:
            out.append(_MATRAS[clean_w[i]])
            i += 1
        elif i < n and clean_w[i] != "्":
            # Inherent schwa 'a' except word-final
            out.append("a")

    return "".join(out)


def devanagari_to_roman(text: str) -> str:
    """Converts Devanagari tokens to clean Roman Hinglish while leaving ASCII intact."""
    if not text or not has_devanagari(text):
        return text or ""
    tokens = re.findall(r"[\u0900-\u097F]+|[^\u0900-\u097F]+", text)
    parts: List[str] = []
    for tok in tokens:
        if has_devanagari(tok):
            parts.append(_transliterate_deva_word(tok))
        else:
            parts.append(tok)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def filter_stt_hallucination(text: str) -> str:
    clean = re.sub(r"[^\w\s.]", "", (text or "").strip().lower()).strip(" .")
    if not clean or clean in _HALLUCINATION_PHRASES:
        return ""
    if any(clean.startswith(h) for h in ("subtitles by", "thank you for watching", "thanks for watching")):
        return ""
    return (text or "").strip()


def bias_domain_tokens(text: str, score_cutoff: int = 88) -> Tuple[str, List[Tuple[str, str, int]]]:
    """Conservatively snaps near-miss command verbs / app names using rapidfuzz (>= 88)."""
    if not text:
        return "", []
    try:
        from rapidfuzz import process, fuzz
    except ImportError:
        return text, []

    snaps: List[Tuple[str, str, int]] = []
    out_words: List[str] = []
    for tok in text.split():
        low = re.sub(r"[^\w]", "", tok.lower())
        if len(low) >= 4 and low not in _DOMAIN_LEXICON and not low.isdigit():
            match = process.extractOne(low, _DOMAIN_LEXICON, scorer=fuzz.ratio, score_cutoff=score_cutoff)
            if match:
                cand, score, _ = match
                snaps.append((low, cand, int(score)))
                out_words.append(cand)
                continue
        out_words.append(tok)
    return " ".join(out_words), snaps


def normalize_stt_output(text: str) -> Tuple[str, List[Tuple[str, str, int]]]:
    """Full HG-1 post-STT normalization: hallucination filter -> Devanagari->Roman -> domain biasing."""
    filtered = filter_stt_hallucination(text)
    if not filtered:
        return "", []
    roman = devanagari_to_roman(filtered)
    biased, snaps = bias_domain_tokens(roman)
    return biased, snaps
