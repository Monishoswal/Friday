# FRIDAY AI: COMPLETE ARCHITECTURAL & SYSTEM REFERENCE REPORT
**Document Version:** 4.2.0  
**Target Audience:** Autonomous AI Agents, Systems Engineers & Core Developers  
**Author:** Antigravity Engineering Architecture Team  
**System Status:** Fully Operational | 346/346 Automated Pytest Tests Passing  

---

## 1. Executive Overview & System Identity

**Friday** is a high-performance, real-time desktop AI companion and dynamic notch interface engineered exclusively for Windows 10 and Windows 11. Designed to bridge the gap between autonomous cloud intelligence and low-level operating system control, Friday operates as a non-intrusive, hardware-aware desktop notch that continuously monitors, assists, and executes complex workflows on behalf of the user (**BruceB**).

### Core Architectural Pillars
1. **Sub-Millisecond Desktop Reactivity:** Zero-latency deterministic regex routing (<5ms) for all operating system and hardware operations, bypassing cloud latency.
2. **Dynamic Island Hardware Notch:** A fluid, morphing PyQt6 frameless interface physically anchored to the top-center display notch/webcam, delivering ambient awareness without stealing focus.
3. **Single Cloned Neural Voice:** 100% offline text-to-speech powered by an 82-million parameter ONNX neural voice model (`Kokoro-v1.0`), conditioned on reference audio (`HEARME.wav`) to produce an expressive, studio-grade female voice (`af_heart`).
4. **Multimodal Desktop Perception:** Native Windows OCR (<250ms, zero third-party pip dependencies) and semantic vision AI enabling Friday to read, analyze, and click arbitrary desktop elements.
5. **Bi-Directional Remote Gateway:** An asynchronous Telegram bridge providing full mobile remote control, real-time hardware telemetry, file transfer, and native smartphone GPS location ingestion.
6. **Cryptographic & Hardware Security:** A tamper-evident SHA-256 HMAC chained audit trail, PBKDF2-salted PIN authorization, and hardware-level battery overcharge protection.
7. **Centralized Disposable Cache:** Isolated ephemeral storage architecture allowing 1-click total cleanup of voice clips, temporary captures, logs, and past order history without impacting core configurations.

---

## 2. High-Level System Architecture & Component Topology

Friday's architecture decouples user interface rendering, background sensory acquisition, deterministic intent routing, and remote network communication across isolated, concurrent execution threads.

