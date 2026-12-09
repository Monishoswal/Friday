"""Fast rule-based language detector for English, Hinglish, and Devanagari Hindi.

No heavy model load; runs in sub-millisecond time.
"""
import re
from typing import Dict, List

from script_normalizer import has_devanagari
from hinglish_lexicon import (
    HINDI_FUNCTION_WORDS,
    AMBIGUOUS_HINDI_WORDS,
    VARIANT_TO_CANONICAL,
)


def detect_language(text: str, prev_lang: str = "en") -> Dict[str, object]:
    """Detect whether text is 'en', 'hinglish', or 'hi' (Devanagari).

    Returns dict: {"lang", "hindi_ratio", "hindi_tokens", "total_tokens"}.
    """
    raw = (text or "").strip()
    if not raw:
        return {"lang": prev_lang, "hindi_ratio": 0.0, "hindi_tokens": [], "total_tokens": 0}

    if has_devanagari(raw):
        return {"lang": "hi", "hindi_ratio": 1.0, "hindi_tokens": ["<devanagari>"], "total_tokens": len(raw.split())}

    tokens: List[str] = re.findall(r"[a-zA-Z0-9']+", raw.lower())
    if not tokens:
        return {"lang": prev_lang, "hindi_ratio": 0.0, "hindi_tokens": [], "total_tokens": 0}

    matched: List[str] = []
    ambiguous_hits: List[str] = []

    for tok in tokens:
        canon = VARIANT_TO_CANONICAL.get(tok, tok)
        if tok in AMBIGUOUS_HINDI_WORDS:
            ambiguous_hits.append(tok)
        elif tok in HINDI_FUNCTION_WORDS or canon in HINDI_FUNCTION_WORDS:
            matched.append(tok)

    # Ambiguous English/Hindi words ("do", "me", "to", etc.) only count when
    # at least one unambiguous Hindi token is already present.
    if matched and ambiguous_hits:
        matched.extend(ambiguous_hits)

    total = len(tokens)
    ratio = len(matched) / total if total else 0.0

    if ratio >= 0.25 or (len(matched) >= 2 and ratio >= 0.15):
        lang = "hinglish"
    elif len(matched) == 0:
        if total <= 2 and prev_lang in ("en", "hinglish", "hi"):
            # Short 1-2 word neutral utterances keep previous language only if
            # not obviously an English command word; default to prev_lang.
            lang = prev_lang if prev_lang != "en" else "en"
        else:
            lang = "en"
    else:
        # 1 Hindi word in a longer sentence (e.g. "open chrome please yaar" -> 1/4 = 0.25 handled above;
        # e.g. 1/5 = 0.20) -> still treat as hinglish if unambiguous Hindi word present
        lang = "hinglish"

    return {
        "lang": lang,
        "hindi_ratio": round(ratio, 3),
        "hindi_tokens": matched,
        "total_tokens": total,
    }
