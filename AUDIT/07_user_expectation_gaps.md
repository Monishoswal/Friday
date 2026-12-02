# Phase H — User Expectation Gap Analysis (`AUDIT/07_user_expectation_gaps.md`)

Evaluated against Siri / Google Assistant / Copilot / Raycast expectations using verified Phase A–G evidence.

## 1. Category Scores (0 = Missing, 1 = Weak, 2 = Usable, 3 = Good)

| Category | Score (0–3) | Evidence & Gaps |
|---|---:|---|
| **Conversation feel** | **2** | Groq live median `341 ms` (warm TLS) + 4-turn memory (`groq_client.py`); gaps: `speech.py` still has cloud `recognize_google` + `adjust_for_ambient_noise` per listen, and TTS waits for full reply before speaking. |
| **Understanding** | **1** | Offline router hit `65.0%` (`71.1%` documented recall) on `254`-phrase corpus with `5/40` negative false positives (`"go to hell Friday"` → shutdown, `"maximize your potential"` → window maximize); Hinglish/pronouns need Groq fallback. |
| **Capability breadth** | **2** | Strong PC/Telegram/Live Screen/Window/Spotify/Battery/Files coverage; missing native calendar, email drafts, weather widget, unit/currency converter, and system Wi-Fi/Bluetooth toggles. |
| **Trust & control** | **2** | Tier 0/1/2 approvals, PIN lock, Face Lock, `/permissions`, `/stop`; gaps: broken live audit hash chain at line 189 (`audit.py`) and no clipboard sensitive-pattern filter (`clipboard_manager.py`). |
| **Feedback & discoverability** | **2** | Dynamic Island states + Telegram `/menu`, `/help`, `typing...` feedback, `README.md`; gaps: help text/palette parity can drift and STT silence/error feedback needs clearer visual cues. |
| **Polish** | **3** | Smoked-glass Dynamic Island, fluid springs, `100%–200%` DPI geometry scaling (`island_style.py`), fixed-size music mode. |
| **Reliability & performance** | **1** | `12/12` chaos checks passed, **but** live idle CPU is `8.58%` mean (`23.4%` burst, target `<2%`) and RSS is `700–975 MB` on `46–47` threads due to `33ms` idle `_tick()` polling and eager model loading. |
| **Setup & maintenance** | **2** | `setup_wizard.py` + `Friday-Setup-Offline.exe` / `Web.exe` + `README.md`; gaps: `310 MB` duplicate fp32 Kokoro model alongside `int8`, `pip-audit` conflict in global env, no built-in config backup/restore. |

## 2. Capability Breadth Matrix

| Capability | Status | Capability | Status |
|---|---|---|---|
| Open / close apps | **Present and works** | Music control (Spotify/media) | **Present and works** |
| Web search | **Present and works** | Volume control | **Present and works** |
| Weather / Calculator / Units | **Present but weak** (web/LLM only) | Brightness / Wi-Fi / Bluetooth toggles | **Missing** |
| Time & date / Timers | **Present and works** | Screenshots / "What is on screen" | **Present and works** |
| Reminders / Alarms / Calendar | **Missing** (timers only) | File find & transfer (`/find`, `/get`) | **Present and works** |
| Notes & quick dictation | **Present and works** | Clipboard history | **Present but weak** (no secret filter) |
| Email drafts | **Missing** | Translations / Summaries | **Present but weak** (via Groq chat) |
| WhatsApp messaging | **Present and works** | Focus modes & routines | **Present and works** |

## 3. Top 20 Improvements (Ranked by Value for Effort, 100% Free & Local-First)