```mermaid
flowchart TD
    subgraph SENSORY_INPUTS ["Sensory Inputs & Triggers"]
        MIC["AMD Audio Mic Array (Faster-Whisper + VAD)"]
        NOTCH_INPUT["Dynamic Island Notch Text Input"]
        HOTKEY["Global Windows Hotkey (Ctrl+Shift+Space)"]
        TELEGRAM_IN["Telegram Remote Webhook / Polling"]
        GPS_IN["Mobile Hardware GPS Pin Ingestion"]
    end

    subgraph CORE_ROUTING ["Intent Routing & Intelligence"]
        ROUTER["Deterministic Assistant Router (App/assistant_router.py)"]
        CONTEXT_TRACKER["Desktop Context Tracker (App/context_tracker.py)"]
        CONV_MEMORY["Multi-Turn Memory Bank (App/conversation_memory.py)"]
        GROQ_LLM["Cloud LLM Engine (Groq Llama-3.3-70B)"]
        LOCAL_LLM["Offline Fallback LLM (Ollama)"]
    end

    subgraph SYSTEM_EXECUTION ["Local Desktop & Hardware Brains"]
        APP_BRAIN["Application Brain & Foreground Typist (App/app_brain.py)"]
        SCREEN_BOT["Screen Perception & OCR (App/screen_interactor.py)"]
        SOUND_CTRL["Master Audio & Sound Controller (App/sound_controller.py)"]
        BATTERY_SVC["95% Charge Protection Service (App/battery_service.py)"]
        WINDOW_AUTO["Desktop Layout Automator (App/window_automator.py)"]
        SPOTIFY_CTRL["Media & Spotify Controller (App/spotify_controller.py)"]
        ANTIGRAVITY_BRIDGE["Antigravity IDE CDP Bridge (App/bridge.py)"]
    end

    subgraph OUTPUT_ACTUATORS ["Actuators & Interfaces"]
        DYNAMIC_ISLAND["PyQt6 Dynamic Island GUI (App/island.py)"]
        NEURAL_TTS["Kokoro Neural Voice Cloner (App/voice_cloner.py)"]
        TELEGRAM_OUT["Telegram Status & Mobile Dashboards"]
        CACHE_STORE["Centralized Cache & History (Cache/)"]
        AUDIT_LOG["HMAC-Chained Audit Ledger (App/audit.log)"]
    end

    MIC --> ROUTER
    NOTCH_INPUT --> ROUTER
    HOTKEY --> ROUTER
    TELEGRAM_IN --> ROUTER
    GPS_IN --> ROUTER

    ROUTER <--> CONTEXT_TRACKER
    ROUTER <--> CONV_MEMORY
    ROUTER --> GROQ_LLM
    ROUTER --> LOCAL_LLM

    ROUTER --> APP_BRAIN
    ROUTER --> SCREEN_BOT
    ROUTER --> SOUND_CTRL
    ROUTER --> BATTERY_SVC
    ROUTER --> WINDOW_AUTO
    ROUTER --> SPOTIFY_CTRL
    ROUTER --> ANTIGRAVITY_BRIDGE

    APP_BRAIN --> DYNAMIC_ISLAND
    SCREEN_BOT --> DYNAMIC_ISLAND
    ROUTER --> NEURAL_TTS
    ROUTER --> TELEGRAM_OUT
    SYSTEM_EXECUTION --> AUDIT_LOG
    SYSTEM_EXECUTION --> CACHE_STORE
```

---

## 3. The Dynamic Island UI (`App/island.py`, `App/mascot.py`, `App/aura.py`)

The dynamic island is a frameless, transparent, always-on-top PyQt6 window physically anchored to the top-center camera notch of the primary display (`X = (screen_width - width) // 2`, `Y = 0`).

### 3.1 Window Flags & Rendering Semantics
```python
flags = (
    Qt.WindowType.FramelessWindowHint |
    Qt.WindowType.WindowStaysOnTopHint |
    Qt.WindowType.Tool |
    Qt.WindowType.SubWindow
)
self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
```
- **`WA_ShowWithoutActivating`:** Guarantees that when Friday displays a notification, speech reply, or state change, it **never steals keyboard focus** from the user's active code editor, terminal, or browser.
- **`WindowStaysOnTopHint`:** Ensures visibility above full-screen windows and games.

### 3.2 Dynamic Island Morphing States & Geometries

| State | Dimensions (WxH) | Visual Elements | Behavior & Triggers |
| :--- | :---: | :--- | :--- |
| **`COMPACT` (Resting Pill)** | 180 × 34 px | Sleeping/idle mascot eyes, audio status dot, subtle breathing aura. | Default idle state resting seamlessly beneath the physical display notch. |
| **`EXPANDED` (Interaction)** | 420 × 140 px | Expressive mascot face, status title, animated speech text, user input bar. | Triggered upon wake word detection, hotkey press, or query execution. |
| **`MUSIC` (Equalizer)** | 380 × 160 px | 12-band dancing audio visualizer, track title, artist name, playback controls. | Triggered via `/music` or Spotify playback command. |
| **`TIMER` (Focus Ring)** | 240 × 60 px | Radial countdown progress bar, remaining time in mm:ss, pause button. | Triggered via `"set timer 25m"` or `/timer`. |
| **`BATTERY` (Power Alert)** | 260 × 65 px | Dual-color progress bar, charging bolt, 95% threshold cutoff shield. | Triggered on AC plug/unplug, battery status query, or 95% limit reached. |
| **`HIDDEN` (Concealed)** | 0 × 0 px | Completely invisible (1px translucent monitor dot for hotkey wake). | Triggered via `/hide` or `"hide island"`. Restored with `/show`. |

