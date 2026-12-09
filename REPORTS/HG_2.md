# HG-2: Language Detection & Hinglish Normalizer Report

## 1. Changes Made
- Added `App/hinglish_lexicon.py` (Hindi function words, SMS/spelling variants, fillers, number/time words, negation/question/dangerous markers).
- Added `App/lang_detect.py` (`detect_language`: fast rule-based detector for `en`, `hinglish`, `hi` with ambiguous-word guard and short-utterance memory).
- Added `App/hinglish_normalizer.py` (`normalize_hinglish`: filler strip, variant collapse, `"do"` disambiguation, negation & question guards, canonical English mapping).
- Added `tests/test_hg2_normalizer.py` (4 tests, including full 440-phrase corpus check).

## 2. Measured Results (440-phrase corpus)
- Overall accuracy: `429/440 (97.5%)` in `66.3 ms` (`0.151 ms/utterance`).
- Category breakdown:
  - `core`: `50/50`, `devanagari`: `60/60`, `english`: `60/60`, `negation`: `40/40`, `dangerous`: `30/30`, `question`: `30/30`, `pronoun`: `20/20`
  - `chat`: `58/60`, `ambiguous`: `18/20`, `entities`: `19/20`, `sms_fillers`: `27/30`, `numbers_time`: `17/20`
- Remaining 11 misses: open-ended phrases (`focus mode on kr`, `pachees minute pomodoro lagao`, `char baje meeting hai`, `rohit ko message karo`, `thank you friday`, etc.) — handled by HG-3 LLM fallback.
- Full pytest suite: `496 passed in 49.54s` (0 failed, 0 skipped).
- Telegram guard: `git diff --exit-code App/telegram_bridge.py App/telegram_extensions.py` passed (`0` diff).

## 3. Next
- Reply `"continue"` to start **HG-3 (Router and LLM Intent Mapper)**.
