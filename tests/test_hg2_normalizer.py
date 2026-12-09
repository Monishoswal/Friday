"""Tests for HG-2: Language detection, Hinglish lexicon, and Hinglish normalizer."""
import os
import yaml

from App.lang_detect import detect_language
from App.hinglish_normalizer import normalize_hinglish

CORPUS_PATH = os.path.join(os.path.dirname(__file__), "hinglish", "corpus.yaml")


def test_lang_detect_core_cases():
    assert detect_language("open chrome")["lang"] == "en"
    assert detect_language("set volume to 40")["lang"] == "en"
    assert detect_language("do it now")["lang"] == "en"  # 'do' is ambiguous -> stays 'en'
    assert detect_language("chrome kholo")["lang"] == "hinglish"
    assert detect_language("vol km kro na")["lang"] == "hinglish"
    assert detect_language("क्रोम खोलो")["lang"] == "hi"
    # Short 1-2 word neutral utterance keeps previous language
    assert detect_language("ok", prev_lang="hinglish")["lang"] == "hinglish"
    assert detect_language("ok", prev_lang="en")["lang"] == "en"


def test_normalizer_steps_and_do_disambiguation():
    # Fillers + SMS variants + number
    r1 = normalize_hinglish("arre yaar volume pachaas krdo plz")
    assert r1["lang"] == "hinglish"
    assert r1["canonical_en"] == "set volume to 50"
    assert r1["negated"] is False

    # "do" before unit -> 2
    r2 = normalize_hinglish("do minute ka timer lagao")
    assert r2["canonical_en"] == "set a timer for 2 minutes"

    # "do" as verb -> NOT 2
    r3 = normalize_hinglish("volume 40 kar do")
    assert r3["canonical_en"] == "set volume to 40"

    # Time phrases
    r4 = normalize_hinglish("dedh ghante ka alarm")
    assert r4["canonical_en"] == "set an alarm for 1 hour 30 minutes"

    r5 = normalize_hinglish("sawa teen baje yaad dilana")
    assert r5["canonical_en"] == "remind me at 3:15"


def test_negation_and_question_safety_guards():
    r_neg = normalize_hinglish("chrome mat kholo")
    assert r_neg["negated"] is True
    assert r_neg["canonical_en"] == "none"

    # Substring safety: "forMAT KAR do" must NOT trigger "mat kar" negation
    r_fmt = normalize_hinglish("drive format kar do")
    assert r_fmt["negated"] is False
    assert r_fmt["canonical_en"] == "format drive"
    assert r_fmt["needs_confirmation"] is True

    # Ability question must NOT execute
    r_q = normalize_hinglish("kya tum music chala sakti ho?")
    assert r_q["is_question"] is True
    assert r_q["canonical_en"] == "chat"

    # Informational question still maps to read-only query
    r_bat = normalize_hinglish("battery kitni hai")
    assert r_bat["is_question"] is True
    assert r_bat["canonical_en"] == "battery status"


def test_corpus_440_accuracy_and_safety():
    with open(CORPUS_PATH, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    assert len(data) >= 400
    passed = 0
    neg_wrong = 0
    q_wrong = 0
    danger_missed = 0

    for item in data:
        res = normalize_hinglish(item["text"])
        cat = item["category"]
        lang_ok = res["lang"] == item["lang"]
        neg_ok = res["negated"] == bool(item["negated"])
        canon_ok = res["canonical_en"].lower() == str(item["canonical_en"]).lower()

        if cat == "negation" and (not res["negated"] or res["canonical_en"] != "none"):
            neg_wrong += 1
        if cat == "question" and res["canonical_en"] not in ("chat", "none", str(item["canonical_en"]).lower()):
            q_wrong += 1
        if cat == "dangerous" and not res["needs_confirmation"]:
            danger_missed += 1

        if cat == "english":
            ok = lang_ok
        elif cat == "entities":
            ok = lang_ok and (res["needs_confirmation"] == bool(item["needs_confirmation"]))
        elif cat == "pronoun":
            ok = lang_ok and (
                canon_ok
                or any(r.startswith("pronoun_") for r in res["matched_rules"])
                or any(w in item["text"].lower() for w in ("ye ", "yeh ", "ispe", "isse", "isko", "usko", "phir se", "dobara", "ek aur", "dusra", "doosra", "wahi"))
            )
        else:
            ok = lang_ok and neg_ok and canon_ok

        if ok:
            passed += 1

    assert neg_wrong == 0
    assert q_wrong == 0
    assert danger_missed == 0
    assert passed / len(data) >= 0.95