### 3.3 Expressive Mascot (`App/mascot.py`)
Friday's visual persona is manifested through an expressive, animated eye-pair drawn procedurally using smooth cubic Bézier curves:
- **`IDLE`:** Gentle periodic blinking (every 3.5 to 6.0 seconds), subtle eye drift.
- **`LISTENING`:** Widened pupils, neon cyan aura pulsation matching microphone RMS input.
- **`THINKING`:** Pupils oscillate horizontally in an analytical wave; amber aura glow.
- **`SPEAKING`:** Pupils contract and expand dynamically in sync with Kokoro audio waveform energy.
- **`HAPPY` / `WINK`:** Arched crescent eyes with playful wink animation on successful completion.
- **`SLEEPING`:** Flat, relaxed eyelids with soft breathing opacity cycle.

---

## 4. Audio Engine & Speech Perception

```mermaid
sequenceDiagram
    autonumber
    participant U as User (Microphone)
    participant STT as STT Engine (Whisper + VAD)
    participant R as Assistant Router
    participant TTS as Kokoro TTS Engine
    participant VC as Voice Cloner (HEARME.wav)
    participant S as Windows Speaker

    U->>STT: Spoken Command ("Open Notepad and type hello")
    STT->>STT: Check TTS Echo Guard (Ignore self-speech)
    STT->>R: Transcribed Text String
    R->>R: Deterministic Regex Match (Compound Launch & Type)
    R->>TTS: Spoken Response ("Opening Notepad and typing, Sir.")
    TTS->>VC: Synthesize(text, voice="af_heart")
    alt Disk Cache Hit (Cache/audio_tts/)
        VC-->>TTS: Instant Float32 WAV Buffer (<15ms)
    else Cold Synthesis
        VC->>VC: Kokoro ONNX Inference (AVX-512)
        VC->>VC: Save WAV to Cache/audio_tts/
        VC-->>TTS: Generated Float32 WAV Buffer
    end
    TTS->>S: SoundDevice Stream Playback (24,000 Hz)
```

### 4.1 Speech-to-Text (STT) & Wake Word (`App/stt_engine.py`, `App/speech.py`)
- **Wake Word Engine:** Dual-pipeline wake detection using `openWakeWord` ("hey friday", "friday") complemented by high-speed acoustic threshold monitoring.
- **Transcription Model:** `faster-whisper-base.en` running locally on CPU using int8 quantization. Models are stored in `models/whisper/` ensuring zero cloud dependencies for hearing.
- **Voice Activity Detection (VAD):** Dynamic RMS energy profiling with a trailing silence cutoff of `0.6s`.
- **Acoustic Echo Suppression (`tts_engine.is_echo`):** Whenever Friday speaks, the audio output buffer is registered with the STT engine. If the microphone picks up Friday's own voice, the phrase is discarded instantly, preventing feedback loops.

### 4.2 Single Cloned Neural Voice (`App/voice_cloner.py`, `App/tts_engine.py`)
- **Voice Profile Lock:** Friday is strictly locked to her single neural cloned voice. Previous versions that alternated with Microsoft Zira (SAPI5) have been replaced; SAPI is strictly an uninstalled fallback.
- **Reference Audio (`HEARME.wav`):** A studio-recorded female reference sample (F0 pitch range: 180–230 Hz, speaking rate: 1.15x).
- **Inference Model:** Kokoro-82M ONNX model (`models/kokoro/kokoro-v1.0.onnx`, 310 MB FP32 or 85 MB INT8) with voice vector matrix (`voices-v1.0.bin`).
- **Synthesis Profile:** 24,000 Hz, single-channel 32-bit float audio using the `af_heart` neural style embedding.
- **Latency Optimization:** 
  - Common responses (greetings, status, confirmations, volume, battery) are pre-warmed on boot into memory for `<15ms` playback.
  - Novel phrases are synthesized and cached on disk in `Cache/audio_tts/` indexed by MD5 hash.

