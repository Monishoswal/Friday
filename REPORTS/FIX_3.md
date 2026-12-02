# Fix Report — Milestone 3 (`REPORTS/FIX_3.md`)

- **Branch:** `fix/audit-milestones`
- **Findings Fixed:**
  - `F-003` (`App/island.py:4753`): Fixed `config_data["hotkey_toggle_visibility"]` → `config_data["hotkey_toggle"]` to match `App/config.py`.
  - `F-004` (`App/assistant_router.py:935-975, 1004-1013`): Expanded offline deterministic rules for short media/volume phrasings (`"Pause the music"`, `"resume"`, `"continue playing"`, `"volume 50 percent"`, `"vol 50"`, `"turn volume up"`, `"turn it down a bit"`).
  - `F-002` (`tests/test_music_mode.py:77-78`): Updated legacy `enter_music_mode` test to assert fixed-notch dimensions (`1.0 x 1.0`).
- **Before vs After:**
  - Full `pytest tests/`: `457 passed, 1 failed, 1 xfailed` → **`460 passed, 0 failed, 0 xfailed`** in `57.29s`.
  - D1 254-phrase offline corpus: `66.1%` (`71.1%` doc recall) → **`69.3%` (`77.7%` doc recall)**.
- **Deferred:** None in Milestone 3.
