"""Hinglish lexicon: function words, spelling variants, fillers, numbers, and safety keywords.

Data-only module for HG-2 language detection and Hinglish normalization.
"""
from typing import Dict, List, Set

# Non-ambiguous Hindi/Hinglish function words, pronouns, verbs, and time/command tokens
HINDI_FUNCTION_WORDS: Set[str] = {
    "hai", "hain", "ho", "hu", "hoon", "tha", "thi", "the",
    "ka", "ki", "ke", "ko", "se", "mein", "par", "pe", "tak", "liye",
    "wala", "wali", "wale", "toh", "bhi", "hi", "na", "nahi", "nahin", "nhi", "nai",
    "mat", "kya", "kaun", "kaise", "kab", "kahan", "kyun", "kitna", "kitni", "kitne",
    "mera", "meri", "mere", "mujhe", "mujhko", "tum", "tumhara", "aap", "aapka",
    "tu", "hum", "humara", "yeh", "ye", "woh", "wo", "isse", "usse", "isko", "usko",
    "usme", "isme", "yahan", "wahan", "abhi", "pehle", "baad", "phir", "fir",
    "dobara", "jaldi", "dheere", "thoda", "thodi", "zyada", "bohot", "bahut", "kaafi",
    "sab", "sabhi", "kuch", "koi", "kabhi", "hamesha", "bas", "sirf", "aur", "ya",
    "lekin", "kyunki", "isliye", "agar", "haan", "ha", "haanji", "hmm",
    "theek", "thik", "accha", "achha", "sahi", "galat", "pakka", "bilkul",
    "karo", "kar", "kro", "kr", "karna", "kijiye", "de", "dena", "lo", "le", "lena",
    "kholo", "khol", "kholna", "kholiye", "khul",
    "band", "bandh", "bnd",
    "chalao", "chala", "chalu", "chlao", "bajao",
    "roko", "ruko", "ruk",
    "badhao", "badha", "kam", "ghatao", "neeche", "dheema", "upar",
    "dikhao", "dikha", "dikhana", "batao", "bata", "bataiye", "bolo", "bol",
    "bhejo", "bhej", "likho", "likh", "padho", "padh",
    "dhundo", "dhoondo", "khojo", "lagao", "laga", "lgao",
    "hatao", "hata", "mita", "uda", "badlo", "badal",
    "chhodo", "chodo", "rehne", "jaane", "wapas", "vapas",
    "gaana", "gana", "awaaz", "awaz", "aawaz", "mausam", "mosam",
    "samajh", "suna", "sunao", "sakti", "sakte", "sakoge", "raha", "rahi", "rahe",
    "bhai", "yaar", "arre", "arey", "zara", "jara",
    "kardo", "krdo", "krde", "karde", "lelo", "chlalo", "bdao", "rok",
    "saari", "daalo", "barish", "hogi", "oopar", "tez", "khatam",
    "ek", "teen", "chaar", "char", "paanch", "panch", "chhe", "che",
    "saat", "aath", "nau", "das", "gyarah", "barah", "pandrah",
    "bees", "pachees", "tees", "chalis", "pachaas", "pachas",
    "saath", "sattar", "assi", "nabbe", "sau",
    "dedh", "dhai", "aadha", "paun", "sawa", "savaa", "saadhe",
    "baje", "ghanta", "ghante", "din", "raat", "subah", "shaam", "dopahar",
    "aaj", "kal", "parso", "neend", "kaisi", "kaisa", "kaise", "naam", "tumhara",
    "shukriya", "dost", "chahiye", "bachi", "bacha", "hua", "hui", "hue", "agla", "pichla", "dusra", "doosra",
    "dilana", "dena", "karun", "karenge", "jao", "aao", "likh", "padh", "ke", "mein",
}

# English words that also exist in Roman Hindi; only count as Hindi if other Hindi tokens exist
AMBIGUOUS_HINDI_WORDS: Set[str] = {
    "do", "me", "to", "so", "the", "per", "no", "is", "are", "he", "hi", "in", "on", "ok", "km",
}

# Fillers & address words stripped during command normalization (keep "friday" handled separately)
FILLERS_AND_ADDRESS: Set[str] = {
    "bhai", "yaar", "arre", "arey", "zara", "jara", "please", "plz", "pls",
    "na", "toh", "bas", "ji", "oy", "oye", "sun", "suno",
}

