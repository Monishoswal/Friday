# HG-5: Speaking Hinglish (TTS Decision Gate)

## 1. Changes Made
- Updated `clean_text_for_speech` in `App/tts_engine.py` to preserve Devanagari (`\u0900-\u097F`) and accented Latin (`\u00C0-\u024F`) while stripping emojis and symbols.
- Evaluated 30 Hinglish replies on Kokoro-82M (`voices-v1.0.bin`); sample WAVs saved in `Cache/hg5_eval/`.

## 2. Measured Options
- **RAM:** `74.4 MB` before load -> `433.7 MB` loaded -> `522.6 MB` after 60 syntheses (0 extra disk for A/B/C).
- **Option A (Baseline `af_heart` reading Roman Hinglish):**
  - Avg latency: `788.5 ms`. Keeps single voice lock; English accent mispronounces Hindi words (`rahi`, `samajh`, `khol`).
- **Option B (Phonetic respelling + `af_heart` — Recommended):**
  - Avg latency: `782.5 ms`. Keeps single voice lock (`af_heart`), 0 extra RAM/disk, cleaner Hindi vowel pronunciation.
- **Option C (Kokoro Hindi voice `hf_alpha`/`hf_beta` for Hindi segments):**
  - Installed `voices-v1.0.bin` already has 4 Hindi voices (`hf_alpha`, `hf_beta`, `hm_omega`, `hm_psi`) and `lang="hi"` works (`True`).
  - Best Hindi accent, but breaks the single-voice lock (`af_heart` + `hf_alpha` voice switch mid-sentence) and adds segment-joining latency.

## 3. Decision Needed (Stop at Gate)
- Reply **A**, **B** (recommended), or **C** so I can implement your chosen TTS mode, or say **continue** to use **B**.