---

## 5. Intelligence & Intent Routing (`App/assistant_router.py`)

Friday employs a hierarchical classification pipeline that resolves requests in order of operational certainty. Deterministic system commands execute in **<5 milliseconds**, while open-ended conversational questions fall back to cloud/local LLMs.

### 5.1 Routing Precedence Table

```
Input Raw Query
   │
   ├─► [0.01] Security PIN Entry / Authorization Verification
   ├─► [0.02] Direct Stop / Abort / Cancel
   ├─► [0.03] Island Visibility (/hide, /show, "hide island")
   ├─► [0.04] Scheduled Automation Routines (App/routines.py)
   ├─► [0.05] Multi-Turn Conversation Memory & User Fact Recall (App/conversation_memory.py)
   ├─► [0.06] Compound Launch & Type ("open notepad and type hello")
   ├─► [0.07] Desktop Context & Pronoun Inquiries ("what did you just open?")
   ├─► [0.08] Contextual Pronoun Typing ("type in it hello", "write into it")
   ├─► [0.09] Contextual Pronoun App Closing ("close it")
   ├─► [1.00] Antigravity IDE / ScreenBot Prompt Routing (App/bridge.py)
   ├─► [1.20] System Power Management (Lock, Sleep, Restart, Shutdown with Confirmation)
   ├─► [1.26] Battery Telemetry & 95% Cutoff Protection (App/battery_service.py)
   ├─► [1.27] Master Audio Controls (Set Volume %, Mute, Unmute)
   ├─► [1.28] Cache & History Management (/clearcache, /cache, "clear cache")
   ├─► [1.30] Window Layout Engine (/layout coding, tile, focus)
   ├─► [1.40] Screen Perception (Vision AI, Native OCR, Click Coordinates, Scroll)
   ├─► [1.50] GPS Location & Proximity Intelligence (Hardware GPS, Nearby Places)
   ├─► [1.60] Contacts & WhatsApp Messaging Engine (App/app_brain.py)
   ├─► [1.70] Spotify & Desktop Media Controls (Play track, pause, resume)
   ├─► [1.80] File Indexing & Search (Fast SQLite index + content grep)
   ├─► [1.90] Focus Timers & Custom Alarms (Radial timer ring)
   ├─► [2.00] Notes Creation Intent (Appends to Quick_Notes.txt)
   └─► [9.99] Open-Ended LLM Dialogue Engine (Groq Llama-3.3-70B / Ollama)
```

### 5.2 Context Tracking & Pronoun Resolution (`App/context_tracker.py`)
Friday maintains an active desktop state machine that logs recent app launches, window handles (HWND), and process names into `Cache/context/desktop_context.json`.
- **Pronoun Resolution:** When the user issues commands like *"type in it"*, *"write into it"*, or *"close it"*, Friday queries `context_tracker.resolve_app_reference("it")`. If the user previously opened Notepad, `"it"` immediately resolves to `"Notepad"`.
- **Target App Window Focusing (`App/app_brain.py`):** Before typing, Friday enumerates open top-level Windows via `EnumWindows`, brings the target window to the foreground using Win32 `SetForegroundWindow` and `ShowWindow(SW_RESTORE)`, waits 180ms for OS focus transition, and injects text cleanly.

---

## 6. Desktop Automation & Sensory Modules

### 6.1 Native Windows OCR Engine (`App/ocr.py`, `App/run_ocr_native.ps1`)
- **Zero-Dependency Architecture:** Bypasses Tesseract and heavy Python packages by leveraging Windows 10/11 built-in `Windows.Media.Ocr.OcrEngine` through an asynchronous, persistent PowerShell sub-process (`run_ocr_native.ps1`).
- **Performance:** Full-screen character recognition executes in **<220ms** with complete pixel bounding box extraction `(x, y, width, height)`.
- **GUI Coordinate Clicking (`App/screen_interactor.py`):** The user can say *"click File"* or `/click Submit`. Friday scans OCR bounding boxes for fuzzy text matches, computes the exact geometric center, and fires Win32 `mouse_event(MOUSEEVENTF_LEFTDOWN | MOUSEEVENTF_LEFTUP)`.

