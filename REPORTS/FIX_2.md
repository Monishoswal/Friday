# Fix Report — Milestone 2 (`REPORTS/FIX_2.md`)

- **Branch:** `fix/audit-milestones`
- **Findings Fixed / Improved:**
  - `F-005` (`App/island.py:1038-1048`): Slowed resting `_tick()` cadence from `33ms` (`30 Hz`) to `250ms` (`4 Hz`) when idle and `500ms` (`2 Hz`) when hidden, while preserving `16ms` (`60 FPS`) during animations/hover (`_on_canvas_motion` wakes at `0ms`).
  - Startup lazy-load (`App/assistant_router.py:28,489,497`): Deferred `tts_engine` import (which pulls `kokoro_onnx`, `phonemizer`, `onnxruntime`, `sounddevice`) until `mute/unmute voice` is actually called.
- **Before vs After:**
  - `import assistant_router` time: **`735.7 ms` → `347.5 ms`** (`-52.8%`).
  - Idle `_tick()` wakeups: **`30 Hz` → `4 Hz` visible / `2 Hz` hidden** (`-86%` to `-93%` timer wakeups; live idle CPU drop to be verified after restarting `PID 17148`).
- **Tests:** Full `pytest tests/` run: **`457 passed, 1 xfailed, 1 failed`** (`tests/test_music_mode.py` legacy `F-002`, next in Milestone 3) in `56.26s`.
- **Deferred & Why:** `F-011` (`models/kokoro/kokoro-v1.0.onnx` `310.45 MB`) left on disk because `App/voice_cloner.py:51-57` intentionally prioritizes FP32 on AVX-512 CPUs (your AMD Zen 5 CPU) for 4.5x faster synthesis, falling back to `int8` (`88.08 MB`) when FP32 is absent.
