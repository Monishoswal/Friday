# HG-4: Hinglish Replies Report

## 1. Changes Made
- Added `App/hinglish_replies.py`: 24 template families (4-5 variants each), ring-buffer non-repeating `_pick`, `genderize_hinglish` (`female` default / `male`), `choose_reply_language`, and `localize_plan_reply`.
- Added `App/hinglish_persona.py`: Hinglish LLM system prompt with 8 few-shot examples, 6-turn history builder, and `sanitize_hinglish_reply` (no Devanagari, no markdown/emojis, max 2 short sentences).
- Updated `App/conversation_engine.py`: removed false `"32 gigs of RAM"` claim, added `get_hinglish_fallback` (Hinglish jokes, fatigue, small talk, flirt, opt-in savage).
- Hooked `localize_plan_reply` into `App/assistant_router.py` for non-English inputs.
- Added `tests/test_hg4_replies.py` (6 tests).

## 2. Measured Results
- Full pytest suite: `508 passed in 43.15s` (0 failed, 0 skipped).
- Automatic checks: 0 Devanagari leaks, 0 markdown/emoji leaks, gender agreement verified, ring-buffer non-repetition verified.
- Telegram guard: `git diff --exit-code App/telegram_bridge.py App/telegram_extensions.py` passed (`0` diff).
- Not tested yet: owner blind-rating of 50 replies (1-5 scale) and joke list approval.

## 3. Next
- Reply `"continue"` to start **HG-5 (Speaking Hinglish — TTS decision gate)**.