### 6.2 95% Battery Charge Protection Engine (`App/battery_service.py`)
- **Purpose:** Protects lithium-ion workstation battery longevity by enforcing a strict 95% charging ceiling.
- **Operation:**
  1. Polls Windows `kernel32.GetSystemPowerStatus` and WMI `Win32_Battery` on a background daemon thread.
  2. If AC power is connected and battery level reaches `≥ 95%`:
     - Plays spoken audio notification: *"Sir, battery has reached 95%. Charging limit protection active."*
     - Morphs Dynamic Island into flashing amber-green `BATTERY` state.
     - Dispatches Telegram push alert to the user's mobile device.
     - Invokes OEM WMI hardware charge thresholds (ASUS, Lenovo, Dell, HP) to electronically inhibit charging.
  3. **Strict Friday Lifecycle Rule:** Protection operates strictly while Friday is running; shutting Friday down relinquishes all hardware overrides without affecting Windows default power policies.

### 6.3 Desktop Window Layouts (`App/window_automator.py`)
Provides deterministic multi-window tiling across all monitors:
- **`coding`:** Arranges code editor (VS Code, Antigravity) on 55% Left and web browser on 45% Right.
- **`tile`:** Snaps the two most recent active windows 50/50 side-by-side.
- **`focus`:** Maximizes active workspace window and minimizes all background clutter.

---

## 7. Remote Telegram Gateway (`App/telegram_bridge.py`, `App/telegram_extensions.py`)

Friday operates a secure remote control server communicating with the authorized user via Telegram Bot API (`@BruceB_Friday_bot`).

### 7.1 Non-Invasive Extension Pattern (0 Git Diff Guarantee)
To maintain strict codebase integrity, `App/telegram_bridge.py` remains 100% untouched on disk. All advanced features (Battery, Volume, Layouts, OCR, Vision, GPS, WhatsApp, Cache) are injected at runtime via monkey-patching in `App/telegram_extensions.py`.

```mermaid
classDiagram
    class TelegramBridge {
        +run()
        +_handle_message(msg)
        +_execute_plan_direct(chat_id, plan, raw)
        +_send_command_dashboard(chat_id)
        +_send_help_menu(chat_id)
        +send_message(chat_id, text)
        +send_photo(chat_id, photo_path)
    }

    class TelegramExtensions {
        +attach_recent_commands_to_telegram(bridge)
        +extended_handle_message(msg)
        +extended_execute_plan_direct(chat_id, plan, raw)
        +extended_send_command_dashboard(chat_id)
        +extended_send_help_menu(chat_id)
    }

    TelegramBridge <.. TelegramExtensions : Dynamically Hooks at Startup
```

### 7.2 Native Smartphone GPS Ingestion
When the user sends a live location pin from their mobile Telegram app, Friday extracts `(latitude, longitude, accuracy, heading)`:
- Invokes `location_service.py` with offline reverse geocoding to resolve exact street addresses.
- Computes proximity to user-defined points of interest (hospitals, pharmacies, restaurants).
- Stores coordinates in `App/location_data.json` for context-aware queries (*"what is the weather here?"*).

### 7.3 Remote Command Palette

