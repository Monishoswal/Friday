# Phase A — Project Inventory (`AUDIT/00_inventory.md`)

- **Total Python modules in `App/`:** 73
- **Total lines in `App/*.py`:** 38908
- **Verification note:** All counts, imports, threads, and config keys below are verified from AST/regex inspection of `App/*.py`.

## 1. Module Inventory (`App/*.py`)

| Module | Lines | Bytes | Purpose (docstring) | Local Imports | Imported By | Threads/Timers | Tk `.after` | Network | Win32/COM | File Writes | Config Keys |
|---|---:|---:|---|---|---|---:|---:|---|---|---:|---|
| `App/actions.py` | 53 | 1532 | Action Dispatcher & Approval Controller | — | — (entrypoint/unused) | 0 | 0 | — | — | 2 | — |
| `App/app_awareness.py` | 206 | 6912 | Foreground Application Awareness for Friday Desktop AI Agent (Milestone M7) | config | dispatcher, screen_interactor | 1 | 0 | — | win32gui, win32process | 0 | app_awareness_enabled, app_awareness_exclude, app_awareness_store_titles |
| `App/app_brain.py` | 269 | 9948 | Friday Desktop App Brain & Universal Application Controller | app_launcher, context_tracker | dispatcher, island, telegram_extensions | 0 | 0 | urllib.parse | ctypes. | 1 | — |
| `App/app_launcher.py` | 885 | 37878 | — | cache_manager, context_tracker, island, memory_store, window_automator | app_brain, assistant_router, bridge, dispatcher, friday_sentinel, island... | 1 | 0 | urllib.parse | SetWindowPos, ShowWindow, ctypes. | 1 | — |
| `App/approvals.py` | 231 | 9125 | Inline Approval Manager for Friday Desktop AI Agent | config, security | clipboard_sync, dispatcher, file_transfer, island, routines, task_coordinator... | 2 | 0 | — | — | 0 | telegram_allowed_user_id |
| `App/assistant_router.py` | 2198 | 114745 | Assistant Intent Router for Friday (Dynamic Island) | app_launcher, context_tracker, conversation_engine, conversation_memory, diagnostics, groq_client... | dispatcher, island, test_mic | 0 | 0 | urllib.parse | — | 0 | — |
| `App/audit.py` | 259 | 10328 | Audit Logging & Tamper-Evident Chain Engine for Friday | — | clipboard_manager, clipboard_sync, diagnostics, dispatcher, file_transfer, history_view... | 0 | 0 | — | — | 1 | — |
| `App/aura.py` | 238 | 9019 | Notch Aura Engine for Friday Desktop AI Agent (Dynamic Island) | island | aura_demo, dispatcher, island, routines, telegram_bridge, wake_word | 0 | 0 | — | — | 0 | — |
| `App/aura_demo.py` | 118 | 4344 | Friday Desktop AI Agent - Notch Aura Demo & Benchmark | aura, island | — (entrypoint/unused) | 0 | 2 | — | — | 0 | — |
| `App/battery_service.py` | 456 | 20646 | Battery Telemetry & Background Sentinel Service for Friday Desktop Assistant. | — | dispatcher, friday_sentinel, island, island_apple, telegram_extensions | 1 | 0 | — | ctypes. | 0 | — |
| `App/bridge.py` | 350 | 14293 | Antigravity Active Bridge (Dynamic Port CDP & Resilient Injection) | app_launcher, clipboard_manager, config | dispatcher, island, telegram_bridge | 0 | 0 | urllib.request | ctypes. | 1 | bridge_allow_focus_fallback |
| `App/cache_manager.py` | 469 | 20136 | Centralized Cache & Ephemeral Storage Architecture for Friday AI. | — | app_launcher, context_tracker, conversation_memory, dispatcher, island, screen... | 0 | 0 | — | — | 5 | — |
| `App/clipboard_manager.py` | 468 | 17656 | Smart Clipboard Sentinel & Clipboard 2.0 Engine for Friday AI Dynamic Island (Milestone M5) | audit, config | bridge, dispatcher, island, screen_interactor | 1 | 0 | — | ctypes. | 1 | clipboard_history_enabled, clipboard_history_expiry_days, clipboard_history_limit |
| `App/clipboard_sync.py` | 243 | 9596 | Clipboard Synchronization Engine for Friday Desktop AI Agent | approvals, audit, config, security | dispatcher, telegram_bridge | 1 | 2 | — | — | 1 | clipboard_sync_auto, telegram_allowed_user_id |
| `App/config.py` | 171 | 6398 | Configuration & Persistence for Antigravity Island | — | app_awareness, approvals, bridge, clipboard_manager, clipboard_sync, conversation_engine... | 0 | 0 | — | — | 2 | — |
| `App/context_tracker.py` | 158 | 6421 | Context Tracking & Desktop State Awareness for Friday. | cache_manager | app_brain, app_launcher, assistant_router, groq_client, island | 1 | 0 | — | — | 1 | — |
| `App/conversation_engine.py` | 604 | 38527 | Conversation & Persona Dialogue Engine for Friday | config, conversation_memory | assistant_router | 0 | 0 | — | — | 0 | active_persona |
| `App/conversation_memory.py` | 479 | 19890 | Conversation & User Memory Engine for Friday | cache_manager, config | assistant_router, conversation_engine, dispatcher, groq_client | 2 | 0 | — | — | 2 | — |
| `App/diagnostics.py` | 180 | 6292 | System Diagnostics Engine for Friday Desktop AI Agent (Milestone M8) | audit, config | assistant_router, dispatcher | 0 | 0 | — | — | 0 | pin_hash, stt_model, telegram_allowed_user_id, telegram_bot_token |
| `App/dispatcher.py` | 2169 | 122556 | Universal Command Dispatcher for Friday Desktop AI Agent | app_awareness, app_brain, app_launcher, approvals, assistant_router, audit... | island, telegram_bridge | 2 | 7 | — | ctypes. | 2 | clipboard_history_enabled, clipboard_sync_auto, enabled, notes_dir, quiet_hours... |
| `App/face_security.py` | 472 | 18626 | Biometric Face Lock & Face Recognition Engine for Friday Desktop AI Agent (BruceB) | config, permissions, security | dispatcher, island, security, settings_window, telegram_extensions | 0 | 0 | — | — | 3 | face_lock_confidence_threshold, face_lock_enabled, face_lock_enrolled, pin_unlock_minutes |
| `App/file_finder.py` | 726 | 28115 | Smart File Finder for Friday Desktop AI Agent (Milestone M6) | config, security | dispatcher, island, palette | 1 | 0 | — | win32file | 1 | allowed_dirs, file_index_dirs, file_index_enabled, file_index_max_file_mb |
| `App/file_transfer.py` | 769 | 31095 | File Transfer Engine for Friday Desktop AI Agent | approvals, audit, config, security, telegram_bridge | dispatcher, island, telegram_bridge, telegram_extensions | 0 | 0 | — | — | 1 | allowed_dirs, inbox_dir, max_receive_mb, max_send_mb |
| `App/friday_sentinel.py` | 534 | 23057 | Friday Sentinel Daemon (App/friday_sentinel.py) | app_launcher, battery_service, location_service | — (entrypoint/unused) | 0 | 0 | urllib.parse, urllib.request | ctypes. | 1 | telegram_allowed_user_id, telegram_bot_token, telegram_enabled |
| `App/game_detector.py` | 61 | 2032 | Game & Fullscreen Application Sentinel for Antigravity Island | — | island | 0 | 0 | — | ctypes. | 0 | — |
| `App/ghost_cursor.py` | 604 | 20725 | Friday Visual Ghost Cursor & Remote Virtual Mouse Engine (BruceB) | config | dispatcher, island, live_screen_server, screen_interactor, telegram_extensions | 2 | 2 | — | SendInput, SetWindowPos, ctypes., win32_mouse_input | 1 | ghost_cursor_enabled |
| `App/groq_client.py` | 318 | 14785 | High-Speed Cloud AI Engine for Friday (Groq API Integration) | config, context_tracker, conversation_memory | assistant_router, screen_interactor, setup_groq | 0 | 0 | requests.Session, requests.adapters | — | 0 | active_persona, groq_api_key, groq_enabled, groq_model |
| `App/history_view.py` | 175 | 6565 | Unified History Viewer for Friday Desktop AI Agent (Milestone M8) | audit, routines, task_coordinator | assistant_router, dispatcher | 0 | 0 | — | — | 1 | — |
| `App/hotkey.py` | 229 | 8273 | Global Hotkey Manager for Windows | — | island | 0 | 0 | — | ctypes. | 0 | — |
| `App/inspector.py` | 96 | 3303 | Window Context Inspector (Inspired by TwoCode) | — | island | 0 | 0 | — | ctypes. | 0 | — |
| `App/island.py` | 5287 | 260990 | Antigravity Dynamic Island (Universal Desktop Copilot Edition) | app_brain, app_launcher, approvals, assistant_router, audit, aura... | app_launcher, aura, aura_demo | 16 | 57 | socket., urllib.parse | SetWindowPos, ShowWindow, ctypes. | 2 | active_hearing, eye_style, fixed_size, sound_enabled, telegram_allowed_user_id... |
| `App/island_apple.py` | 1041 | 45109 | Apple-Style Dynamic Island Renderer (island_apple.py) | battery_service, spotify_controller | island | 0 | 2 | — | ctypes. | 0 | — |
| `App/island_style.py` | 1150 | 51083 | Friday Island — Apple Style Design Tokens & Drawing Helpers | — | island, settings_window | 0 | 0 | — | — | 0 | — |
| `App/live_screen_server.py` | 1488 | 48725 | Live Screen & Touch Trackpad Web Server for Friday Desktop AI Agent (BruceB). | ghost_cursor, screen, telegram_extensions | dispatcher, island, settings_window, telegram_extensions | 3 | 0 | cloudflared, socket., urllib.parse | — | 0 | — |
| `App/llm_router.py` | 248 | 9557 | Optional Local AI (Ollama) Intent Router for Friday (Milestone M9) | config | assistant_router | 0 | 0 | requests.get | — | 0 | local_ai_enabled, local_ai_host, local_ai_model |
| `App/location_service.py` | 739 | 35977 | Real-Time GPS Location & Nearby Places Engine for Friday Desktop Assistant. | config | dispatcher, friday_sentinel, island, telegram_extensions | 0 | 0 | urllib.parse, urllib.request | — | 1 | telegram_allowed_user_id, telegram_bot_token |
| `App/mascot.py` | 325 | 12977 | Antigravity Mascot - Cosmo (Aura Eyes Engine) | — | island | 0 | 0 | — | — | 0 | — |
| `App/memory_store.py` | 343 | 13795 | Memory of Habits Engine for Friday Desktop AI Agent | config | app_launcher, dispatcher, spotify_controller | 4 | 0 | — | — | 2 | memory_enabled |
| `App/mirror_assistant.py` | 107 | 4427 | Mirror Assistant & Camera Compliment Engine for Friday AI | — | assistant_router, island, telegram_bridge | 1 | 0 | — | — | 0 | — |
| `App/notifier.py` | 308 | 11587 | Phone Alerts Engine for Friday Desktop AI Agent | config | telegram_bridge | 1 | 0 | — | — | 1 | alerts, battery_critical_pct, battery_low_pct, enabled, quiet_hours... |
| `App/ocr.py` | 342 | 12569 | Native Windows OCR Engine for Antigravity Island | — | island, screen_interactor, speech | 1 | 0 | — | ShowWindow | 1 | — |
| `App/palette.py` | 272 | 12448 | Command Palette Overlay for Friday Dynamic Island (Milestone M5) | app_launcher, file_finder | dispatcher, island, telegram_bridge | 0 | 0 | — | — | 0 | — |
| `App/permissions.py` | 442 | 18151 | Permissions & Action Classification for Friday Desktop AI Agent (Milestone M2 / M8) | config | assistant_router, dispatcher, face_security, island, telegram_extensions | 0 | 0 | — | — | 1 | action_permissions_overrides, permissions |
| `App/routines.py` | 481 | 20130 | — | app_launcher, approvals, audit, aura, screen, security... | assistant_router, dispatcher, history_view, island, security, telegram_bridge... | 3 | 0 | — | comtypes | 1 | — |
| `App/screen.py` | 163 | 5500 | Screen Context Capture Engine for Friday AI Dynamic Island (Milestone M3) | cache_manager, config | island, live_screen_server, routines, screen_interactor, telegram_bridge, telegram_extensions | 0 | 0 | — | ctypes. | 1 | screen_assistance_enabled |
| `App/screen_interactor.py` | 451 | 17741 | Screen Perception and Interaction Engine for Friday AI Dynamic Island (Hybrid Powerhouse) | app_awareness, app_launcher, clipboard_manager, config, ghost_cursor, groq_client... | dispatcher, island, telegram_extensions | 0 | 0 | — | ShowWindow, ctypes. | 0 | — |
| `App/security.py` | 400 | 17365 | Security Core for Friday Desktop AI Agent | config, face_security, routines | approvals, clipboard_sync, dispatcher, face_security, file_finder, file_transfer... | 0 | 0 | — | — | 2 | allowed_dirs, pin_hash, pin_lockout_minutes, pin_lockout_until, pin_max_attempts... |
| `App/settings_window.py` | 1830 | 88763 | Friday Settings Window — macOS Split-Pane Standalone Architecture (Polished & Soft Edition) | cache_manager, config, face_security, island_style, live_screen_server, startup... | island | 7 | 21 | requests.get, requests.post | ctypes. | 1 | eye_style, ui_accent |
| `App/setup_groq.py` | 86 | 3422 | Groq API Setup & Diagnostic Utility for Friday | config, groq_client | — (entrypoint/unused) | 0 | 0 | — | — | 0 | — |
| `App/setup_models.py` | 76 | 2880 | Offline Model Setup Script for Friday Desktop AI Agent | config | — (entrypoint/unused) | 0 | 0 | urllib.request | — | 1 | stt_model |
| `App/setup_telegram.py` | 81 | 3030 | Interactive Telegram Bot Setup Wizard for Friday | config | — (entrypoint/unused) | 0 | 0 | requests.get | — | 1 | — |
| `App/setup_wizard.py` | 304 | 12536 | Friday AI — First-Run Setup & Credentials Wizard | config | island | 0 | 0 | urllib.error, urllib.request | — | 2 | groq_api_key, telegram_allowed_user_id, telegram_bot_token |
| `App/sound.py` | 188 | 5824 | Antigravity Island - Sound Notification System | — | island | 5 | 0 | — | — | 0 | — |
| `App/sound_controller.py` | 326 | 13550 | Master Sound & Audio Controller for Friday Desktop Assistant. | — | dispatcher, island, telegram_extensions | 0 | 0 | — | comtypes, ctypes. | 0 | — |
| `App/speech.py` | 541 | 22317 | Real-Time Speech-to-Text Recognition for Friday (Dynamic Island) | config, ocr, spotify_controller, stt_engine, tts_engine, voice_cloner | island | 3 | 0 | — | — | 0 | audio_input_device |
| `App/spotify_controller.py` | 310 | 12365 | Spotify & Media Controller for Friday | app_launcher, memory_store | dispatcher, island, island_apple, routines, speech, telegram_bridge | 2 | 0 | urllib.parse | ShowWindow, ctypes. | 0 | — |
| `App/startup.py` | 169 | 5829 | Windows Startup Manager for Friday (Antigravity Island) | — | island, settings_window | 0 | 0 | — | — | 2 | — |
| `App/stt_engine.py` | 230 | 8898 | Local Offline Speech-to-Text Engine for Friday Desktop AI Agent | config, tts_engine | speech, telegram_bridge, test_mic | 2 | 0 | — | — | 1 | stt_model |
| `App/system_power.py` | 66 | 2824 | System Power & Workstation Management for Friday | — | dispatcher, island, routines, telegram_bridge | 0 | 0 | — | ctypes. | 0 | — |
| `App/task_coordinator.py` | 267 | 9744 | Task Coordinator Engine for Friday Desktop Automation (Milestone M5) | approvals, audit, config | dispatcher, history_view, island | 1 | 0 | — | — | 1 | task_history_limit, task_queue_limit |
| `App/telegram_bridge.py` | 1123 | 53482 | Private Telegram Bot Gateway for Friday (Dynamic Island) | app_launcher, approvals, audit, aura, bridge, clipboard_sync... | file_transfer, island | 9 | 4 | requests.Response, requests.Session, requests.adapters, urllib.parse | ctypes. | 2 | notes_dir, telegram_allowed_user_id, telegram_bot_token, telegram_enabled |
| `App/telegram_extensions.py` | 2226 | 118809 | Telegram Extensions Engine for Friday AI (Dynamic Island) | app_brain, app_launcher, battery_service, cache_manager, config, face_security... | dispatcher, island, live_screen_server | 0 | 6 | — | ctypes. | 1 | — |
| `App/test_mic.py` | 254 | 9467 | Friday Microphone & Hearing Diagnostic Utility | assistant_router, stt_engine | — (entrypoint/unused) | 0 | 0 | — | — | 0 | — |
| `App/timer.py` | 231 | 6931 | Dynamic Island Pomodoro & Focus Timer | — | assistant_router, island, telegram_bridge, work_status | 1 | 0 | — | — | 0 | — |
| `App/tts_engine.py` | 335 | 13498 | Text-to-Speech (TTS) Voice Engine for Friday (Dynamic Island) | config, voice_cloner | assistant_router, dispatcher, island, settings_window, speech, stt_engine... | 1 | 0 | — | comtypes, win32com | 0 | — |
| `App/undo_manager.py` | 203 | 7623 | Safe Undo & Recovery Manager for Friday Desktop AI Agent (Milestone M7) | — | — (entrypoint/unused) | 0 | 0 | — | — | 2 | — |
| `App/user_profile.py` | 130 | 5958 | User Profile, Agent Persona & Behavioral Knowledge Base for Friday | — | assistant_router | 0 | 0 | — | — | 0 | — |
| `App/voice_cloner.py` | 621 | 24015 | Voice Cloner and Offline Neural TTS Engine for Friday. | cache_manager | settings_window, speech, tts_engine | 2 | 0 | — | — | 2 | — |
| `App/wake_word.py` | 168 | 6020 | Local Offline Wake Word Detection Engine for Friday Desktop AI Agent | aura, config | dispatcher, island | 1 | 2 | — | — | 1 | wake_word_enabled, wake_word_model, wake_word_threshold |
| `App/watcher.py` | 290 | 12531 | Antigravity Session Watcher | — | island | 0 | 0 | — | — | 0 | — |
| `App/web_assistant.py` | 235 | 11800 | Web Assistant & Downloader for Friday (Dynamic Island) | — | assistant_router, island, telegram_bridge | 1 | 0 | urllib.parse, urllib.request | — | 1 | — |
| `App/window_automator.py` | 670 | 22299 | Cross-App Window Automator for Antigravity Island (Extended for Milestone M7) | app_launcher | app_launcher, dispatcher, island, screen_interactor, telegram_extensions | 0 | 0 | — | ShowWindow, ctypes., win32con, win32gui | 0 | — |
| `App/work_status.py` | 173 | 7660 | Work Status Inspector for Friday Desktop AI Assistant | timer | assistant_router, island, telegram_bridge | 0 | 0 | — | — | 0 | — |

