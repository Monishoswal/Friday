# Milestone UI-0 Report: Safety Net & Baseline

- **Status**: Completed UI-0 (Safety net, baseline telemetry, config keys, island_style.py skeleton).
- **Files Created / Changed**:
  - `App/config.py` & `App/config.json`: Added `ui_style` ("apple"), `ui_accent` ("#64D2FF"), `ui_eye_scale` (1.0).
  - `App/island_style.py`: Created module with Section 3 tokens, font cache, 3° capsule/squircle math, body/aura helpers.
  - `App/island.py`: Checked render loop architecture; ready for branch-by-branch in-place integration.
- **Telegram Safety (Rule 3)**:
  - `App/telegram_bridge.py`: strictly **0 git diff**.
  - `App/telegram_extensions.py`: strictly **0 git diff**.
- **Test Suite (Rule 2)**:
  - **362 / 362 passed** (0 failed, 0 regressions) in 43.58 seconds.
- **Real Measurements (Rule 7)**:
  - System CPU (idle): **37.2%**
  - System RAM: **70.3%** used (**9,919.2 MB** / 14,102 MB)
  - Polygon generation time: **0.023 ms** per call (480x280 squircle/capsule path)
  - Classic `_tick` idle rate: **80 ms** / tick (~12.5 Hz continuous redraw loop)
  - Target for UI-1: scene-signature redraw skipping (~0 continuous redraws when idle/settled)
- **Open Questions / Notes**:
  - Will proceed to UI-1: pure black body, remove cyan halo/rim/inner plate, hook `island_style` directly into `_render` and `_update_mode_targets`, scene-signature skipping.