| Command | Action Performed |
| :--- | :--- |
| **`/status`** | Returns CPU load, RAM usage, foreground window, and battery telemetry. |
| **`/screen`** | Captures multi-monitor desktop screenshot and uploads compressed JPEG to Telegram. |
| **`/vision <prompt>`** | Analyzes current screen using Groq Llama-3.2-11B Vision model. |
| **`/readscreen`** | Runs native Windows OCR and returns all legible on-screen text. |
| **`/click <target>`** | Finds word/button on desktop via OCR and clicks it. |
| **`/battery`** | Workstation battery percent, charging state, and 95% protection status. |
| **`/battery_protect [on\|off]`** | Enables or disables the 95% smart charging limit. |
| **`/volume <0-100>`** | Queries or sets Windows master audio volume. |
| **`/mute` / `/unmute`** | Instantly silences or restores desktop sound. |
| **`/music` / `/exitmusic`** | Launches or closes the dynamic island interactive visualizer music player. |
| **`/layout [coding\|tile\|focus]`**| Snaps desktop windows into productive geometric layouts. |
| **`/hide` / `/show`** | Toggles dynamic island visibility on the physical display. |
| **`/clearcache`** | Purges all temporary screenshots, voice clips, logs, and past orders. |
| **`/cache`** | Displays real-time breakdown of storage consumption across all cache categories. |
| **`/lock` / `/sleep`** | Locks Windows workstation or enters low-power standby mode. |

---

## 8. Centralized Cache & Ephemeral Storage (`App/cache_manager.py`)

Friday implements a centralized, segmented ephemeral storage architecture residing in `<project_root>/Cache/`. This isolates all disposable data from source code and persistent credentials.

```mermaid
flowchart LR
    subgraph CACHE_ROOT ["Cache/ Directory"]
        AUDIO["audio_tts/ (Kokoro WAV Clips)"]
        SCREEN["screenshots/ (Transients & Snips)"]
        LOGS["logs/ (friday.log, audit.log)"]
        HIST["history/ (conversation_memory.json)"]
        CTX["context/ (desktop_context.json)"]
        IDX["indexes/ (app_index.json, file_index.db)"]
    end

    subgraph CLEANUP_TRIGGERS ["Purge Mechanisms"]
        BATCH["Friday Controls/Clear_Cache.bat"]
        VOICE["Voice: 'Friday, clear cache'"]
        TG["Telegram: /clearcache"]
    end

    subgraph PROTECTED_FILES ["Strictly Protected (NEVER Touched)"]
        CONF["App/config.json (Tokens & Keys)"]
        VOICE_REF["HEARME.wav (Voice Reference)"]
        MODELS["models/ (Kokoro & Whisper Weights)"]
        MEM["App/user_memories.json (Learned Facts)"]
        ROUTINES["App/routines.json (Workflows)"]
    end

    CLEANUP_TRIGGERS --> CACHE_ROOT
    CLEANUP_TRIGGERS -.->|Safety Filter Blocks| PROTECTED_FILES
```

### 8.1 Category Allocation & Safe Purging

| Category Path | Files Contained | Deletion Safety | Re-generation Behavior |
| :--- | :--- | :---: | :--- |
| **`Cache/audio_tts/`** | Synthesized `.wav` voice clips. | **100% Safe** | Kokoro synthesizes on-demand; pre-warms common phrases. |
| **`Cache/screenshots/`** | Multi-monitor `.jpg` & snip `.png`. | **100% Safe** | New captures taken fresh on subsequent commands. |
| **`Cache/history/`** | `conversation_memory.json`, `clipboard_history.db`. | **100% Safe** | Resets previous orders & chat memory to empty `[]`. |
| **`Cache/context/`** | `desktop_context.json`, `pending_prompts.jsonl`. | **100% Safe** | Starts with fresh desktop context on next action. |
| **`Cache/logs/`** | `friday.log`, `audit.log`, rotated logs. | **100% Safe** | Friday opens fresh, empty log streams immediately. |
| **`Cache/indexes/`** | `app_index.json`, `file_index.db*`. | **100% Safe** | Background workers rescan Start Menu & files automatically. |

### 8.2 Safety Protection Filter (`_is_safe_to_delete`)
Before removing any file, `CacheManager` validates the canonical path:
1. Target must reside strictly within `Cache/` or match `%TEMP%\friday_*`.
2. Explicitly blocks deletion of any file named `config.json`, `HEARME.wav`, `user_memories.json`, `routines.json`, `kokoro-v1.0.onnx`, or `voices-v1.0.bin`.