## 2. Unreferenced Modules & Vulture Dead-Code Candidates (Verify Before Deleting)

### Modules with 0 static `imported_by` references in `App/`:
- `App/actions.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)
- `App/aura_demo.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)
- `App/friday_sentinel.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)
- `App/setup_groq.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)
- `App/setup_models.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)
- `App/setup_telegram.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)
- `App/test_mic.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)
- `App/undo_manager.py` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)

### Top `vulture` findings (`--min-confidence 80`, run in `.venv_audit`):
- `App/app_launcher.py:309`: unused variable `lparam` (100%)
- `App/island.py:89,95,115,363`: unused imports `font`, `cleanup_stale_screenshots`, `compute_accent_ring`, `get_state_geometry`; unused var `r_top`
- `App/mascot.py:150,176`: unused variable `outfit_key`
- `App/watcher.py:139`: unused variable `is_catchup`
- `App/speech.py:340`, `App/stt_engine.py:194`, `App/wake_word.py:106`, `App/test_mic.py:106`: unused variable `time_info` (sounddevice callback arg)
- `App/face_security.py:19`, `App/file_finder.py:25`, `App/security.py:15`: unused import `get_config_val`
- `App/palette.py:11`, `App/routines.py:3`, `App/setup_groq.py:12`: unused imports `font`, `cast`, `FAST_GROQ_MODEL`

## 3. Background Threads, Timers & Polling Loops

| Module | Mechanism | Purpose / Behavior |
|---|---|---|
| `App/app_awareness.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/app_launcher.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/approvals.py` | 2 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/aura_demo.py` | 0 Thread/Timer/Pool, 2 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/battery_service.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/clipboard_manager.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/clipboard_sync.py` | 1 Thread/Timer/Pool, 2 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/context_tracker.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/conversation_memory.py` | 2 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/dispatcher.py` | 2 Thread/Timer/Pool, 7 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/file_finder.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/ghost_cursor.py` | 2 Thread/Timer/Pool, 2 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/island.py` | 16 Thread/Timer/Pool, 57 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/island_apple.py` | 0 Thread/Timer/Pool, 2 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/live_screen_server.py` | 3 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/memory_store.py` | 4 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/mirror_assistant.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/notifier.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/ocr.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/routines.py` | 3 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/settings_window.py` | 7 Thread/Timer/Pool, 21 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/sound.py` | 5 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/speech.py` | 3 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/spotify_controller.py` | 2 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/stt_engine.py` | 2 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/task_coordinator.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/telegram_bridge.py` | 9 Thread/Timer/Pool, 4 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/telegram_extensions.py` | 0 Thread/Timer/Pool, 6 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/timer.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/tts_engine.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/voice_cloner.py` | 2 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/wake_word.py` | 1 Thread/Timer/Pool, 2 Tk `.after()` | Verified in code (`phase_a_raw.json`) |
| `App/web_assistant.py` | 1 Thread/Timer/Pool, 0 Tk `.after()` | Verified in code (`phase_a_raw.json`) |