| # | Improvement | User Benefit | Evidence / Approach | Effort | Risk |
|---:|---|---|---|---|---|
| 1 | **Stop `33ms` idle `_tick()` polling when settled** | Drops idle CPU from `8.58%` to `<2%`, saves battery | `App/island.py:1044`: sleep `_tick()` to `250ms`–`500ms` or event-wake when `settled` & not hovered | S | Low |
| 2 | **Fix router negative false positives** | Prevents accidental shutdown/sleep/maximize on casual chat | `App/assistant_router.py`: require direct command intent + negation/quote guards (`F-001`) | S | Low |
| 3 | **Add clipboard sensitive-pattern filter** | Stops passwords/OTPs/API keys/cards from entering history | `App/clipboard_manager.py`: add regex filter before saving (`F-007`) | S | Low |
| 4 | **Fix `audit.py` hash chain lock & rotation** | Restores tamper-evident audit integrity | `App/audit.py`: thread/file lock around read-last-hash + append (`F-006`) | S | Low |
| 5 | **Eliminate `shell=True` / `os.system`** | Removes command-injection surface | `mirror_assistant.py:73`, `setup_telegram.py:68`, `spotify_controller.py:147,184` (`F-008`) | S | Low |
| 6 | **Lazy-load Kokoro/Whisper/phonemizer** | Cuts startup time (`-517ms+`) & idle RAM (`700–975 MB`) | Defer model/ONNX init until first TTS/STT call or background thread | M | Medium |
| 7 | **Remove duplicate fp32 Kokoro (`310.45 MB`)** | Saves `310 MB` disk & RAM; keep `int8` (`88 MB`) | Verify `tts_engine.py` uses `int8` only and drop fp32 from bundle | S | Low |
| 8 | **Unify `hotkey_toggle` config key** | Fixes hotkey persistence mismatch | `App/island.py:4753`: use `hotkey_toggle` matching `config.py` (`F-003`) | S | Low |
| 9 | **Fix legacy `test_music_mode.py` assertion** | Green 100% baseline test suite (`454/454`) | Update `tests/test_music_mode.py:77` for fixed notch size (`F-002`) | S | Low |
| 10 | **Fix `speech.py` per-listen noise calibration** | Stops cutting off first words after wake word | Pre-buffer ring / continuous noise floor instead of `adjust_for_ambient_noise` per turn | M | Medium |
| 11 | **Offline-first STT default over `recognize_google`** | Works without internet & faster local transcription | Prefer `stt_engine.py` (`faster-whisper`) before cloud fallback | M | Medium |
| 12 | **Sentence-streaming TTS playback** | Cuts perceived voice reply delay | Split Groq reply by sentence and start Kokoro on sentence 1 | M | Medium |
| 13 | **Defer heavy imports in `assistant_router.py`** | Cuts `735.7 ms` import cost & `846 ms` p95 spike | Lazy-import `app_launcher` inside action execution | S | Low |
| 14 | **Expand deterministic Hinglish & casual patterns** | Improves offline router recall from `71.1%` to `>90%` | Add `"pause"`, `"resume"`, `"vol 50"`, Hinglish verbs (`F-004`) | M | Low |
| 15 | **Follow-up pronoun context (`"close it"`, `"louder"`)** | Natural multi-turn control without repeating app names | Track `last_target_app` / `last_action` in `context_tracker.py` | M | Low |
| 16 | **Optional DPAPI encryption for `config.json` keys** | Protects Groq/Telegram keys at rest on Windows | `CryptProtectData` wrapper in `App/config.py` | M | Medium |
| 17 | **Split `dispatch_remote_command`, `_route_internal`, `_render`** | Improves maintainability & lowers CC (`446`, `374`, `344`) | Extract command-group handlers into focused helpers | L | Medium |
| 18 | **Reduce `405` silent `except ...: pass` blocks** | Surfaces hidden failures in logs | Replace critical `pass` blocks with throttled debug logging | M | Low |
| 19 | **Native Wi-Fi / Bluetooth / Brightness quick actions** | Closes key everyday Windows assistant gap | PowerShell/WinRT/WMI toggles via Tier 0/1 | M | Medium |
| 20 | **Built-in Config Backup & Restore in Settings** | Safe backup/migration for non-expert users | Export/import `config.json` (redacted option) in `settings_window.py` | S | Low |
