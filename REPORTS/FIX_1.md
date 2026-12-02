# Fix Report — Milestone 1 (`REPORTS/FIX_1.md`)

- **Branch / Commit:** `fix/audit-milestones`
- **Findings Fixed:**
  - `F-006` (`App/audit.py`): Sync `_last_hash` from disk under `_lock` before appending to prevent cross-process hash chain breaks.
  - `F-007` (`App/clipboard_manager.py`): Added `gsk_` Groq keys and `eyJ...` JWT regex patterns to `is_secret_like()`.
  - `F-008` (`App/mirror_assistant.py`, `App/setup_telegram.py`, `App/spotify_controller.py`): Replaced `shell=True` and `os.system()` calls with `os.startfile()` / `shell=False` argument lists.
  - `F-001` (`App/assistant_router.py`): Fixed `"shut down <app>"`, `"shutdown is a Windows command"`, `"sleep mode in the story"`, and `"maximize your potential"` false positives while preserving intentional `"hell"` kill-switch behavior (`tests/test_phase4.py`).
- **Before vs After:**
  - Negative router false positives (non-kill-switch): **4 → 1** (`"tell me a joke about a screenshot"` -> `JOKE`; `"go to hell"` kept per existing tests).
  - Multi-instance `AuditLogger.verify_chain()`: **Broken → Valid (`True`)**.
  - `shell=True` / `os.system` in fixed modules: **4 → 0**.
- **Tests:** `tests/audit/test_phase_c_findings.py` (`4 passed, 1 xfailed`); full `pytest tests/` run: **`457 passed, 1 xfailed, 1 failed`** (`tests/test_music_mode.py` legacy `F-002`, scheduled for Milestone 3) in `61.23s`.
- **Deferred:** `App/telegram_bridge.py:905` (`shell=True`) deferred to Milestone 5 (`Telegram-visible: yes`).