# Canonical word -> list of SMS/colloquial spelling variants
SPELLING_VARIANTS: Dict[str, List[str]] = {
    "kholo": ["khol", "kholna", "kholiye", "kholo"],
    "karo": ["kro", "kr", "kar", "karna", "kijiye", "karo"],
    "band": ["bandh", "bnd", "band"],
    "chalao": ["chala", "chlao", "chalu", "chalao"],
    "nahi": ["nahin", "nhi", "nai", "ni", "nahi"],
    "hai": ["hain", "h", "hn", "hai"],
    "kya": ["kia", "kya"],
    "kaise": ["kese", "kaise"],
    "mujhe": ["mujhko", "mje", "mujhe"],
    "mera": ["mra", "mera"],
    "awaaz": ["awaz", "aawaz", "awaaz"],
    "gaana": ["gana", "gaana"],
    "mausam": ["mosam", "mausam"],
    "ghante": ["ghanta", "ghante"],
    "baje": ["bje", "baje"],
    "dhundo": ["dhoondo", "khojo", "dhundo"],
    "batao": ["bata", "bataiye", "batao"],
    "likho": ["likh", "likho"],
    "padho": ["padh", "padho"],
    "bhejo": ["bhej", "bhejo"],
    "lagao": ["laga", "lagao"],
    "hatao": ["hata", "hatao"],
    "dobara": ["dobara", "dubara"],
    "wapas": ["vapas", "wapas"],
    "dusra": ["doosra", "dusra"],
    "pachaas": ["pachas", "pachaas"],
    "paanch": ["panch", "paanch"],
    "chaar": ["char", "chaar"],
    "chhe": ["che", "chhe"],
    "sawa": ["savaa", "sawa"],
    "mein": ["me", "mein"],
    "thoda": ["thodi", "thoda"],
    "bohot": ["bahut", "bht", "bohot"],
    "theek": ["thik", "theek"],
    "accha": ["achha", "acha", "accha"],
    "chhodo": ["chodo", "chhodo"],
    "rehne": ["rahne", "rehne"],
    "phir": ["fir", "phir"],
    "zara": ["jara", "zara"],
    "volume": ["vol", "volume"],
    "screenshot": ["ss", "screenshot"],
    "battery": ["btry", "battery"],
    "next": ["nxt", "next"],
    "weather": ["wthr", "weather"],
    "time": ["tme", "time"],
    "message": ["msg", "message"],
    "kam": ["km", "kam"],
    "badhao": ["bdao", "badha", "badhao"],
    "lagao": ["lgao", "laga", "lagao"],
    "upar": ["oopar", "upar"],
    "tezz": ["tez", "tezz"],
    "karo": ["kro", "kr", "kar", "karna", "kijiye", "krdo", "krde", "kardo", "karde", "karo"],
    "chalao": ["chala", "chlao", "chalu", "chlalo", "chalao"],
    "le lo": ["lelo"],
}

VARIANT_TO_CANONICAL: Dict[str, str] = {}
for _canon, _variants in SPELLING_VARIANTS.items():
    for _v in _variants:
        VARIANT_TO_CANONICAL[_v] = _canon

NUMBER_WORDS: Dict[str, float] = {
    "ek": 1,
    "do": 2,
    "teen": 3,
    "chaar": 4,
    "paanch": 5,
    "chhe": 6,
    "saat": 7,
    "aath": 8,
    "nau": 9,
    "das": 10,
    "gyarah": 11,
    "barah": 12,
    "pandrah": 15,
    "bees": 20,
    "pachees": 25,
    "tees": 30,
    "chalis": 40,
    "pachaas": 50,
    "saath": 60,
    "sattar": 70,
    "assi": 80,
    "nabbe": 90,
    "sau": 100,
}

FRACTION_WORDS: Dict[str, float] = {
    "aadha": 0.5,
    "dedh": 1.5,
    "dhai": 2.5,
}

UNIT_WORDS: Set[str] = {
    "minute", "minutes", "min", "mins",
    "second", "seconds", "sec", "secs",
    "ghante", "ghanta", "hour", "hours", "hr", "hrs",
    "baje", "percent", "page",
}

NEGATION_WORDS: Set[str] = {"mat", "nahi", "cancel"}
NEGATION_PHRASES: tuple = (
    "rehne do", "chhodo", "ruk jao", "rukna", "band mat karo",
    "mat kholo", "nahi chahiye", "mat kar", "mat karo", "mat chala",
)

ABILITY_QUESTION_MARKERS: tuple = (
    "sakti ho", "sakte ho", "sakoge", "kar sakti", "kar sakte",
    "kya tum ", "tum kya kar",
)

DANGEROUS_CANONICALS: Set[str] = {
    "shutdown pc", "restart pc", "sleep pc", "lock pc",
    "close all apps", "delete file", "delete files", "format drive",
    "send email", "send message", "send whatsapp", "send whatsapp message",
    "clear history",
}

CONFIRM_WORDS: Set[str] = {"haan", "ha", "haanji", "pakka", "bilkul", "theek", "ok", "yes", "kar do", "kar de"}
DENY_WORDS: Set[str] = {"nahi", "mat", "ruko", "cancel", "rehne", "no", "stop"}

TTS_RESPELL_MAP: Dict[str, str] = {
    "khol": "kho-l", "kholti": "khol-tee", "kar": "kuh-r", "karo": "kuh-ro",
    "rahi": "ruh-hee", "raha": "ruh-haa", "nahi": "nuh-hee", "samajh": "suh-mujh",
    "aaya": "aa-yaa", "gaana": "gaa-naa", "awaaz": "aa-waaz", "thodi": "tho-dee",
    "kam": "kuhm", "mast": "muhst", "ekdum": "ek-duhm", "chala": "chuh-laa",
    "band": "buhnd", "pakka": "puhk-kaa", "mera": "meh-raa", "mausam": "mau-suhm",
    "accha": "uhch-chaa", "bhai": "bhaa-ee", "abhi": "uh-bhee", "chalti": "chuhl-tee",
}


def respell_hinglish_for_tts(text: str) -> str:
    """Phonetic respelling helper for English Kokoro voice reading Roman Hinglish."""
    import re
    if not text:
        return ""
    return re.sub(
        r"[A-Za-z]+",
        lambda m: TTS_RESPELL_MAP.get(m.group(0).lower(), m.group(0)),
        text,
    )
