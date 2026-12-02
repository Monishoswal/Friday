# Fix Report — Milestone 4 (`REPORTS/FIX_4.md`)

- **Branch:** `fix/audit-milestones`
- **Findings Verified / Improved:**
  - `F-009` (`App/speech.py`): Verified `recognize_google` and per-listen `adjust_for_ambient_noise` are already removed; `speech.py` runs 100% local `stt_engine.transcribe_numpy` (`faster-whisper`).
  - TTS First-Audio Latency (`App/voice_cloner.py:495`): Lowered `_split_into_chunks(..., max_chars=180)` (from `300`) so 2–3 sentence replies begin playing sentence 1 sooner while pre-fetching subsequent chunks in the background.
- **Before vs After:**
  - Pipelined TTS chunk threshold: `300 chars` → **`180 chars`**.
  - Added regression test `test_f009_speech_is_offline_first_and_tts_chunks_sentences` in `tests/audit/test_phase_c_findings.py`.
- **Tests:** Full `pytest tests/` run: **`461 passed, 0 failed`** in `52.22s`.
- **Deferred:** Live physical mic WER & barge-in tests remain in `AUDIT/10_owner_manual_checklist.md` (items #1–#4).
