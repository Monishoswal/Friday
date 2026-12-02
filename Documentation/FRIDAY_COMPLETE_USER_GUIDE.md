# 🌟 Friday AI Dynamic Island — Complete Feature & User Guide

Welcome to the definitive guide for **Friday**, your personal desktop AI companion and Dynamic Island assistant built exclusively for **BruceB**.

This document covers **every feature, voice command, hotkey, menu, and system setting** available in Friday, all consolidated in one place.

---

## 📋 Table of Contents
1. [Starting & Stopping Friday](#1-starting--stopping-friday)
2. [Lifecycle & State Controls (Sleep, Wake, Hell)](#2-lifecycle--state-controls)
3. [Voice Commands Reference](#3-voice-commands-reference)
4. [Desktop Dynamic Island UI & Categories](#4-desktop-dynamic-island-ui--categories)
5. [Focus Timer & Productivity System](#5-focus-timer--productivity-system)
6. [Window Automator & Coding Layouts](#6-window-automator--coding-layouts)
7. [Spotify & Media Controls](#7-spotify--media-controls)
8. [Smart Clipboard Sentinel](#8-smart-clipboard-sentinel)
9. [Antigravity AI Agent Bridge & Watcher](#9-antigravity-ai-agent-bridge--watcher)
10. [Private Telegram Remote Gateway](#10-private-telegram-remote-gateway)
11. [Keyboard Shortcuts & Hotkeys](#11-keyboard-shortcuts--hotkeys)
12. [Configuration Reference (`config.json`)](#12-configuration-reference)

---

## 1. Starting & Stopping Friday

### How to Launch Friday
Run the launcher command from your project terminal:
```powershell
cd "C:\Users\Monish\.gemini\antigravity\scratch\antigravity-island"
python island.py
```
*(Or use `pythonw island.py` for silent background execution without keeping a terminal window open).*

- **Startup Greeting**: Friday expands smoothly at the top notch of your screen with an emerald aura, welcoming you: *"Hi BruceB! Friday is online and ready for you."*
- **Single-Instance Protection**: Port `49152` acts as an automated mutex lock to ensure duplicate instances never run simultaneously.

---

## 2. Lifecycle & State Controls

Friday features strict, predictable state control designed around your workflow:

```mermaid
stateDiagram-v2
    [*] --> IDLE: Launch / Startup
    IDLE --> LISTENING: Voice Detected / Mic Click
    IDLE --> WORKING: Executing Task / Query
    WORKING --> DONE: Task Completed (3.5s)
    DONE --> IDLE: Auto-settle
    IDLE --> SLEEP: Say "Sleep"
    SLEEP --> IDLE: Say "Wake Up" / "Awake" or Click Pill
    IDLE --> [*]: Say "Hell" (Total Shutdown)
    SLEEP --> [*]: Say "Hell" (Total Shutdown)
```

### 💤 Deep Sleep Mode
* **How to enter**: Say **`"Sleep"`**, `"Go to sleep"`, `"Take a nap"`, or `"Rest"`.
* **Behavior while in Sleep**:
  * The island shrinks into a minimal resting pill (150×40 px) with closed resting slit eyes.
  * **Strict Sleep Gate**: Friday ignores all background voices, conversation, mouse hovers, and Antigravity file events.
  * Auto-sleep on timer has been **disabled**—she will *never* go to sleep on her own.

### ✨ Waking Friday Up
* **How to wake her**:
  * Say **`"Wake up"`**, **`"Awake"`**, or **`"Wake up and start"`**.
  * Or **click the Dynamic Island pill** directly with your mouse.
* **Confirmation**: Friday immediately returns to `IDLE` state with open cyan eyes and announces: *"Online and ready, Sir."*

### 🛑 Complete Shutdown Kill Switch ("Hell")
* **How to trigger**: Say the word **`"Hell"`**, `"Friday hell"`, `"Hell friday"`, or `"Shut down Friday"`.
* **What happens**:
  1. Friday announces: *"Shutting down Friday completely. Goodbye, Sir."*
  2. Stops active voice listening and microphone streams.
  3. Stops the background transcript watcher and clipboard monitor.
  4. Stops the Telegram bot polling gateway.
  5. Frees and unbinds port `49152`.
  6. Destroys the window and executes `os._exit(0)` to terminate the process at the OS kernel level.
  7. **Nothing related to Friday remains running in memory**.
  8. Friday can now only be restarted **manually** by running `python island.py`.

---

## 3. Voice Commands Reference

Friday features hands-free **Continuous Active Hearing** with built-in voice barge-in. All commands below work directly by voice:

### 🎙️ Core Assistant Commands
| What You Say | Action | Friday's Response |
| :--- | :--- | :--- |
| **"Sleep"** / **"Go to sleep"** | Puts Friday into silent standby pill | *"Standing by, Sir."* |
| **"Wake up"** / **"Awake"** | Restores Friday to full active state | *"Online and ready, Sir."* |
| **"Hell"** | Completely terminates Friday process | *"Shutting down Friday completely. Goodbye, Sir."* |
| **"Stop"** / **"Cancel"** / **"Quiet"** | Instantly silences speech & halts current task | *"Stopped, Sir."* |
| **"What time is it?"** | Current local time | *"The current time is 12:45 AM, Sir."* |
| **"What's today's date?"** | Current calendar date | *"Today is Thursday, November 05, Sir."* |
| **"How do I look?"** | Opens camera & gives appearance check | Opens live webcam with dynamic compliment |
| **"How are you?"** | Friendly assistant check-in | Extroverted status reply |
| **"Tell me a joke"** | Tech / engineering humor | Dynamic joke with punchline |

### ⏱️ Focus Timer Commands
* `"Timer 25 minutes"` or `"Start a 25 minute timer"`
* `"Timer 10m"`
* `"Cancel timer"` or `"Stop timer"`

### 🎵 Music & Spotify Commands
* `"Play music"` / `"Resume music"`
* `"Pause music"` / `"Stop music"`
* `"Next track"` / `"Skip song"`
* `"Previous song"` / `"Go back"`
* `"Volume up"` / `"Volume down"`

### 💻 System & Windows Power Commands
> [!NOTE]
> Saying "sleep" puts Friday to sleep; saying "sleep pc" puts Windows to sleep!
* `"Sleep PC"` / `"Put computer to sleep"` — Enters Windows Sleep state.
* `"Lock PC"` / `"Lock screen"` — Instantly locks Windows workstation (`Win+L`).
* `"Shutdown PC"` — Initiates 5-second cancelable Windows shutdown countdown.
* `"Restart PC"` — Initiates 5-second cancelable Windows reboot countdown.
* *(To abort system shutdown/restart, say "Stop" or press Esc).*

### 🚀 App Launching Commands
* `"Open Chrome"`
* `"Open VS Code"` / `"Open Code"`
* `"Open Spotify"`
* `"Open Terminal"` / `"Open PowerShell"`
* `"Open Notepad"`
* `"Open Calculator"`

---

## 4. Desktop Dynamic Island UI & Categories

The Dynamic Island sits flush at the top bezel of your display (`pos_y=0`) with complete black transparency (`#010101`).

```
┌───────────────────────────────────────────────┐
│              [ ●  ● ] Friday                  │  <-- Resting Pill (Compact Mode)
└───────────────────────────────────────────────┘
                      ▼ Hover
┌─────────────────────────────────────────────────────────────┐
│ ⚡ Fast Tools   │ 🚀 Agent   │ 🎧 Media/Apps   │ ⚙️ Settings │  <-- 4-Category Flyout
├─────────────────────────────────────────────────────────────┤
│  ⏱️ 25m Pomodoro  │  ⏱️ 15m Focus  │  ⏱️ 5m Break  │  ⏱️ Custom │
│  🪟 Coding Layout │  🪟 Focus Tile │  📷 Check Look │  ⏹ Stop    │
└─────────────────────────────────────────────────────────────┘
```

When you hover your mouse over the pill (while awake), it smoothly glides open to reveal **4 Quick-Access Categories**:

### 1. ⚡ Fast Tools Category
* **⏱️ Preset Timers**: One-click 5m, 15m, 25m (Pomodoro), 45m timers.
* **➕ Plus 5m**: Add 5 minutes to an ongoing timer on the fly.
* **⚙️ Custom Timer**: Type any duration (e.g. `12m`, `90s`) directly.
* **🪟 Coding Layout**: Automatically docks VS Code to the left (65%) and Chrome to the right (35%).
* **🎯 Focus Layout**: Centers the active window and minimizes distractions.
* **📷 Check My Look**: Opens your webcam, assesses your outfit/appearance, and gives you a confidence compliment.

### 2. 🚀 AI Agent Bridge Category
* **Antigravity Status**: Live monitoring of what the Google Antigravity AI coding agent is currently doing.
* **Transcript Watcher**: Live display of thinking steps, tool invocations, and git file diffs.
* **Action Approvals**: In-island `Allow` and `Deny` buttons when external tool approval is needed.

### 3. 🎧 Media & Apps Category
* **Media Deck**: Interactive Play/Pause, Next, Previous buttons for Spotify.
* **Track Info**: Current song title, artist, and playback progress bar.
* **Quick Launch Grid**: Instant icons to launch Chrome, VS Code, Discord, Terminal, and File Explorer.

### 4. ⚙️ Preferences & Settings Category
* **🎙️ Active Hearing**: Toggle continuous background voice listening ON/OFF.
* **🔊 Voice Audio (TTS)**: Toggle spoken speech synthesis ON/OFF.
* **📱 Telegram Remote**: View connection status for your personal Telegram bot bridge.
* **⌨️ Hotkey Configurator**: Switch between preset hotkeys for the prompt bar and visibility toggling.

---

## 5. Focus Timer & Productivity System

When a timer is started (via voice or menu):
1. **Live Island Beacon**: The right flank of the pill displays a pulsing cyan timer countdown (`MM:SS`) and a progress fill bar.
2. **Inline Stop Button**: A dedicated `⏹` button appears in the pill for zero-friction dismissal.
3. **Finish Ring**: When the timer reaches `00:00`, Friday plays an alert chime, flashes the pill in complete green (`#4ade80`), and speaks: *"Time is up, Sir!"*

---

## 6. Window Automator & Coding Layouts

Friday can reorganize your desktop workspace instantly:
* **Coding Layout (`"arrange coding layout"`)**:
  * Locates Visual Studio Code and Google Chrome.
  * Snaps VS Code to the left 65% of the screen.
  * Snaps Chrome to the right 35% of the screen.
* **Focus Layout (`"focus layout"`)**:
  * Enlarges the primary foreground application to a centered 80% view.
* **Tile Windows (`"tile windows"`)**:
  * Equidistantly arranges open application windows across your monitors.

---

## 7. Spotify & Media Controls

Friday connects with your local Spotify application or Windows Media Transport:
* **Display**: When music plays, hovering or speaking shows song title and artist.
* **Voice Controls**: Skip tracks, pause, resume, or adjust volume hands-free while coding.

---

## 8. Smart Clipboard Sentinel

Friday monitors your Windows clipboard in the background with zero lag:
* **JSON Detection**: Formats and validates JSON automatically with a 1-click *"Format JSON"* button.
* **Code Detection**: Identifies language snippets (`python`, `javascript`, `sql`, etc.) and presents a 1-click *"Transform with Antigravity"* action.
* **Error / Traceback Detection**: Detects stack traces or compiler errors and offers an instant *"Fix this error with Antigravity"* prompt.

---

## 9. Antigravity AI Agent Bridge & Watcher

Friday operates as the physical Dynamic Island interface for Google Antigravity:
* **Direct Prompt Injection**: Type into Friday's prompt bar (`Ctrl+Shift+Space`) or speak a command—Friday injects it straight into your active Antigravity session.
* **Event HUD**: Watches `transcript.jsonl` in real time and renders:
  * 🟣 **Purple**: Antigravity is thinking / planning.
  * 🔵 **Cyan**: File diff / edits being made.
  * 🟢 **Green**: Terminal command passed or build succeeded.
  * 🔴 **Red**: Terminal error or test failure.

---

## 10. Private Telegram Remote Gateway

Control your PC and talk to Friday from your smartphone via Telegram!

* **Bot Handle**: `@BruceB_Friday_bot` (configured via `telegram_bot_token`).
* **Security**: Only responds to your configured Telegram user ID (`telegram_allowed_user_id`).
* **Remote Commands via Telegram**:
  * Send `"sleep"` — Puts Friday into sleep mode remotely.
  * Send `"wake up"` — Wakes Friday back up.
  * Send `"hell"` — Shuts down Friday completely.
  * Send `"status"` — Sends you a screenshot and summary of what is open on your desktop.
  * Send `"lock pc"` — Locks your workstation while away.
  * Send any prompt — Executes on PC or asks Antigravity.

---

## 11. Keyboard Shortcuts & Hotkeys

All hotkeys can be pressed globally from any app:

| Shortcut | Default Binding | Description |
| :--- | :--- | :--- |
| **Open Prompt Bar** | `Ctrl + Shift + Space` | Slides open the prompt entry bar for text or mic input |
| **Toggle Island Visibility** | `Ctrl + Shift + H` | Hides / reveals the island completely (manual hide) |
| **Emergency Halt / Silence** | `Ctrl + Shift + S` or `Esc` | Instantly cuts off speech and cancels active operation |
| **Cycle Visual Aura** | `Ctrl + Shift + A` | Manually steps through the 6 visual aura states for demo |

---

## 12. Configuration Reference (`config.json`)

All preferences are persisted in `config.json` inside the project folder:

```json
{
  "active_hearing": true,
  "tts_enabled": true,
  "hotkey_prompt": "Ctrl+Shift+Space",
  "hotkey_toggle": "Ctrl+Shift+H",
  "hotkey_stop": "Ctrl+Shift+S",
  "telegram_bot_token": "",
  "telegram_allowed_user_id": "",
  "auto_sleep_seconds": null,
  "honorific": "Sir",
  "user_name": "BruceB"
}
```

* `active_hearing`: Continuous voice recognition (`true`/`false`).
* `tts_enabled`: Spoken audio output (`true`/`false`).
* `auto_sleep_seconds`: Set to `null` to ensure Friday only sleeps when explicitly told to.
* `user_name`: Always addressed as **BruceB** at startup and in persona dialogue; addressed as **Sir** in runtime command confirmations.

---

### 💡 Quick Test Sheet
1. **Try Sleep**: Say `"Sleep"` ➔ Island collapses to resting slits. Mouse hover will not disturb her.
2. **Try Wake**: Say `"Wake up"` or click the pill ➔ Eyes pop open, *"Online and ready, Sir."*
3. **Try Timer**: Say `"Timer 25 minutes"` ➔ Live Pomodoro countdown appears in the notch.
4. **Try Layout**: Say `"Arrange coding layout"` ➔ VS Code and Chrome tile 65/35 on your screen.
5. **Try Kill Switch**: Say `"Hell"` ➔ Friday announces farewell and completely terminates.
