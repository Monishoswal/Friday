# FRIDAY HINGLISH SUPPORT — FINAL REPORT (HG-0 to HG-6)

## 1. What Was Done
- **HG-0:** Added 6 safe Hinglish config defaults in `App/config.py`, 440-phrase corpus (`tests/hinglish/corpus.yaml`), 60-phrase recording script (`tests/hinglish/record_script.md`), and English baseline (`tests/hinglish/english_baseline.json`).
- **HG-1 (Hearing):** Downloaded multilingual Whisper `base` (`141.0 MB`, `0.78 s` load, `+99.9 MB` RAM, `1745.6 ms` for 1.5 s audio), added `App/script_normalizer.py` (Devanagari->Roman, hallucination guard, `rapidfuzz` domain biasing), and hooked single-model switching in `App/stt_engine.py`.
- **HG-2 (Understanding):** Added `App/hinglish_lexicon.py`, `App/lang_detect.py`, and `App/hinglish_normalizer.py` (`429/440 = 97.5%` corpus accuracy, `0.151 ms/utterance`).
- **HG-3 (Routing & Safety):** Added `App/hinglish_intent_mapper.py` (Hinglish confirmation, entity tie-breaker, schema-validated LLM fallback) and hooked safety gates into `App/assistant_router.py` (`0` executions on negations/questions/ambiguous `"band karo"`).
- **HG-4 (Replying):** Added `App/hinglish_replies.py` (24 families, ring-buffer rotation, gender agreement) and `App/hinglish_persona.py` (system prompt + 8 few-shots + sanitizer); removed `"32 gigs of RAM"` false claim from `App/conversation_engine.py`.
- **HG-5 (Speaking):** Fixed `clean_text_for_speech` in `App/tts_engine.py` and implemented Option B (`tts_hinglish_mode = "respell"`, `782.5 ms` avg latency, keeps single `af_heart` voice).
- **HG-6 (Polish & Regression):** Added voice/text language switches (`"Hinglish mein bolo"`, `"English mein baat karo"`, `"language auto kar do"`) and edge-case tests (`513 passed in 42.17s`).

## 2. Targets vs Measured
- Text-level corpus accuracy: **97.5%** (target >= 95% — **MEETS**).
- Wrong action on negation/question/ambiguous: **0** (target 0 — **MEETS**).
- English router regression: **60/60 intent types identical** (target 100% — **MEETS**).
- Normalizer added latency: **0.151 ms/utterance** (target <= 15 ms — **MEETS**).
- Telegram guard: `0` diff on `App/telegram_bridge.py` and `App/telegram_extensions.py` (**MEETS**).
- Real-speech WER/CER & 50-reply owner rating: **NOT TESTED** (pending owner recordings & rating).

## 3. Known Limitations & How to Add New Words
- 11/440 open-ended corpus phrases (e.g. `pachees minute pomodoro lagao`, `char baje meeting hai`) fall back to the HG-3 LLM intent mapper.
- To add new Hinglish words/spellings: add variants to `SPELLING_VARIANTS` or `TTS_RESPELL_MAP` in `App/hinglish_lexicon.py`.

## 4. Left for the Owner
1. Record the 60 phrases in `tests/hinglish/record_script.md` using `tests/hinglish/record_audio.py` to measure real-speech WER.
2. Review/approve the Hinglish joke list in `App/conversation_engine.py`.
3. Decide if you want Hinglish enabled on Telegram (`telegram_language`, currently `"en"`).
