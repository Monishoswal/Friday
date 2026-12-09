# HG-3: Router & LLM Intent Mapper Report

## 1. Changes Made
- Added `App/hinglish_intent_mapper.py`:
  - `parse_hinglish_confirmation` (`haan/pakka/kar do` vs `nahi/ruko/cancel`).
  - `resolve_entity_match` (`rapidfuzz` unique match + close-tie flagging).
  - `validate_intent_payload` & `map_hinglish_intent_with_llm` (fallback only, 1 call max, 6s timeout, strict JSON schema, confidence >= 0.7).
- Hooked Hinglish normalization + safety gates at the top of `AssistantRouter._route_internal` in `App/assistant_router.py`:
  - English inputs bypass Hinglish routing completely (100% unchanged).
  - Negations and ability questions never execute; ambiguous `"band karo"` asks; dangerous actions require Hinglish confirmation.
- Moved `"km"` to `AMBIGUOUS_HINDI_WORDS` in `App/hinglish_lexicon.py` so English `"10 km to miles"` stays English.
- Added `tests/test_hg3_router.py` (6 test functions).

## 2. Measured Results
- English regression (`tests/hinglish/english_baseline.json`): `60/60` intent types match (`100%`).
- Safety & follow-up tests: 0 executions on negations/questions/ambiguous `"band karo"`, confirmation gate verified, 20 pronoun follow-up chains passed, entity tie-breaking and LLM schema validation passed.
- Full pytest suite: `502 passed in 51.40s` (0 failed, 0 skipped).
- Telegram guard: `git diff --exit-code App/telegram_bridge.py App/telegram_extensions.py` passed (`0` diff).

## 3. Next
- Reply `"continue"` to start **HG-4 (Replying in Hinglish)**.