## 4. Network Destinations (Verified in Code)

| Host / Endpoint | Module(s) | Purpose | Data Sent |
|---|---|---|---|
| `api.telegram.org` | `telegram_bridge.py`, `telegram_extensions.py` | Bot polling (`getUpdates`), messages, photos, files, callbacks | Commands, replies, screenshots, files, bot token in URL |
| `api.groq.com` | `groq_client.py` | Cloud LLM chat & intent classification | User prompt, system prompt, context summary, recent 4 turns |
| `localhost:11434` (configurable) | `llm_router.py` | Optional local Ollama fallback | Prompt text |
| `nominatim.openstreetmap.org` / IP geo | `location_service.py` | Reverse geocoding / location lookup | Coordinates / IP |
| Cloudflare Tunnel (`trycloudflare.com` / `cloudflared`) | `live_screen_server.py` | HTTPS tunnel for `/stream` mobile screen | Live JPEG frames + touch input (local token-gated) |
| `pypi.org` / Google (`recognize_google`) | `speech.py` | Cloud STT fallback (`SpeechRecognition`) | Audio clips when `speech.py` is used |

## 5. Config Keys (`App/config.py` `DEFAULT_CONFIG`)

| Key | Default (Redacted if Secret) | Readers (`App/*.py`) |
|---|---|---|
| `sound_enabled` | `False` | `App/island.py` |
| `tts_enabled` | `True` | `App/island.py` |
| `voice_rate` | `1.05` | — (check direct dict access) |
| `voice_volume` | `100` | `App/island.py` |
| `hotkey_prompt` | `<REDACTED / EMPTY DEFAULT>` | — (check direct dict access) |
| `hotkey_toggle` | `<REDACTED / EMPTY DEFAULT>` | — (check direct dict access) |
| `active_hearing` | `True` | `App/island.py` |
| `compact_width` | `290` | — (check direct dict access) |
| `expanded_width` | `480` | — (check direct dict access) |
| `telegram_bot_token` | `<REDACTED / EMPTY DEFAULT>` | `App/diagnostics.py`, `App/friday_sentinel.py`, `App/location_service.py`, `App/setup_wizard.py`, `App/telegram_bridge.py` |
| `telegram_allowed_user_id` | `'6352973948'` | `App/approvals.py`, `App/clipboard_sync.py`, `App/diagnostics.py`, `App/dispatcher.py`, `App/friday_sentinel.py`, `App/island.py`, `App/location_service.py`, `App/notifier.py`, `App/setup_wizard.py`, `App/telegram_bridge.py` |
| `telegram_enabled` | `True` | `App/friday_sentinel.py`, `App/telegram_bridge.py` |
| `aura_enabled` | `True` | — (check direct dict access) |
| `aura_auto_sleep_seconds` | `60` | — (check direct dict access) |
| `aura_reduced_motion` | `False` | — (check direct dict access) |
| `aura_true_glow` | `False` | — (check direct dict access) |
| `pin_hash` | `""` (secret) | `App/diagnostics.py`, `App/security.py` |
| `pin_salt` | `""` (secret) | `App/security.py` |
| `pin_unlock_minutes` | `<REDACTED / EMPTY DEFAULT>` | `App/face_security.py`, `App/security.py` |
| `pin_max_attempts` | `<REDACTED / EMPTY DEFAULT>` | `App/security.py` |
| `pin_lockout_minutes` | `<REDACTED / EMPTY DEFAULT>` | `App/security.py` |
| `pin_lockout_until` | `""` (secret) | `App/security.py` |
| `allowed_dirs` | `['C:\\Users\\Monish\\Desktop', 'C:\\Users\\Monish\\Documents', 'C:\\Users\\Monish\\Downloads', 'C:\\Users\\Monish\\Friday_Inbox']` | `App/file_finder.py`, `App/file_transfer.py`, `App/security.py` |
| `inbox_dir` | `'C:\\Users\\Monish\\Friday_Inbox'` | `App/file_transfer.py` |
| `max_send_mb` | `50` | `App/file_transfer.py` |
| `max_receive_mb` | `20` | `App/file_transfer.py` |
| `alerts` | `{'battery_low_pct': 20, 'battery_critical_pct': 10, 'long_task_seconds': 10, 'downloads_dir': 'C:\\Users\\Monish\\Downloads', 'quiet_hours': '23:30-07:00', 'charger_alerts': True}` | `App/notifier.py` |
| `clipboard_sync_auto` | `False` | `App/clipboard_sync.py`, `App/dispatcher.py` |
| `clipboard_history_enabled` | `True` | `App/clipboard_manager.py`, `App/dispatcher.py` |
| `clipboard_history_limit` | `200` | `App/clipboard_manager.py` |
| `clipboard_history_expiry_days` | `30` | `App/clipboard_manager.py` |
| `stt_model` | `'base.en'` | `App/diagnostics.py`, `App/setup_models.py`, `App/stt_engine.py` |
| `wake_word_enabled` | `False` | `App/wake_word.py` |
| `wake_word_model` | `''` | `App/wake_word.py` |
| `wake_word_threshold` | `0.5` | `App/wake_word.py` |
| `memory_enabled` | `True` | `App/memory_store.py` |
| `file_index_enabled` | `False` | `App/file_finder.py` |
| `file_index_dirs` | `[]` | `App/file_finder.py` |
| `file_index_max_file_mb` | `25` | `App/file_finder.py` |
| `app_awareness_enabled` | `True` | `App/app_awareness.py` |
| `app_awareness_exclude` | `['lockapp.exe', 'logonui.exe']` | `App/app_awareness.py` |
| `app_awareness_store_titles` | `False` | `App/app_awareness.py` |
| `local_ai_enabled` | `False` | `App/llm_router.py` |
| `local_ai_model` | `'llama3.2:3b'` | `App/llm_router.py` |
| `local_ai_host` | `'http://localhost:11434'` | `App/llm_router.py` |
| `groq_api_key` | `<REDACTED / EMPTY DEFAULT>` | `App/groq_client.py`, `App/setup_wizard.py` |
| `groq_model` | `'qwen/qwen3.8-27b'` | `App/groq_client.py` |
| `groq_enabled` | `True` | `App/groq_client.py` |
| `active_persona` | `'default'` | `App/conversation_engine.py`, `App/groq_client.py` |
| `ui_style` | `'apple'` | `App/island.py` |
| `ui_accent` | `'#64D2FF'` | `App/island.py`, `App/settings_window.py` |
| `ui_eye_scale` | `1.0` | `App/island.py` |
| `fixed_size` | `True` | `App/island.py` |
| `face_lock_enabled` | `False` | `App/face_security.py` |
| `face_lock_enrolled` | `False` | `App/face_security.py` |
| `face_lock_confidence_threshold` | `68.0` | `App/face_security.py` |
| `permissions` | `{'allow_app_launch': True, 'allow_app_close': True, 'allow_typing': True, 'allow_whatsapp': True, 'allow_system_power': True, 'allow_volume_control': True, 'allow_file_access': True, 'allow_file_send': True, 'allow_spotify': True, 'allow_screen_vision': True, 'allow_camera': True}` | `App/permissions.py` |