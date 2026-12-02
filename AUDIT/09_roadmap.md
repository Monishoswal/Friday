# Phase I — Fix Roadmap (`AUDIT/09_roadmap.md`)

All findings (`F-001`–`F-011`) and top improvements grouped into standalone, independently testable milestones. **No production code changes until you approve, reorder, or remove items below.**

---

## Milestone 1 — Security, Integrity & Critical Safety Fixes (`S0`/`S1`, Low Risk)
- **Items:**
  1. `F-006` (`S0`): Serialize `read-last-hash + append` in `App/audit.py` under a file/thread lock so `verify_chain()` stays unbroken. *(Telegram-visible: no)*
  2. `F-007` (`S1`): Add regex sensitive-pattern filter in `App/clipboard_manager.py` (exclude passwords, API keys, JWTs, OTPs, card numbers from 7-day history). *(Telegram-visible: no)*
  3. `F-008` (`S1`): Replace `shell=True` / `os.system` with argument-list `subprocess.run(..., shell=False)` in `App/mirror_assistant.py:73`, `App/setup_telegram.py:68`, `App/spotify_controller.py:147,184`. *(Note: `App/telegram_bridge.py:905` is excluded unless you explicitly approve touching it. Telegram-visible: no)*
  4. `F-001` (`S1`): Fix negative/meta-discussion false positives in `App/assistant_router.py` (`"go to hell Friday"`, `"shutdown is a Windows command"`, `"shut down <app>"`, `"the server went into sleep mode..."`, `"maximize your potential"`). *(Telegram-visible: no)*
- **Files touched:** `App/audit.py`, `App/clipboard_manager.py`, `App/mirror_assistant.py`, `App/setup_telegram.py`, `App/spotify_controller.py`, `App/assistant_router.py`.
- **Tests to add / turn green:** Flip `F-001` `xfail` in `tests/audit/test_phase_c_findings.py` to passing + add regression tests for `audit` concurrency, clipboard secret filter, and all `40` negative router phrases.
- **Rollback:** `git revert <milestone-1-commit>`
- **Owner manual check:** Copy a dummy password/OTP and verify `/clip` or clipboard history does not store it; say `"go to hell Friday"` and verify Friday does not shut down.

---

## Milestone 2 — Idle CPU, RAM & Startup Performance (`S1`, Low–Medium Risk)
- **Items:**
  1. `F-005` (`S1`): Reduce idle `_tick()` wakeup rate in `App/island.py:1044` from `33ms` (`30 FPS`) to `250–500ms` when `settled` and not hovered (wake immediately on hover/state change). *(Telegram-visible: no)*
  2. Lazy-load heavy imports (`app_launcher` in `App/assistant_router.py`) and defer Kokoro/Whisper ONNX initialization in `App/tts_engine.py` / `App/stt_engine.py` to first use or background startup. *(Telegram-visible: no)*
  3. `F-011` (`S2`): Verify `tts_engine.py` uses `kokoro-v1.0.int8.onnx` (`88.08 MB`) only and remove unused `kokoro-v1.0.onnx` (`310.45 MB`) from distribution. *(Telegram-visible: no)*
- **Files touched:** `App/island.py`, `App/assistant_router.py`, `App/tts_engine.py`, `App/stt_engine.py`.
- **Tests to add:** Re-run `AUDIT/tools/phase_e_perf.py` and verify idle CPU `< 2%` and import time reduction.
- **Rollback:** `git revert <milestone-2-commit>`
- **Owner manual check:** Leave Friday idle for 10 minutes and check Task Manager CPU (`< 2%`) and RAM; verify first voice reply still works smoothly.

---

## Milestone 3 — Hotkey Consistency, Offline Router Recall & Test Suite Green (`S2`/`S3`, Low Risk)
- **Items:**
  1. `F-003` (`S2`): Fix `App/island.py:4753` to write `"hotkey_toggle"` matching `App/config.py`. *(Telegram-visible: no)*
  2. `F-004` (`S2`): Expand deterministic rules in `App/assistant_router.py` for short media/volume/Hinglish phrases (`"pause"`, `"resume"`, `"vol 50"`, `"turn volume up"`). *(Telegram-visible: no)*
  3. `F-002` (`S3`): Update stale `tests/test_music_mode.py:77` assertion for fixed-notch width so full suite is `100%` green. *(Telegram-visible: no)*
- **Files touched:** `App/island.py`, `App/assistant_router.py`, `tests/test_music_mode.py`.
- **Tests to add / turn green:** Flip `F-003` `xfail` to passing; target `>90%` documented recall on `tests/audit/corpus_router.yaml`.
- **Rollback:** `git revert <milestone-3-commit>`
- **Owner manual check:** Rebind hotkeys in Settings, restart Friday, and verify custom hotkey persists; test `"pause"`, `"resume"`, `"volume 50"`.

---

## Milestone 4 — Voice Feel & Audio Pipeline (`S1`, Medium Risk)
- **Items:**
  1. `F-009` (`S1`): Prefer local `stt_engine.py` (`faster-whisper`) over cloud `recognize_google` in `App/speech.py`, and replace per-listen `adjust_for_ambient_noise` with rolling noise floor / pre-buffer so first words aren't clipped. *(Telegram-visible: no)*
  2. Sentence-chunked TTS playback in `App/tts_engine.py` so Friday starts speaking sentence 1 while remaining sentences synthesize. *(Telegram-visible: no)*
- **Files touched:** `App/speech.py`, `App/tts_engine.py`.
- **Tests to add:** Unit tests for rolling pre-buffer & sentence-chunked TTS queue.
- **Rollback:** `git revert <milestone-4-commit>`
- **Owner manual check:** Run items #1–#4 in `AUDIT/10_owner_manual_checklist.md` (quiet/noisy room, 1m/3m wake word, barge-in).

---

## Milestone 5 — Structural Maintainability & Telegram Item (Deferred / Optional)
- **Items:**
  1. `F-010` (`S2`): Incrementally split `dispatch_remote_command` (CC=446), `_route_internal` (CC=374), and `_render` (CC=344) into helper methods, and replace critical `except: pass` blocks with logging. *(Telegram-visible: no)*
  2. **Telegram-only (`F-008` line 905):** Replace `shell=True` in `App/telegram_bridge.py:905`. **`[Telegram-visible: YES — requires explicit owner approval]`**
- **Rollback:** `git revert <milestone-5-commit>`
