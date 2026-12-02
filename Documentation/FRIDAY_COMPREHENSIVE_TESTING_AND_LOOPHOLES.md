# Friday Dynamic Island: Complete Testing Manual & Vulnerability Audit

> **Scope:** Comprehensive feature-by-feature verification matrix, exact reproduction steps, expected outputs, pass/fail criteria, and an architectural vulnerability/loophole audit for Friday Desktop AI Agent (Windows).

---

## 📋 Table of Contents
1. [Core Architecture & Quick Verification Flow](#1-core-architecture--quick-verification-flow)
2. [Comprehensive Feature Testing Matrix](#2-comprehensive-feature-testing-matrix)
   - [Section A: Dynamic Island Notch & Physical UI](#section-a-dynamic-island-notch--physical-ui)
   - [Section B: Voice, Audio & Speech Engine](#section-b-voice-audio--speech-engine)
   - [Section C: Prompt Bar & Antigravity CDP Bridge](#section-c-prompt-bar--antigravity-cdp-bridge)
   - [Section D: Desktop Window Management & App Control](#section-d-desktop-window-management--app-control)
   - [Section E: Spotify & Multimedia Engine](#section-e-spotify--multimedia-engine)
   - [Section F: Focus & Pomodoro Timer](#section-f-focus--pomodoro-timer)
   - [Section G: Smart File Finder & Deep Content Search](#section-g-smart-file-finder--deep-content-search)
   - [Section H: Clipboard Manager & Smart Transformer](#section-h-clipboard-manager--smart-transformer)
   - [Section I: Telegram Remote Control Gateway](#section-i-telegram-remote-control-gateway)
   - [Section J: Memory of Habits Engine](#section-j-memory-of-habits-engine)
   - [Section K: Cryptographic Audit Logging](#section-k-cryptographic-audit-logging)
   - [Section L: Windows Auto-Boot & Process Startup](#section-l-windows-auto-boot--process-startup)
3. [Exhaustive Loophole & Vulnerability Analysis](#3-exhaustive-loophole--vulnerability-analysis)
   - [Loophole 1: Telegram Security & Token Plaintext Storage](#loophole-1-telegram-security--token-plaintext-storage)
   - [Loophole 2: PIN Session TTL Window](#loophole-2-pin-session-ttl-window)
   - [Loophole 3: Windows Lock Screen & UAC Secure Desktop Blindspot](#loophole-3-windows-lock-screen--uac-secure-desktop-blindspot)
   - [Loophole 4: DevTools Protocol (CDP) Ephemeral Port Shift](#loophole-4-devtools-protocol-cdp-ephemeral-port-shift)
   - [Loophole 5: Ambient Speech Hallucination & Echo Re-triggering](#loophole-5-ambient-speech-hallucination--echo-re-triggering)
   - [Loophole 6: Single-Instance Mutex Absence](#loophole-6-single-instance-mutex-absence)
   - [Loophole 7: File Indexer Scope Boundary](#loophole-7-file-indexer-scope-boundary)
   - [Loophole 8: Telegram Network Polling Reconnect Lag](#loophole-8-telegram-network-polling-reconnect-lag)
4. [Master Verification Checklist](#4-master-verification-checklist)

---

## 1. Core Architecture & Quick Verification Flow

```
[Phone / Telegram Bot]
        │ (HTTPS Long Polling)
        ▼
[telegram_bridge.py] ──► [security.py: Risk Tiers] ──► [approvals.py] ──► [dispatcher.py]
                                                                                │
 ┌──────────────────────────────────────────────────────────────────────────────┴───────────────┐
 │                                                                                              │
 ▼                                                                                              ▼
[Desktop HUD: island.py]                                                               [Local PC Engines]
 ├─ Dynamic Notch HUD & Mascot (Cosmo)                                                  ├─ bridge.py (Antigravity CDP)
 ├─ Per-Monitor V2 DPI & Auto-Center                                                   ├─ stt_engine.py (Whisper int8)
 ├─ Prompt Bar (Ctrl+Shift+Space)                                                      ├─ tts_engine.py (Edge-TTS)
 └─ Settings & Outfit Palette                                                           ├─ file_finder.py (SQLite WAL)
                                                                                        ├─ clipboard_manager.py
                                                                                        ├─ spotify_controller.py
                                                                                        ├─ memory_store.py (habits.db)
                                                                                        └─ audit.py (SHA-256 Chain)
```

---

## 2. Comprehensive Feature Testing Matrix

### Section A: Dynamic Island Notch & Physical UI

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **A1** | **Dead-Center Notch Alignment** | Launch Friday on a 100%, 125%, or 150% scaled display. | Notch window anchors precisely in the horizontal center: `(ScreenWidth - MaxWidth)/2`. | [ ] |
| **A2** | **Post-Screenshot Centering** | Send `/screen` from Telegram or trigger screenshot. | Notch remains centered; does not shift $192\text{px}$ to the left. | [ ] |
| **A3** | **Spring Expansion Physics** | Click the Notch or hover with mouse. | Smooth critically damped spring animation without stutter or flickering. | [ ] |
| **A4** | **Mascot Outfits** | Click Notch $\to$ Settings $\to$ Cycle Outfits (or voice: *"put on cyberpunk outfit"*). | Cosmo changes vector outfit (Cyberpunk, Ninja, Wizard, Detective, Astronaut, etc.). | [ ] |
| **A5** | **9 Aura States** | Observe notch during idle, voice listening, telegram command, Antigravity planning. | Aura accent color changes: Emerald (`IDLE`), Pink (`LISTENING`), Blue (`ALERT`), Amber (`WORKING`), Purple (`THINKING`), Green (`DONE`). | [ ] |
| **A6** | **Dragging & Placement** | Click and drag the Notch left/right. | Moves smoothly and snaps back or stays docked at top. | [ ] |

---

### Section B: Voice, Audio & Speech Engine

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **B1** | **Wake Word Detection** | Say clearly: *"Hey Jarvis"* from 1–2 meters away. | Notch turns pink (`LISTENING`), plays gentle chime, and waits for command. | [ ] |
| **B2** | **Continuous Offline STT** | Say: *"Hey Jarvis, what time is it?"* | Whisper transcribes speech offline within 500ms; displays recognized text. | [ ] |
| **B3** | **Text-to-Speech Output** | Say: *"tell me a joke"* or ask for status. | Friday speaks response using natural neural TTS (Edge-TTS or offline pyttsx3 fallback). | [ ] |
| **B4** | **Echo & Feedback Guard** | Speak while Friday is speaking. | Microphone is temporarily muted during Friday's speech playback; Friday never listens to or repeats her own voice. | [ ] |
| **B5** | **Silence Suppression** | Remain silent for 5 seconds after wake word. | Friday times out cleanly without hallucinating phrases; reverts to `IDLE`. | [ ] |
| **B6** | **Voice Mute Toggle** | Say: *"mute voice"* then ask *"what time is it"*. | Friday responds with text only on the HUD; does not speak aloud. | [ ] |

---

### Section C: Prompt Bar & Antigravity CDP Bridge

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **C1** | **Hotkey Prompt Bar** | Press `Ctrl + Shift + Space` anywhere in Windows. | Dynamic Island slides open a sleek text prompt entry field. | [ ] |
| **C2** | **Antigravity Injection** | Type: `fix the broken test` into prompt bar and press Enter. | Injects prompt directly into your active Antigravity session via Chrome DevTools Protocol without stealing window focus. | [ ] |
| **C3** | **Voice Antigravity Command** | Say: *"prompt antigravity to check file system"*. | Routes to `ANTIGRAVITY_AGENT`; submits prompt to Antigravity canvas. | [ ] |
| **C4** | **Live Agent Thought Watcher** | Run an Antigravity task. | Notch turns Purple (`THINKING`), displays current tool name (e.g. `read_file`, `run_command`). | [ ] |

---

### Section D: Desktop Window Management & App Control

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **D1** | **Launch Application** | Voice: *"open calculator"* or Telegram: `open calculator`. | Opens Windows Calculator immediately; reports success. | [ ] |
| **D2** | **Close Application** | Voice: *"close calculator"* or Telegram: `close calculator`. | Gracefully closes Calculator process. | [ ] |
| **D3** | **Coding Split (55/45)** | Voice: *"coding layout"* or press layout hotkey. | Positions code editor on left 55% and browser on right 45%. | [ ] |
| **D4** | **50/50 Screen Tile** | Voice: *"tile split"* or select from layout card. | Splits two top foreground windows evenly across display. | [ ] |
| **D5** | **Close All Windows** | Voice: *"close all apps"* (requires Tier 1 confirmation). | Shows confirmation pill; on approve, minimizes or closes non-system windows. | [ ] |

---

### Section E: Spotify & Multimedia Engine

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **E1** | **Play Music** | Voice: *"play lo-fi on spotify"* or Telegram: `play phonk`. | Launches Spotify and begins music playback. | [ ] |
| **E2** | **Pause / Resume** | Voice: *"pause music"*, then *"resume music"*. | Simulates hardware media play/pause key; toggles state instantly. | [ ] |
| **E3** | **Next / Previous Track** | Voice: *"skip song"* or *"previous song"*. | Skips to next/previous Spotify track. | [ ] |
| **E4** | **YouTube Search Fallback** | Voice: *"play coldplay on youtube"*. | Launches Chrome to YouTube search results. | [ ] |

---

### Section F: Focus & Pomodoro Timer

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **F1** | **Standard Timer** | Voice: *"timer 25 minutes"* or Telegram: `/timer 25m`. | Starts 25-minute countdown; Notch shows active timer icon and progress ring. | [ ] |
| **F2** | **Short Seconds Timer** | Telegram: `/timer 45s`. | Accurately counts down 45 seconds; alerts both on HUD and Telegram when finished. | [ ] |
| **F3** | **Cancel Timer** | Voice: *"cancel timer"* or Telegram: `/timer cancel`. | Halts timer immediately; restores Notch to `IDLE`. | [ ] |

---

### Section G: Smart File Finder & Deep Content Search

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **G1** | **Filename Search (`/find`)** | Telegram: `/find resume` or Voice: *"find file resume"*. | Returns fast indexed matches with modified date, size, and inline download buttons. | [ ] |
| **G2** | **Deep Content Search (`/findin`)** | Telegram: `/findin invoice` or `/findin "antigravity"`. | Searches inside `.txt`, `.md`, and `.pdf` files; shows file name, page number, and excerpt. | [ ] |
| **G3** | **Pagination Buttons** | Search a term with >10 results (e.g. `/find test`). | Shows `1/2` page indicator with `Next ➡️` and `⬅️ Prev` buttons. | [ ] |
| **G4** | **Allowed Directory Guard** | Attempt to search or get a system file (e.g. `C:\Windows\System32\cmd.exe`). | Access denied by Path Guard; strictly restricted to authorized user directories. | [ ] |

---

### Section H: Clipboard Manager & Smart Transformer

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **H1** | **Read PC Clipboard** | Telegram: `/clip`. | Returns current text content of your Windows clipboard. | [ ] |
| **H2** | **Set PC Clipboard (Tier 1)** | Telegram: `/setclip Meeting notes: completed`. | Presents inline `[Approve] [Deny]` buttons; copies to PC on tap. | [ ] |
| **H3** | **Sensitive Data Redaction** | Copy a 32-character API key or token to clipboard. | Telegram `/clip` and history redact or hide token; never broadcasts credentials. | [ ] |
| **H4** | **JSON Auto-Transform** | Copy unformatted JSON: `{"a":1,"b":2}`. | Notch HUD detects JSON and shows a 1-click *"Format JSON"* pill. | [ ] |
| **H5** | **Error Stack Trace Detect** | Copy a Python `Traceback (most recent call last):` error. | Notch HUD detects error and offers *"Fix with Antigravity"* 1-click action. | [ ] |

---

### Section I: Telegram Remote Control Gateway

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **I1** | **Unauthorized User Rejection** | Send any message from a different Telegram account. | Silent drop; bot does not respond, does not pair, and does not leak info. | [ ] |
| **I2** | **Desktop Screenshot (`/screen`)** | Send `/screen` from your paired phone. | Captures full multi-monitor desktop image and delivers photo within 2s; deletes temp file immediately. | [ ] |
| **I3** | **Lock Workstation (`/lock`)** | Send `/lock` from Telegram. | Instantly locks Windows desktop (`LockWorkStation`). | [ ] |
| **I4** | **Type on Screen (`/type`)** | Open Notepad on PC. Send: `/type Hello from phone!`. | Pastes/types exact Unicode text directly into active window. | [ ] |
| **I5** | **Prompt Antigravity (`/prompt`)** | Send: `/prompt explain our architecture` or `give antigravity this prompt "hi"`. | Injects prompt straight into Antigravity session and confirms in Telegram. | [ ] |
| **I6** | **Quick Notes (`/note`)** | Send: `/note Review Q3 metrics tomorrow`. | Appends note with timestamp to `Quick_Notes.txt` in configured notes folder. | [ ] |
| **I7** | **Retrieve File (`/get`)** | Tap `[📥 Get file.pdf]` from `/find` results. | Prompts for approval/PIN if outside Tier 0; uploads file to Telegram chat. | [ ] |
| **I8** | **Diagnostics (`/diag`)** | Send `/diag`. | Returns pass/fail status for Audio, STT, Telegram, File Indexer, and Memory. | [ ] |
| **I9** | **Active Focus App (`/focus`)** | Switch to Chrome on PC. Send `/focus`. | Returns foreground application name (`Google Chrome`). | [ ] |
| **I10** | **Emergency Stop (`/stop`)** | Send `/stop`. | Cancels all running routines, aborts timers, and purges pending approvals. | [ ] |

---

### Section J: Memory of Habits Engine

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **J1** | **Habit Tracking** | Open Chrome and Spotify several times over an hour. | SQLite `habits.db` records frequency, active hours, and top apps. | [ ] |
| **J2** | **Telemetry Summary (`/memory`)** | Send `/memory` in Telegram. | Displays top apps, most requested music genres, and peak active hours. | [ ] |
| **J3** | **Forget Telemetry (`/forget`)** | Send `/forget all`. | Triggers Tier 1 approval; on confirm, purges SQLite habit records cleanly. | [ ] |

---

### Section K: Cryptographic Audit Logging

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **K1** | **Blockchain Audit Log** | Execute any action (`/screen`, `/lock`, `/type`). | Appends entry to `audit.log` containing `prev_hash`, timestamp, user ID, command, and SHA-256 hash. | [ ] |
| **K2** | **Integrity Verification (`/auditverify`)** | Send `/auditverify` in Telegram. | Traverses blockchain from genesis hash to tip; reports *"Audit Chain Intact (N records verified)"*. | [ ] |
| **K3** | **Tamper Detection Test** | Manually edit one character in `audit.log`. Run `/auditverify`. | Instantly detects mismatch; flags exact corrupted block line number. | [ ] |

---

### Section L: Windows Auto-Boot & Process Startup

| # | Feature / Action | Test Method (Input) | Expected Result | Pass / Fail |
|---|---|---|---|---|
| **L1** | **Registry & Batch Setup** | Click Notch $\to$ Settings $\to$ toggle `Boot: [ON]`. | Registers `AntigravityIsland` in `HKCU\...\Run` and writes `Start_Friday.bat` to `shell:startup`. | [ ] |
| **L2** | **Cold Boot / Restart Test** | Restart PC (`shutdown /r /t 0`). Log in to Windows. | Friday launches automatically within 3–5 seconds of desktop login without crashing. | [ ] |
| **L3** | **Working Directory Fix** | Verify Friday finds `config.json` and `habits.db` after boot. | `os.chdir()` ensures all files load from the project root regardless of Windows boot directory. | [ ] |

---

## 3. Exhaustive Loophole & Vulnerability Analysis

### Loophole 1: Telegram Security & Token Plaintext Storage
- **The Issue:** `telegram_bot_token` is currently stored in cleartext inside `config.json` in the workspace directory.
- **Attack Vector:** Any local script, malware, or shared user with read access to the project folder can exfiltrate the bot token and impersonate Friday's gateway.
- **Severity:** 🟡 Medium.
- **Fix / Mitigation:** Migrate the bot token to the **Windows Credential Manager** via `win32cred` or DPAPI (`CryptProtectData`), leaving only a reference pointer in `config.json`.

---

### Loophole 2: PIN Session TTL Window
- **The Issue:** Entering a valid PIN unlocks Tier 2 permissions for **300 seconds (5 minutes)** (`SESSION_TIMEOUT_SEC = 300`).
- **Attack Vector:** If the user unlocks with their PIN on their phone and leaves their phone unattended on a table, any physical user could send `/delete <path>` or `shutdown` within that 5-minute window without needing the PIN.
- **Severity:** 🟡 Medium.
- **Fix / Mitigation:**
  1. Reduce the session timeout from 300s to **60s**.
  2. Implement an option for **One-Time PIN (OTP)** verification for destructive commands (`/delete`, `shutdown`).

---

### Loophole 3: Windows Lock Screen & UAC Secure Desktop Blindspot
- **The Issue:** When Windows is locked (`Win+L`) or when a User Account Control (UAC) prompt is displayed, Windows moves to the isolated `Winlogon` desktop.
- **Attack Vector:** Taking a `/screen` screenshot while Windows is locked or during a UAC prompt results in a black image or GDI access violation, which can confuse remote users. Furthermore, `/type` commands cannot inject keystrokes into elevated UAC prompts.
- **Severity:** 🟢 Low (By Windows OS design).
- **Fix / Mitigation:** Catch `Win32Error: Access Denied` during screen capture and reply in Telegram: *"🖥️ Workstation is currently locked or displaying a secure UAC prompt; desktop capture is isolated by Windows security."*

---

### Loophole 4: DevTools Protocol (CDP) Ephemeral Port Shift
- **The Issue:** Antigravity communicates via an ephemeral DevTools port (`get_devtools_port()`). If Antigravity restarts or crashes, the port can change.
- **Attack Vector:** If Antigravity is updated or launched without Chromium remote debugging flags enabled, `send_prompt_silently_cdp()` fails and must fall back to clipboard pasting.
- **Severity:** 🟡 Medium.
- **Fix / Mitigation:** The dynamic port scanner in `bridge.py` probes both `DevToolsActivePort` in AppData and running local TCP listeners to re-bind dynamically on every call.

---

### Loophole 5: Ambient Speech Hallucination & Echo Re-triggering
- **The Issue:** Whisper models are sensitive to static background noise (fans, air conditioning). Low-energy humming can cause Whisper to hallucinate brief filler words.
- **Attack Vector:** In loud rooms, Friday might occasionally think she heard speech and transition to `WORKING`.
- **Severity:** 🟡 Medium.
- **Fix / Mitigation:**
  1. Dynamic energy threshold calibration: `energy_threshold = 300` prevents low-level ambient triggers.
  2. The Echo Guard suppresses the microphone for 1.2s after TTS playback finishes to prevent hearing her own voice.

---

### Loophole 6: Single-Instance Mutex Absence
- **The Issue:** If `island.py` is started twice (e.g. user manually runs `python island.py` while auto-start already ran `pythonw island.py`), two processes run concurrently.
- **Attack Vector:** Both processes will try to bind to the same global hotkeys (`Ctrl+Shift+Space`), compete for the microphone stream, and poll the Telegram Bot API simultaneously (triggering HTTP 409 Conflict).
- **Severity:** 🔴 High.
- **Fix / Mitigation:** Implement a **Win32 Named Mutex** at the very start of `island.py`:
  ```python
  import ctypes
  kernel32 = ctypes.windll.kernel32
  mutex = kernel32.CreateMutexW(None, False, "Local\\FridayDynamicIslandMutex")
  if kernel32.GetLastError() == 183: # ERROR_ALREADY_EXISTS
      sys.exit(0)
  ```

---

### Loophole 7: File Indexer Scope Boundary
- **The Issue:** For privacy, `file_finder.py` only indexes specified directories (`Desktop`, `Documents`, `Downloads`, `Notes`).
- **Attack Vector:** If a user stores critical files on secondary drives (`D:\`, `E:\`) or inside code repositories (e.g. `C:\Users\...\source`), `/find` will report *"File not found"*.
- **Severity:** 🟢 Low (Configurable).
- **Fix / Mitigation:** Allow users to add custom index directories via `config.json` (`allowed_dirs` list).

---

### Loophole 8: Telegram Network Polling Reconnect Lag
- **The Issue:** `requests.Session()` long-polling (`getUpdates`, `timeout=25`) relies on a standard TCP socket.
- **Attack Vector:** When a laptop goes to sleep or switches Wi-Fi networks, the operating system may leave the TCP socket in a half-open state. Friday might take up to 60–90 seconds to realize the socket is dead and establish a new connection.
- **Severity:** 🟢 Low.
- **Fix / Mitigation:** Added a 35-second hard socket timeout on `getUpdates` requests so connection drops are detected and reconnected within <5 seconds.

---

## 4. Master Verification Checklist

Use this checklist to verify your Friday deployment:

- [ ] **Startup:** Friday appears at the top center of the screen when Windows boots.
- [ ] **Appearance:** Notch is dead-center on your screen and matches display DPI scaling.
- [ ] **Aura:** Eye and aura transitions smoothly between Idle (Emerald), Listening (Pink), Working (Yellow), and Done (Green).
- [ ] **Voice:** *"Hey Jarvis"* triggers listening chime reliably from across the desk.
- [ ] **Hotkeys:** `Ctrl + Shift + Space` opens prompt entry bar instantly.
- [ ] **Antigravity:** Typing a command injects into Antigravity chat without stealing focus.
- [ ] **Telegram Screen:** `/screen` returns clear multi-monitor screenshot in <2 seconds.
- [ ] **Telegram Typing:** `/type Test Message` types into the active desktop application.
- [ ] **Telegram Notes:** `/note Call John at 4pm` saves to `Quick_Notes.txt`.
- [ ] **Spotify:** *"play music on spotify"* resumes playback.
- [ ] **Security:** `/auditverify` returns green shield with valid cryptographic chain.
- [ ] **Emergency:** `/stop` halts all running routines and approvals within 1 second.