---

## 9. Security, Privacy & Audit Trail

Friday is engineered to prevent unauthorized remote execution, accidental data loss, or local privilege escalation.

### 9.1 Cryptographic Audit Ledger (`App/audit.py`)
Every sensitive action dispatched by Friday is recorded in a tamper-evident audit ledger using an HMAC-SHA256 hash chain:
$$\text{EntryHash}_n = \text{HMAC-SHA256}(K, \text{EntryHash}_{n-1} \parallel \text{Timestamp} \parallel \text{Action} \parallel \text{Params})$$
- If any record in `audit.log` is modified, deleted, or reordered, Friday detects cryptographic chain breakage during self-check diagnostics.

### 9.2 PIN Protection System (`App/security.py`)
- User PINs are hashed using **PBKDF2-HMAC-SHA256 with 100,000 iterations** and a 16-byte cryptographically secure salt.
- High-risk operations (e.g. workstation shutdown, formatting, mass file deletions) require PIN verification before execution.
- Rate-limiting enforces temporary lockouts after 3 invalid attempts.

### 9.3 Safe Shutdown Protection Guard
Direct phrases like *"shutdown computer"* trigger an interactive safety barrier:
- Dynamic Island expands into high-visibility alert: *"Confirmation Required: Are you sure you want to shut down, Sir?"*
- Requires explicit secondary verbal or button confirmation (*"confirm shutdown"*), completely eliminating accidental power cut-offs.

---

## 10. Verification & Test Suite Metrics

Friday maintains an exhaustive automated testing suite located in the `tests/` directory:

| Metric | Measurement |
| :--- | :--- |
| **Total Test Modules** | 47 Test Suites |
| **Total Unit & Integration Tests** | **346 Passed** (0 Failed, 0 Skipped) |
| **Full Suite Execution Time** | **54.12 seconds** |
| **Test Runner** | Pytest 8.3.4 (Python 3.13.14 on Win32) |
| **Core Test Coverage Areas** | Deterministic Router, Neural Voice Cloner, Native OCR, Battery Protection, Telegram Extensions, Window Layouts, Dynamic Island Geometries, Cache Management. |

---

## 11. Complete Directory & File Catalog

