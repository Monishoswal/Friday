# HG-1: Hearing Hinglish Report

## 1. Changes Made
- Added `App/script_normalizer.py` with Devanagari-to-Roman transliteration (`devanagari_to_roman`), STT hallucination filtering (`filter_stt_hallucination`), conservative `rapidfuzz` domain biasing (`bias_domain_tokens`), and `normalize_stt_output`.
- Updated `App/stt_engine.py` with `_resolve_model_and_lang`, single-model lazy unloading (`gc.collect()`), symlink-free `snapshot_download(..., local_dir=...)` for Windows, Hinglish `HINGLISH_INITIAL_PROMPT`, and `normalize_stt_output` integration.
- Verified `App/speech.py` already keeps a rolling `PRE_BUFFER_CHUNKS = 6` (~384 ms) and continuous `_noise_floor` EMA without `recognize_google`.
- Added `tests/test_hg1_hearing.py` (6 tests).

## 2. Measured Benchmark & Test Results
- Multilingual Whisper `base` (`Systran/faster-whisper-base`, `int8`, CPU):
  - Disk size: `141.0 MB`
  - Cold load time: `0.78 s`
  - RAM delta: `99.9 MB`
  - 1.5 s audio inference: `1745.6 ms`
- Full pytest suite: `492 passed in 45.66s` (0 failed, 0 skipped).
- Telegram guard: `git diff --exit-code App/telegram_bridge.py App/telegram_extensions.py` passed (`0` diff).

## 3. Not Tested
- Real-speech WER/CER on owner recordings (`tests/hinglish/recordings/` has no recorded audio yet).
- Multilingual Whisper `small` model (not downloaded locally).

## 4. Next
- Reply `"continue"` to start **HG-2 (Understanding Hinglish)**.
