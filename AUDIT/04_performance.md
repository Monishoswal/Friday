# Phase E — Performance & Lag Analysis (`AUDIT/04_performance.md`)

**Target Hardware:** Owner's Windows 11 laptop (`13.77 GB` RAM, `6C/12T` AMD64, Python `3.13.14`).

## 1. Latency Timeline (20-Run Harness, `AUDIT/tools/phase_e_perf.py`)

| Scenario | Stage | Median (ms) | P95 (ms) | Target Status |
|---|---|---:|---:|---|
| Local command (`"open notepad"`) | Router (`classify_and_route`) | 2.811 | 58.195 | Meets `<1.5s` (mocked exec) |
| Local command (`"open notepad"`) | Mocked `app_launcher.launch` | 0.363 | 0.768 | — |
| Groq live answer (`"Reply with just: OK"`) | `groq_client.chat` (3 runs: 762.4, 159.4, 341.3 ms) | 341.298 | 762.400 | Meets `<2.5s` (warm TLS) |
| Groq-down fallback | Router fallback | 2.355 | 846.009 | Cold lazy-import spike on p95 |
| Telegram command (`/status`, mocked bridge) | `dispatcher.dispatch_remote_command` | 0.173 | 0.997 | — |
| End-of-speech → STT → TTS first audio | Live audio pipeline | `NOT TESTED` | `NOT TESTED` | Delegated to Manual Checklist |

## 2. Startup & Slowest 15 Imports (`python -X importtime`)

| Rank | Module | Cumulative (ms) | Self (ms) | Lazy-Load Candidate |
|---:|---|---:|---:|---|
| 1 | `assistant_router` | 735.7 | 3.1 | Defer heavy sub-imports (`app_launcher`) |
| 2 | `tts_engine` | 517.2 | 0.9 | Background/lazy load ONNX & phonemizer |
| 3 | `voice_cloner` | 515.0 | 1.7 | Load only when TTS/cloning used |
| 4 | `sounddevice` | 165.4 | 163.5 | PortAudio init in audio worker |
| 5 | `kokoro_onnx` | 164.3 | 1.7 | Background load |
| 6 | `app_launcher` | 112.9 | 4.1 | Background index load |
| 7 | `telegram_bridge` | 110.1 | 1.7 | Background thread |
| 8 | `numpy` | 89.3 | 2.7 | Shared by audio/STT/TTS |
| 9 | `requests` | 80.4 | 1.0 | — |
| 10 | `kokoro_onnx.tokenizer` | 78.2 | 0.6 | Background load |
| 11 | `phonemizer` | 76.0 | 1.4 | Background load |
| 12 | `phonemizer.phonemize` | 74.5 | 0.9 | Background load |
| 13 | `phonemizer.backend` | 73.6 | 1.0 | Background load |
| 14 | `onnxruntime` | 73.6 | 1.7 | Background load |
| 15 | `phonemizer.backend.espeak.espeak` | 70.5 | 1.0 | Background load |

- Full cold start time to GUI ready: `NOT TESTED` (live instance `PID 17148` already running).

## 3. Idle & Motion (`PID 17148` + `App/island.py`)

| Metric | Measured Value | Target | Status | Root Cause |
|---|---:|---:|---|---|
| Live Idle CPU (Phase A, 5x 2s) | 8.58% mean (5.5–10.9%) | < 2% | **MISSES** | `_tick()` wakes every 33ms (`30 FPS`) even when settled (`App/island.py:1044`) + 46–47 threads |
| Live Snapshot CPU (Phase E, 1s) | 23.4% burst | < 2% | **MISSES** | Active audio/render/background polling |
| Live RSS RAM | 700.8 – 975.0 MB | — | High for 8 GB laptop | In-process Whisper + Kokoro ONNX + OpenCV + 46–47 threads |
| Live Threads / Handles | 46–47 threads / 1,878–1,884 handles | — | High | Eager multi-thread subsystem startup |
| `draw_apple_body` (50 mocked frames) | 0.011 ms median / 0.269 ms p95 | < 16 ms | Meets | Canvas skip-render (`_last_scene_sig`) avoids redraw when settled |
| 30-min / 2-hr live idle soak | `NOT TESTED` | < 5% growth | `NOT TESTED` | Delegated to Manual Checklist |

## 4. Short Memory Soak (`tracemalloc`, 50 Simulated Commands)

| Allocation Site | Size Diff (KB) | Count Diff |
|---|---:|---:|
| `<frozen importlib._bootstrap>:488` | +185.26 | +1,609 |
| `json/encoder.py:259` | +47.27 | +1,210 |
| `json/encoder.py:336` | +19.77 | +110 |
| `<frozen importlib._bootstrap_external>:128` | +16.89 | +78 |
| `json/encoder.py:280` | +12.91 | +79 |
| `json/encoder.py:417` | +12.55 | +78 |
| `json/encoder.py:226` | +12.39 | +109 |
| `json/encoder.py:344` | +8.59 | +55 |
| `unittest/mock.py:2199` | +8.10 | +78 |

## 5. Disk, Network & Resource Limits

| Category | Measured / Code-Verified | Notes |
|---|---|---|
| Disk Footprint | `App/` 5.97 MB, `models/` 571.77 MB, `Cache/` 2.94 MB (`38` files), `installer/` 2.95 GB, `.git/` 129.86 MB | `installer/` + duplicate Kokoro (`int8` + fp32 `310.45 MB`) dominate disk |
| Network Idle Rate | Telegram long-poll `getUpdates` (`timeout=25s`), zero idle Groq requests | Warm keep-alive session in `TelegramBridge` & `GroqClient` |
| <1 GB Free RAM / 100% CPU / Battery Saver | `NOT TESTED` | Simulated resource starvation not run in-session |
