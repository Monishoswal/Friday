# HG-0: Baseline and Data Report

## Changes
- Added 6 safe config defaults to `App/config.py`: `language_mode="auto"`, `friday_gender="female"`, `hinglish_hindi_ratio=0.4`, `stt_language_hint="auto"`, `stt_model_hinglish="base"`, `telegram_language="en"`.
- Added `tests/hinglish/corpus.yaml` (440 labeled phrases across core, SMS, numbers/time, 60 Devanagari, 40 negation, 30 question, 20 ambiguous, 30 dangerous, 20 pronoun, 20 entity, 60 English, 60 chat).
- Added `tests/hinglish/record_script.md` (60 phrases), `tests/hinglish/record_audio.py` (16 kHz mono WAV), `tests/hinglish/english_baseline.json`, and git-ignored `tests/hinglish/recordings/`.

## Section 1 Verification
- STT: `App/stt_engine.py` uses `faster-whisper` `base.en` (int8, CPU). `recognize_google` is NOT in `App/speech.py` (already local-only).
- Brain: `App/conversation_engine.py:210` still has the false claim `"32 gigs of RAM, dual monitors"`.
- TTS: `App/voice_cloner.py` uses Kokoro `af_heart`; `App/tts_engine.py:126` (`clean_text_for_speech`) strips all non-ASCII (deletes Devanagari).

## Test Results & Measurements
- Full test suite: `486 passed in 48.65s` (0 failures). `telegram_bridge.py` & `telegram_extensions.py` diff: `0`.
- English router baseline (60 phrases): median `3.13 ms`, max `2047.73 ms`.
- Fallback reply latency (10 runs): median `0.01 ms`, max `1.69 ms`.
- STT `base.en` (int8, CPU): load `11.22 s`, RAM `+324.7 MB` (`86.3 -> 411.0 MB`), 1s transcribe `749.3 ms`.
- Audio WER/CER on owner recordings: `NOT TESTED` (awaiting owner recordings).

## Questions for Owner
1. Please record the 60 phrases (`python tests/hinglish/record_audio.py --take quiet` then `--take noise`) when ready for HG-1.
2. Confirm `telegram_language` should stay `"en"` (default) and whether we may proceed to **HG-1** (`continue`).