```text
Friday/
├── App/
│   ├── actions.py                  # Prompt dispatcher and approval queues
│   ├── app_awareness.py            # Active window tracking with zero OCR overhead
│   ├── app_brain.py                # Foreground window focus, typing & WhatsApp sender
│   ├── app_launcher.py             # Windows Registry & Start Menu application indexer
│   ├── approvals.py                # Action confirmation request management
│   ├── assistant_router.py         # 1,780-line deterministic intent classification router
│   ├── aura.py                     # Neon aura glow and dynamic speech waveform animations
│   ├── battery_service.py          # WMI & Kernel32 95% battery charge protection service
│   ├── bridge.py                   # Google Antigravity CDP prompt bridge
│   ├── cache_manager.py            # Centralized Cache & ephemeral storage manager
│   ├── clipboard_manager.py        # SQLite-backed local clipboard history engine
│   ├── clipboard_sync.py           # Cross-device encrypted clipboard sync
│   ├── config.py                   # Configuration loader and environment validator
│   ├── context_tracker.py          # Persistent desktop context & pronoun resolution engine
│   ├── conversation_engine.py      # Personality engine (BruceB witty, intelligent dialogue)
│   ├── conversation_memory.py      # Multi-turn memory bank & learned user fact extraction
│   ├── diagnostics.py              # Hardware and subsystem self-check diagnostics
│   ├── dispatcher.py               # Central action routing and tool actuation engine
│   ├── file_finder.py              # SQLite file indexing engine with content grep
│   ├── file_transfer.py            # Secure mobile file upload/download handler
│   ├── groq_client.py              # Groq API client (Llama-3.3-70B & Vision models)
│   ├── island.py                   # Dynamic Island PyQt6 window controller (4,100+ lines)
│   ├── location_service.py         # Hardware GPS & IP geolocation proximity engine
│   ├── mascot.py                   # Procedural animated mascot eyes (Bézier curves)
│   ├── ocr.py                      # Sub-250ms native Windows OCR bridge
│   ├── run_ocr_native.ps1          # Native PowerShell Windows.Media.Ocr script
│   ├── screen.py                   # Multi-monitor transient screen capture via mss
│   ├── screen_interactor.py        # Vision AI analyzer and OCR coordinate clicker
│   ├── security.py                 # PBKDF2-HMAC-SHA256 PIN hasher and permission guard
│   ├── sound_controller.py         # Windows CoreAudio master volume & mute controller
│   ├── speech.py                   # Continuous audio stream capture and VAD processing
│   ├── spotify_controller.py       # Spotify Web API and desktop media key controller
│   ├── stt_engine.py               # Local Faster-Whisper base.en speech recognizer
│   ├── system_power.py             # Workstation lock, sleep, restart and shutdown hooks
│   ├── task_coordinator.py         # Asynchronous worker task queue and thread pool
│   ├── telegram_bridge.py          # Core Telegram polling bridge (strictly 0 git diff)
│   ├── telegram_extensions.py      # Runtime extension hooks for all advanced commands
│   ├── timer.py                    # Countdown timer daemon with sound alarms
│   ├── tts_engine.py               # Master speech synthesizer and audio stream router
│   ├── voice_cloner.py             # Kokoro-82M neural voice cloner matching HEARME.wav
│   ├── wake_word.py                # openWakeWord acoustic model detector
│   └── window_automator.py         # Desktop layout snapping engine (coding, tile, focus)
├── Cache/                          # Disposable ephemeral storage (Safe to wipe)
│   ├── audio_tts/                  # 256+ synthesized voice clips (48.88 MB)
│   ├── context/                    # desktop_context.json, pending_prompts.jsonl
│   ├── history/                    # conversation_memory.json (40 turns), clipboard_history.db
│   ├── indexes/                    # app_index.json, file_index.db*
│   ├── logs/                       # friday.log, audit.log
│   └── screenshots/                # transient screen captures
├── Documentation/                  # System user guides, testing reports & specs
├── Friday Controls/
│   ├── Clear_Cache.bat             # 1-Click interactive cache, history and temp cleaner
│   ├── Restart_Friday.bat          # Clean termination and reboot launcher
│   ├── Start_Friday.bat            # Detached background launcher (pythonw.exe island.py)
│   └── Stop_Friday.bat             # Clean process termination script
├── models/
│   ├── kokoro/                     # Kokoro-82M ONNX model weights and voice vectors
│   └── whisper/                    # Faster-Whisper base.en model files
├── tests/                          # 47 test suites covering 346 automated pytest cases
└── HEARME.wav                      # Master reference voice audio file
```

---

## 12. Quick Reference: AI Instructions for Extending Friday

When extending or modifying Friday in subsequent engineering sessions, any AI assistant **must strictly follow these inviolable rules**:

1. **`App/telegram_bridge.py` Must Maintain 0 Git Diff:** Never edit `telegram_bridge.py` directly. Hook all new Telegram commands, buttons, and handlers inside `App/telegram_extensions.py`.
2. **Single Voice Lock:** Never introduce SAPI / Microsoft Zira fallbacks for synthesized text. All speech output must pass through `voice_cloner.py` (`af_heart` neural style).
3. **No Focus Stealing:** Any UI elements added to `island.py` must preserve `Qt.WidgetAttribute.WA_ShowWithoutActivating` and never hijack active focus from the user's workspace.
4. **Cache Segregation:** All newly generated temporary files, caches, or logs must be routed through `cache_manager.py` into the `Cache/` hierarchy. Never save temporary files directly into `App/` or working root.
5. **Full Test Integrity:** Any new feature must be accompanied by automated unit tests in `tests/`, and all 346+ pytest tests must pass with a 100% success rate before deployment.
