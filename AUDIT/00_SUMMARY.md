# Friday Master Audit — Executive Scorecard (`AUDIT/00_SUMMARY.md`)

**Environment:** Owner's Windows 11 laptop (`13.77 GB` RAM, `6C/12T` AMD64, Python `3.13.14`), pre-audit snapshot `b436f4b`.

## 1. Top 10 Findings
1. **F-006 (S0 Security):** Live audit log hash chain broken at line 189 (`audit_logger.verify_chain()` → `False`).
2. **F-005 (S1 Perf):** Live idle CPU averages **8.58%** (`23.4%` burst, target `<2%`) & **700.8–975.0 MB** RAM on `46–47` threads (`island.py:1044` 33ms tick).
3. **F-001 (S1 Router):** Casual/negative phrases trigger destructive actions (`"go to hell Friday"` → `FRIDAY_SHUTDOWN`, `5/40` negative FP — misses 0 target).
4. **F-007 (S1 Security):** `clipboard_manager.py` lacks a sensitive-pattern filter (passwords/OTPs/tokens stored in 7-day history).
5. **F-008 (S1 Security):** `shell=True` / `os.system` flagged by Bandit HIGH (`mirror_assistant.py:73`, `setup_telegram.py:68`, `spotify_controller.py:147,184`, `telegram_bridge.py:905`).
6. **F-009 (S1 Voice):** `speech.py` uses cloud `recognize_google` and per-listen `adjust_for_ambient_noise` (clips first words).
7. **F-004 (S2 Router):** Offline 254-phrase corpus achieved `65.0%` (`71.1%` documented recall); short media/volume phrases fall back to chat.
8. **F-003 (S2 UI/Config):** `island.py:4753` writes `hotkey_toggle_visibility`, while `config.py` uses `hotkey_toggle`.
9. **F-010 (S2 Maintainability):** Extreme cyclomatic complexity (`dispatch_remote_command` CC=446, `_route_internal` CC=374, `_render` CC=344) + `405` silent `except: pass`.
10. **F-011 (S2 Packaging):** Duplicate `310.45 MB` fp32 Kokoro model stored alongside `88.08 MB` int8 model.

## 2. Pass / Fail Counts
- **Existing Suite (3 runs):** `453 passed, 1 failed, 0 skipped` (`0` flaky); overall coverage **`47%`** (`23,420` stmts).
- **Phase D Matrix (`33` rows):** **`21 PASS`**, **`10 FAIL`**, **`2 NOT TESTED`**.
- **Phase F Chaos (`12` scenarios):** **`12 PASS`**, **`0 FAIL`**.

## 3. Latency Timeline (Biggest Delay Named)
- **Biggest measured delay:** Cold import/init (`assistant_router` `735.7 ms`, `tts_engine` `517.2 ms`) and cold TLS (`Groq` `762.4 ms` cold vs `159–341 ms` warm; `Telegram` `3.76 s` cold vs `470–530 ms` warm).
- **Local route:** `2.81 ms` median (`58.20 ms` p95). **Groq live:** `341.30 ms` median (meets `<2.5s` target). **Groq-down fallback:** `2.36 ms` median (`846.01 ms` p95).

## 4. Idle CPU, RAM & Disk vs Targets
| Metric | Measured | Proposed Target | Status |
|---|---|---|---|
| Idle CPU (`PID 17148`) | **8.58%** mean (`23.4%` burst) | `< 2%` | **MISSES** |
| Idle RAM (`PID 17148`) | `700.8 – 975.0 MB` (`46–47` threads) | — | High for 8 GB laptop |
| Disk Footprint | `App` `5.97 MB`, `models` `571.77 MB`, `Cache` `2.94 MB`, `installer` `2.95 GB` | — | `310 MB` duplicate Kokoro |

## 5. User Expectation Scores (0–3)
| Conversation | Understanding | Capabilities | Trust/Control | Feedback | Polish | Reliability/Perf | Setup |
|---:|---:|---:|---:|---:|---:|---:|---:|
| **2** | **1** | **2** | **2** | **2** | **3** | **1** | **2** |

## 6. Top 20 Improvements
See full ranked table in [07_user_expectation_gaps.md](file:///C:/Users/Monish/Downloads/Friday/AUDIT/07_user_expectation_gaps.md#L33-L56) (#1 Idle `_tick()` 33ms→500ms, #2 Router negative guards, #3 Clipboard secret filter, #4 Audit hash lock, #5 Remove `shell=True`, #6 Lazy-load TTS/STT, #7 Drop duplicate 310MB Kokoro, etc.).

## 7. Not Tested & Why
- `pip-audit`: conflicting dependency versions in global `pip freeze` (`AUDIT/static/pip_audit.txt`).
- Live mic WER / 1m–3m wake word / barge-in / audio playback latency / 2-hr live idle soak / charger 94%–95% / multi-monitor & lid sleep: requires physical hardware/human speech (in [10_owner_manual_checklist.md](file:///C:/Users/Monish/Downloads/Friday/AUDIT/10_owner_manual_checklist.md)).
