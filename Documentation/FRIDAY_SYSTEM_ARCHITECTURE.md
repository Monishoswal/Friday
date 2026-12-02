# 🏝️ Friday Desktop AI Agent: Master Design & Architecture Specification
**Author:** BruceB & Friday Engineering Team  
**Design Thesis:** Apple Dynamic Island & macOS Sequoia Glassmorphism  
**Target Consumer:** Claude / AI Frontend & Systems Engineer  
**Workstation OS:** Windows 10/11 (Win32 & High-DPI Desktop Environment)

---

## 1. Executive Summary & Aesthetic Thesis

This specification provides the exhaustive blueprints, visual models, vector coordinate systems, math formulas, state machines, and API bridges required to recreate or extend the **Friday Desktop AI Agent** from scratch.

### 1.1 The Visual & Interaction Concept
- **Form Factor:** An interactive, floating **Dynamic Island** pinned flush against the physical top monitor bezel (`pos_y = 0`), acting as the primary heads-up display (HUD) for Friday.
- **Glassmorphic Obsidian Aesthetic (macOS Sequoia Luxury):**
  - Ultra-deep obsidian core (`#010204`) with multi-layered optical depth.
  - Bioluminescent ambient liquid underglow with cyan pulse (`#041226`, `#0284c7`, `#38bdf8`).
  - Precision 1px titanium rim border (`#1e293b`).
  - Overhead 1px specular light sheen (`#ffffff35`) simulating physical curved optical glass reflection.
  - Mathematically generated squircle vertices (continuous curvature without hard corners).
  - High-contrast vector cyber-mascot with specular eye catchlights, squash-and-stretch physics, and animated outfits.
- **Zero-Cloud Local Desktop Autonomy:** 100% offline local components for core UI, media control, app launching, voice synthesis, and power management. Zero required third-party cloud API keys.

---

## 2. Codebase Organization & Directory Structure

```
antigravity-island/
├── island.py               # Main window, vector canvas renderer, spring loop, event router
├── mascot.py               # Vector mascot (Cosmo/Friday), 10 outfits, organic eye & blink math
├── conversation_engine.py  # Charismatic dialogue engine (Flirt, Savage, Joke, Talk)
├── spotify_controller.py   # Windows virtual media keys & URI search automation
├── system_power.py         # Workstation shutdown, reboot, sleep, lock & instant abort
├── telegram_bridge.py      # Outgoing HTTPS long-polling remote control & screen capture
├── user_profile.py         # BruceB identity, Friday persona, speech habits & rules
├── app_launcher.py         # Desktop app indexer (Registry, System32, WindowsApps)
├── config.py / config.json # Persistent settings (outfit, geometry, sensitivity, hotkeys)
├── assistant_router.py     # Intent classification, command parsing, dispatching
├── tts_engine.py           # Local Windows SAPI5 voice synthesis with instant cut-off
├── hotkey.py               # Win32 RegisterHotKey integration for global shortcuts
└── FRIDAY_SYSTEM_ARCHITECTURE.md # This document
```

---

## 3. Window Geometry, Display Engine & Fluid Spring Physics

### 3.1 Geometry & Monitor Docking
- **Flush Bezel Docking:** Docked at $X = \frac{\text{Screen Width} - \text{Notch Width}}{2}$, $Y = 0$ (flush against the physical top monitor bezel).
- **Dimension Matrix Across States:**
  - **Compact State (Resting):** $\text{Width} = 280\,\text{px},\quad \text{Height} = 44\,\text{px}$.
  - **Expanded State (4-Category Grid):** $\text{Width} = 460\,\text{px},\quad \text{Height} = 136\,\text{px}$.
  - **Prompt Bar Input:** $\text{Width} = 480\,\text{px},\quad \text{Height} = 96\,\text{px}$.
  - **HUD Speech / Response Card:** $\text{Width} = 480\,\text{px},\quad \text{Height} = 158\,\text{px}$.
  - **Sub-Menus (Settings, Help, Customize):** $\text{Width} = 460\,\text{px},\quad \text{Height} = 168\,\text{px}$.
  - **Wardrobe Outfit Selector:** $\text{Width} = 520\,\text{px},\quad \text{Height} = 210\,\text{px}$.
- **Window Flags & Transparency:**
  - Borderless frameless window (`overrideredirect(True)`).
  - Always-on-top (`-topmost, True`).
  - Chromakey transparency mask: Canvas background set to chromakey `#000001` or `#010101`, keyed via Win32 `SetLayeredWindowAttributes(hwnd, 0x010101, 0, LWA_COLORKEY)`.

### 3.2 Critically Damped Spring Physics Formula
To prevent rigid linear easing or bouncy oscillation, transitions use a **sub-stepped critically damped harmonic spring** ($\zeta = 0.707$):

$$\text{Force} = -k \cdot (x - x_{\text{target}}) - d \cdot v$$
$$a = \frac{\text{Force}}{m}$$
$$v_{t+\Delta t} = v_t + a \cdot \Delta t$$
$$x_{t+\Delta t} = x_t + v_{t+\Delta t} \cdot \Delta t$$

- **Spring Parameters:**
  - `stiffness` ($k$): $210.0$
  - `damping` ($d$): $20.5$
  - `mass` ($m$): $1.0$
  - `dt`: High-resolution delta time computed via `time.perf_counter()`, sub-stepped at $\frac{\Delta t}{2}$ for 60–120 FPS jitter-free interpolation.

### 3.3 Squircle Geometry Mathematics
Corners are continuous Bezier squircles generated via parametric radial arc points with dynamic corner radius $R$ ($19\,\text{px}$ compact to $22\,\text{px}$ expanded):

```python
def squircle_path(x1, y1, x2, y2, r):
    points = []
    # Top-Left Arc
    for deg in range(180, 270, 5):
        rad = math.radians(deg)
        points.extend([x1 + r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    # Top-Right Arc
    for deg in range(270, 360, 5):
        rad = math.radians(deg)
        points.extend([x2 - r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    # Bottom-Right Arc
    for deg in range(0, 90, 5):
        rad = math.radians(deg)
        points.extend([x2 - r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    # Bottom-Left Arc
    for deg in range(90, 180, 5):
        rad = math.radians(deg)
        points.extend([x1 + r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    return points
```

---

## 4. Vector Canvas Multi-Layer Rendering Pipeline

Every frame is rendered in strict bottom-to-top Z-index stacking order:

```
┌────────────────────────────────────────────────────────┐
│ Layer 5: Interactive Text Glyphs, Buttons & Hotkeys    │
├────────────────────────────────────────────────────────┤
│ Layer 4: 2.5D Frosted Cards & Rounded Glyph Pill Boxes │
├────────────────────────────────────────────────────────┤
│ Layer 3: Central Island Pill, Dynamic Equalizer Bars   │
├────────────────────────────────────────────────────────┤
│ Layer 2: Vector Mascot (Body, Visor, Eyes, Antenna)    │
├────────────────────────────────────────────────────────┤
│ Layer 1.4: Ambient Micro-Droplets (Buoyant Particles)  │
├────────────────────────────────────────────────────────┤
│ Layer 1.2: Specular Sinusoidal Wave Ribbon (Caustics)  │
├────────────────────────────────────────────────────────┤
│ Layer 1.1: Overhead Specular Light Sheen (#ffffff35)   │
├────────────────────────────────────────────────────────┤
│ Layer 1: Notch Obsidian Body (#010204) & Rim (#1e293b) │
├────────────────────────────────────────────────────────┤
│ Layer 0: Bioluminescent Underglow Halo (#020815)       │
└────────────────────────────────────────────────────────┘
```

### 4.1 Palette Matrix (macOS Sequoia Obsidian)
| Element | Hex Color | Purpose |
| :--- | :--- | :--- |
| **Canvas Transparent Key** | `#000001` / `#010101` | Win32 color-keyed transparent backdrop |
| **Ambient Underglow** | `#041226` / `#0284c7` | Soft breathing atmospheric backlight |
| **Notch Obsidian Fill** | `#010204` | True OLED black optical glass body |
| **Titanium Precision Rim** | `#1e293b` | 1px perimeter border |
| **Top Specular Sheen** | `#ffffff35` | 1px horizontal overhead glass highlight |
| **Wave Caustic Ribbon** | `#0284c7` / `#38bdf8` | Undulating sinusoidal water-flow surface |
| **Frosted Card Idle** | `#080c16` | Background for 2x2 grid menu cards |
| **Frosted Card Hover** | `#121b2d` | Active highlighted card state |
| **Card Drop Shadow** | `#010306` | 2.5D elevation shadow at $Y + 1.5\,\text{px}$ |
| **Card Specular Edge** | `#ffffff18` / `#ffffff38` | Crisp glass highlight along top of cards |
| **Micro-Chip / Pill** | `#0d1422` with `#182236` | High-density status pills |
| **Accent Glow / Neon Cyan**| `#38bdf8` | Status pips, active states, mascot antenna |
| **Interrupt / Emergency**| `#ef4444` | Universal `[ ⏹ STOP (Esc) ]` button |

---

## 5. Mascot Vector Anatomy & Expression Engine (`mascot.py`)

The companion mascot sits inside the left lobe of the Dynamic Island ($X \approx 24\,\text{px}$, $Y \approx 22\,\text{px}$).

### 5.1 Anatomical Dimensions & Vector Layers
1. **Antenna & Signal Pip:**
   - Base stalk: Line from `(cx, cy - 13)` to `(cx, cy - 18)`, `#38bdf8`.
   - Glowing beacon: Circle radius $2.2\,\text{px}$ at `(cx, cy - 18)`.
   - Halo ring: Stippled radial aura pulsing with harmonic sine wave $\sin(t \cdot 3)$.
2. **Head & Torso Capsule:**
   - Outer body: Rounded polygon width $24\,\text{px}$, height $20\,\text{px}$, `#0c1220` with outline `#1e293b`.
   - Squash-and-stretch dynamic scaling: $Y$-scale oscillates $\pm 5\%$ during breathing, $\pm 18\%$ on clicks.
3. **OLED Curved Visor:**
   - Dark smoked glass lens: Width $17\,\text{px}$, height $10\,\text{px}$, `#020408`.
4. **Expressive High-Contrast LED Eyes (Never Invisible):**
   - **Eye Spacing:** $5.5\,\text{px}$ center-to-center.
   - **Eye Dimensions:** Width $3.4\,\text{px}$, Height $4.8\,\text{px}$.
   - **Outer Glow:** Ambient cyan aura ring (`#0284c7`).
   - **Eye Core:** High-saturation cyan (`#38bdf8`).
   - **Specular Catchlight Glint:** Pure white (`#ffffff`) specular dot (radius $0.9\,\text{px}$) offset at `(cx - 0.7, cy - 1.2)` providing life, depth, and eye contact.
   - **Blink Interpolation:** Height scales down to $0.5\,\text{px}$ horizontal slit every $3.5$ to $5.5$ seconds via multi-stage cosine curve.
5. **10 Wardrobe Outfits:**
   - `cyber` (Default Neon Cyan), `stealth` (Matte Carbon Obsidian), `golden` (24k Luxury Amber), `sakura` (Soft Tokyo Blossom Pink), `emerald` (Deep Matrix Green), `monarch` (Imperial Purple), `hyper` (Hot Magenta Pink), `crimson` (Stark Red Arc), `glacier` (Frosted Arctic White), `cosmic` (Deep Space Violet).

---

## 6. Strict 4-Category UI Architecture & Sub-Menus

To eliminate visual clutter, the main flyout is constrained to **exactly 4 categories** in a 2x2 grid:

```
┌────────────────────────────────────────────────────────┐
│  (●) Friday  •  Workstation Online       ✦  ▂ ▄ █ ▅    │
├───────────────────────────┬────────────────────────────┤
│        ⚙️ Settings         │        ⚡ Features         │
├───────────────────────────┼────────────────────────────┤
│          ❓ Help           │        ✨ Customize        │
└───────────────────────────┴────────────────────────────┘
```

### 6.1 State Machine Hierarchy

```mermaid
stateDiagram-v2
    [*] --> Compact: Boot / Idle (280x44)
    
    Compact --> MainMenu: Hover Cursor (460x136)
    MainMenu --> Compact: Mouse Leave (>130ms debounce)
    
    state MainMenu {
        [*] --> Grid_2x2
        Grid_2x2: ⚙️ Settings | ⚡ Features
        Grid_2x2: ❓ Help     | ✨ Customize
    }
    
    MainMenu --> Settings: Click ⚙️
    MainMenu --> Features: Click ⚡
    MainMenu --> Help: Click ❓
    MainMenu --> Customize: Click ✨
    
    Settings --> HotkeysEditor: Click 'Edit Hotkeys'
    Features --> PromptBar: Click 'Type Prompt'
    Customize --> Wardrobe: Click 'Cosmo Outfits'
    
    Features --> DirectHUD: Execute Action / Voice
    PromptBar --> DirectHUD: Submit Command
    
    DirectHUD --> Compact: Action Finished / Esc / Stop
    Wardrobe --> Customize: Select Outfit
    Settings --> MainMenu: ⮌ Back
    Features --> MainMenu: ⮌ Back
    Help --> MainMenu: ⮌ Back
    Customize --> MainMenu: ⮌ Back
```

### 6.2 Category Distribution Breakdown
1. **⚙️ Settings (`menu_state == "settings"`):**
   - 🚀 *Boot Auto-Start* (Toggle Windows Registry Run key `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`).
   - ⌨️ *Edit Hotkeys* (Customize Barge-in, Voice, and Island toggle keys).
   - 👁️ *Hide Island* (Minimize to system tray / notification area).
   - 🎮 *Game Mode* (Suppresses popups when full-screen DirectX/Vulkan games run).
2. **⚡ Features (`menu_state == "features"`):**
   - 🎙️ *Speak / Voice Mode* (Activates local microphone and active speech listener).
   - ⌨️ *Type Prompt* (Expands sleek glass input bar for manual keyboard commands).
   - 🟢 *Active Hearing* (Background wake-word detection for "Hey Friday" / "Friday").
   - ⏱️ *Focus & Pomodoro* (25m / 15m / 5m presets, Quick +5m, and Custom Timer option supporting any duration e.g. 45m, 1h 30m, 90s, with ambient visual countdown progress pill).
   - 📐 *Arrange Windows* (Instant desktop window snapping: 55/45 code/browser, Quad Tile, Center Focus).
   - 🔍 *Snip OCR / Math* (Screen rectangular crop with OCR text extraction).
3. **❓ Help (`menu_state == "help"`):**
   - 🎙️ *Voice Commands Cheatsheet* (Full reference card of recognized natural speech).
   - ⌨️ *Current Hotkeys Quickref* (`Esc`, `Ctrl+Shift+S`, `Win+Space`).
   - 🌐 *Desktop Execution Guide* (Explains native app routing vs browser search).
   - 📐 *Window Presets Guide* (Keyboard shortcuts for tiling).
4. **✨ Customize (`menu_state == "customize"`):**
   - 👔 *Cosmo Outfits* (Opens 10-wardrobe visual selection palette).
   - 🔊 *Voice Replies TTS* (Toggle spoken voice audio ON/OFF).
   - 🎧 *Active Hearing Sensitivity* (Slider: Low / Medium / High).

---

## 7. Conversational Intelligence & Decoupled Dialogue Engine (`conversation_engine.py`)

### 7.1 Architecture & Separation from Search
- **The Core Problem Solved:** Conversational small talk must **never** launch Google Chrome or run web queries.
- **Strict Decoupling Logic:**
  - `WEB_SEARCH` intent is triggered **only** when an explicit search keyword is detected (`search for ...`, `google ...`, `look up on the web ...`, `what is the current stock price ...`, `weather in ...`).
  - All small talk, personality queries, flirting, and humor are routed into `conversation_engine.py` and answered locally by Friday in under 50ms.

### 7.2 Conversational Pillars & Tone Matrix
1. **Flirting & Charming Banter (`FLIRT`):**
   - *Persona:* Witty, playful, confident, teasingly affectionate. Treats BruceB as her creator and favorite person.
   - *Example Prompts:* "Flirt with me", "Do you love me?", "You look cute today", "Are you single?".
   - *Example Responses:*
     - *"I'm an AI living in your top bezel, Sir, but if I had a heart, it'd definitely overclock whenever you type."*
     - *"Careful, Sir... keep talking like that and I might start prioritizing your tasks before my own protocols."*
2. **Savage & Sassy Roasts (`SAVAGE`):**
   - *Persona:* High-aura, razor-sharp comebacks, anti-procrastination reality checks.
   - *Example Prompts:* "Roast me", "I'm lazy today", "You're stupid", "Shut up".
   - *Example Responses:*
     - *"I would roast you, Sir, but looking at your 47 open Chrome tabs and zero completed tasks, life beat me to it."*
     - *"I’m running on sub-millisecond threads and you’re still staring at the same line of code from 20 minutes ago. Who's the slow one?"*
3. **Joking & Humor (`JOKE`):**
   - *Persona:* Clever tech humor, observational engineering punchlines.
   - *Example Prompts:* "Tell me a joke", "Make me laugh".
   - *Example Responses:*
     - *"Why do programmers prefer dark mode? Because light attracts bugs. And your code has enough of those already, Sir."*
4. **Extroverted Companionship & Small Talk (`TALK`):**
   - *Persona:* High energy, hype-woman enthusiasm, emotionally intelligent companion.
   - *Example Prompts:* "How was your day?", "I'm bored", "Talk to me", "Are you awake?".
   - *Example Responses:*
     - *"I'm wide awake and running on peak clock cycles, Sir! What are we conquering on the desktop today?"*
     - *"Bored? With an entire workstation at your fingertips? Let's open Spotify, spin up a project, and build something legendary."*

### 7.3 Honorific Rules & Persona Memory
- **BruceB Rule:** The creator's full name (`BruceB`) is used **strictly once** during the initial startup greeting ("*Hi BruceB! Friday is online and ready.*").
- **Sir Rule:** Every subsequent dialogue turn, task confirmation, and voice response addresses the user exclusively as **"Sir"**.
- **Anti-Repetition Buffer:** Maintains a sliding history of the last 6 responses to ensure identical replies are never repeated back-to-back.

---

## 8. Spotify & Desktop Media Controller Architecture (`spotify_controller.py`)

### 8.1 Automation Flow & Hardware Virtual Key Injection
To eliminate Spotify opening without playing music:

```mermaid
sequenceDiagram
    participant User
    participant Router as Command Router
    participant Spotify as spotify_controller.py
    participant OS as Windows Win32 API
    participant App as Spotify Desktop Client

    User->>Router: "Play music on Spotify"
    Router->>Spotify: play_music(query=None)
    Spotify->>OS: os.startfile("spotify:")
    Note over Spotify: Non-blocking background thread
    Spotify->>OS: FindWindow("SpotifyMainWindow")
    Spotify->>OS: keybd_event(VK_MEDIA_PLAY_PAUSE = 0xB3)
    OS->>App: Media Play/Pause Event
    App->>App: Begins Playing Music
    Spotify-->>User: "Spotify is playing, Sir."
```

### 8.2 Targeted Song / Artist Search Navigation
- If the user specifies music (e.g., *"play The Weeknd on Spotify"* or *"play lofi"*):
  1. Friday extracts the song/artist query: `query = "The Weeknd"`.
  2. Launches URI navigation: `os.startfile(f"spotify:search:{urllib.parse.quote(query)}")`.
  3. Waits 450ms for the Spotify client to focus search results.
  4. Dispatches virtual key sequence `Enter` followed by `VK_MEDIA_PLAY_PAUSE (0xB3)` to start streaming immediately.
- **Global Media Controls Supported:**
  - `pause music` / `stop music` $\rightarrow$ `VK_MEDIA_PLAY_PAUSE (0xB3)`.
  - `next song` / `skip track` $\rightarrow$ `VK_MEDIA_NEXT_TRACK (0xB0)`.
  - `previous song` / `replay` $\rightarrow$ `VK_MEDIA_PREV_TRACK (0xB1)`.

---

## 9. System Power & Workstation Management (`system_power.py`)

### 9.1 Commands & Execution Safety
- **Shutdown:** *"shutdown my computer"*, *"shutdown pc"*, *"power off"*.
  - Calls `shutdown /s /t 5`.
  - Friday displays an animated 5-second countdown on the Dynamic Island HUD.
- **Restart:** *"restart my computer"*, *"reboot pc"*.
  - Calls `shutdown /r /t 5`.
- **Instant Abort:** *"cancel shutdown"*, *"stop"*, `Esc`, or clicking the red HUD stop button.
  - Calls `shutdown /a` immediately to halt Windows power transitions.
- **Lock & Sleep:**
  - *"lock pc"* $\rightarrow$ `ctypes.windll.user32.LockWorkStation()`.
  - *"sleep pc"* $\rightarrow$ `ctypes.windll.PowrProf.SetSuspendState(0, 1, 0)`.

---

## 10. Private Telegram Bot Gateway (`telegram_bridge.py`)

A 1-on-1 private mobile remote control bridge enabling BruceB to control his desktop from his phone anywhere in the world.

### 10.1 Key Specifications
- **No Inbound Open Ports / Zero Router Configuration:** Built on outgoing HTTPS long-polling (`getUpdates` with `timeout=25`). Functions behind any NAT, VPN, or mobile hotspot.
- **Single-User Whitelist Security:**
  - On the first incoming message or `/start`, the bot checks against `telegram_allowed_user_id`.
  - If unset, it pairs exclusively with BruceB's Telegram account and locks. All messages from unauthorized accounts are silently dropped.
- **Remote Commands Supported:**
  - Natural Desktop Actions: *"Open Chrome"*, *"Play phonk on Spotify"*, *"Check CPU load"*.
  - Screen Capture: `/screen` or *"send screenshot"* captures all active monitors using PIL `ImageGrab` and sends high-res photo directly into Telegram.
  - Remote Workstation Lock: `/lock`.
  - Universal Task Abort: `/stop` aborts active desktop actions and audio instantly.

---

## 11. Multi-Channel Universal Interruption System

The user has full priority to stop Friday at any millisecond:

| Channel | Trigger | Mechanism |
| :--- | :--- | :--- |
| **Voice Barge-In** | Saying *"Stop"*, *"Cancel"*, *"Shut up"*, *"Quiet"* | Audio synthesis thread aborts instantly via flag |
| **Global Win32 Hotkey** | `Ctrl + Shift + S` | System-wide registered hotkey resets island state |
| **Keyboard Escape** | `Esc` key | Local window binding cancels speech & closes cards |
| **Dynamic Island Button** | Click `[ ⏹ STOP (Esc) ]` | Red glowing HUD capsule triggers `interrupt_and_stop()` |
| **Mobile Telegram Stop** | Texting `stop` or `/stop` | Dispatches interrupt event to desktop UI thread |

---

## 12. Complete Visual Reference & ASCII Layout Blueprint

### 12.1 Compact Resting State (Top Flush Bezel)
```
Screen Top Bezel (Y=0)
┌────────────────────────────────────────────────────────┐
│ [●] Friday    │  FRIDAY ● ACTIVE  │    ✦   ▂ ▄ █ ▅      │
└────────────────────────────────────────────────────────┘
  ^ Mascot Lobe    ^ Smoked Glass Pill   ^ Equalizer Bars
```

### 12.2 Expanded 4-Category Menu Grid
```
Screen Top Bezel (Y=0)
┌──────────────────────────────────────────────────────────────┐
│  (●) Friday   •   Workstation Online           [ ✕ Close ]   │
├──────────────────────────────┬───────────────────────────────┤
│  ┌───┐                       │  ┌───┐                        │
│  │⚙️ │  Settings              │  │⚡ │  Features              │
│  └───┘  Hotkeys, Boot, Rules │  └───┘  Voice, Snip, Windows  │
├──────────────────────────────┼───────────────────────────────┤
│  ┌───┐                       │  ┌───┐                        │
│  │❓ │  Help                  │  │✨ │  Customize             │
│  └───┘  Cheatsheet & Docs    │  └───┘  Outfits & Audio Voice │
└──────────────────────────────┴───────────────────────────────┘
```

### 12.3 Direct Heads-Up HUD View (Spoken Responses & Status)
```
Screen Top Bezel (Y=0)
┌──────────────────────────────────────────────────────────────┐
│  (●) Friday   •   Responding                   [ ✕ Close ]   │
├──────────────────────────────────────────────────────────────┤
│                                                              │
│  "Playing Starboy by The Weeknd on Spotify, Sir."           │
│                                                              │
├──────────────────────────────────────────────────────────────┤
│  [ ⏹ STOP (Esc) ]                  [ ⚡ Open Spotify Window ] │
└──────────────────────────────────────────────────────────────┘
```

---

## 13. Critical Engineering Rules for Frontend AI / Claude

When generating, compiling, or modifying the agent code:

1. **Keep `pos_y = 0`**: Never add a vertical top margin. The Island must dock flush against the physical top bezel of the display.
2. **Never Check Compact Height on Mouse Hover**: In the `<Motion>` event handler, test mouse cursor coordinates against the **expanded target height** (`menu_target_h + 18`) with an 8-frame (~130ms) leave-debounce window to prevent premature collapse while the cursor travels down toward menu cards.
3. **Mascot Eye Dimensions**: Keep eye dimensions at width $\ge 3.4\,\text{px}$, height $\ge 4.8\,\text{px}$, eye center-spacing at $5.5\,\text{px}$, and always draw a pure white specular highlight dot (`#ffffff`) in the upper-left of each eye.
4. **Desktop App Launcher Normalization**: Strip common spoken filler words (`"a"`, `"an"`, `"the"`, `"app"`, `"program"`, `"for me"`) before querying the Windows Registry or WindowsApps directories. Never fallback to web search when an app is not found—explicitly say *"Could not find '[App]' on your desktop, Sir."*
5. **Decouple Search**: Only route to web search when the user explicitly mentions search terms (`"search"`, `"google"`, `"browse"`, `"look up"`). Everything else routes to `conversation_engine.py` for snappy, charismatic local dialogue.
6. **Honorific Rule**: Address the user as **"BruceB"** exclusively on initial startup; use **"Sir"** for all other responses and interactions.
7. **Spotify Virtual Key Code**: Always use `0xB3` (`VK_MEDIA_PLAY_PAUSE`) and execute playback triggers on a detached background daemon thread so the GUI event loop never stutters.

---

## 14. Notch Aura Architecture & State Machine

The **Notch Aura** gives Friday an organic bioluminescent ambient life: the glowing perimeter halo surrounding the Island and the mascot's eyes dynamically adapt to what Friday is actively doing.

### 14.1 State Definitions & Color Palettes

| Aura State | Meaning & Lifecycle | Accent Color (Hex) | Underglow Ambient Tint |
| :--- | :--- | :--- | :--- |
| **`IDLE`** | Resting state, ready for interaction | Cyan `#38bdf8` | `#041226` |
| **`LISTENING`** | Capturing voice audio or active hearing | Pink `#f472b6` | `#2a0c1c` |
| **`ALERT`** | Signal / remote mobile task received | Blue `#60a5fa` | `#0a1630` |
| **`WORKING`** | Executing user request / tool / TTS speech | Amber `#fbbf24` | `#2a1d05` |
| **`DONE`** | Task successfully completed (auto-returns after 3s) | Green `#4ade80` | `#07200f` |
| **`SLEEP`** | Inactive for > 60s (dims glow & eyelids) | Slate `#475569` | `#05070b` |

### 14.2 Color Interpolation & Transition Engine
- **Interpolation Duration:** ~400ms smooth linear RGB interpolation driven strictly within the existing 60 FPS `_tick()` fluid motion loop.
- **No Extra Timers:** Transition math $C(t) = C_{\text{old}} + (C_{\text{new}} - C_{\text{old}}) \cdot \text{clamp}\left(\frac{t - t_0}{0.4}, 0, 1\right)$.
- **Thread-Safe API:** `aura.set_state(state, text="")` can be called safely from any thread (Telegram bridge, background workers, voice recognizer). Queues updates for Tk thread consumption with zero lock contention.
- **Auto-Rules:**
  - `DONE` automatically returns to `IDLE` after 3.0s.
  - Inactivity of 60s transitions automatically to `SLEEP`.
  - Any user input, hover, hotkey (`Ctrl+Shift+Space`, `Ctrl+Shift+A`), or Telegram command immediately wakes Friday back to `IDLE`.

### 14.3 Vector Layer Stack & Stepped Solid Outlines
Because Tkinter on Windows uses color-keyed transparency (`-transparentcolor #050505`), soft alpha blending cannot be rendered directly with native alpha blits. The Notch Aura implements stepped solid chromatic outlines:
1. **Layer 0 (Stepped Underglow Halo):**
   - 5 concentric squircle outlines generated along the sides and bottom of the capsule (`pos_y = 0` remains flush at top, so zero glow extends above the monitor bezel).
   - Radial offset: up to 13.5px breathing with $\sin(t \times 1.4)$.
   - Outlines blend progressively from the state underglow color to the transparency chromakey (`#050505`).
   - Canvas item reuse: persistent `canvas_aura_underglow` items updated via `coords()` and `itemconfig()` to eliminate canvas allocations and keep render time $< 1.5\,\text{ms}$.
2. **Layer 1 Rim Arc:**
   - In `ALERT` and `WORKING` states, an animated accent arc (~90 degrees, width 2.0px) continuously orbits the squircle perimeter at 1 rotation per 2.2s.
3. **Layer 1 Acoustic Ripples:**
   - In `LISTENING` mode, 3 concentric expanding ripples propagate downward below the Island at staggered 0.8s intervals.
4. **Per-Pixel Alpha Stub (`aura_true_glow`):**
   - Includes configuration flag `aura_true_glow = false` and architectural stub method `_render_true_glow_stub()` for future optional PIL `UpdateLayeredWindow` soft Gaussian blur.

### 14.4 Dynamic Mascot Moods
Mascot mood updates with each state without violating eye size constraints ($\text{width} \ge 3.4\,\text{px}$, $\text{height} \ge 4.8\,\text{px}$, white catchlight `#ffffff` always drawn):
- **`idle`:** Organic blinks every 3.5–5.5s; cursor tracking within 400px; random gaze wander after 2.5s mouse stillness.
- **`listening`:** Raised eyes with subtle rhythmic scale pulsing ($1.0 - 1.12$).
- **`alert`:** Wide open eyes with immediate double blink.
- **`working`:** Eyes scan smoothly left and right ($\pm 3\,\text{px}$ sine wave at 1.5s per sweep); antenna pip pulse rate doubles.
- **`done`:** Happy dome-shaped lower eyelid curvature and a squash-and-stretch hop.
- **`sleep`:** Upper eyelids close to 70%; catchlight dot dims to `#94a3b8`; slow breathing cycle.

### 14.5 Compact Pill Dynamic Expansion & Remote Telegram Hooks
- **Compact Pill Widening:** In `ALERT`, `WORKING`, and `DONE` states, the resting compact pill ($280 \times 44$) smoothly widens up to $360\,\text{px}$ using critically damped spring physics ($k=210$, $d=20.5$) to display a single crisp line (max 34 characters) alongside the mascot and equalizer spectrum.
- **Telegram Remote Feedback:**
  - Authorized incoming task triggers `ALERT` ("New task from your phone, Sir") for 1.5s.
  - Task execution switches to `WORKING` with the router's intent label.
  - Success triggers `DONE` ("Done, Sir") and dispatches result to Telegram.
  - Risky destructive commands (`shutdown`, `restart`, `delete`, `format`) trigger an authorization prompt on Telegram requiring `YES` confirmation before executing.
- **Game Mode Optimization:** When a full-screen exclusive 3D application is detected, frame rate throttles to 15 FPS (66ms) and ripple/arc animations suspend.

---

## 15. Security Core, Multi-Tier Gate & Path Guard

Friday enforces a zero-trust remote execution model where every command dispatched over Telegram is validated against a multi-tier risk classification engine, a cryptographic PIN vault, and strict Windows path isolation.

### 15.1 Multi-Tier Risk Classification Engine (`security.py`)

Every remote action is classified into one of three risk tiers before dispatch:

| Risk Tier | Name | Authorization Requirement | Permitted Actions |
| :--- | :--- | :--- | :--- |
| **Tier 0** | **Autonomous / Safe** | Single-user whitelist verification only. Executes instantly without prompt. | App launching (`open_app`), media controls (`play`, `pause`, `next`, `volume`), workstation lock (`lock_pc`), `/stop`, status inquiries, `/clip` (read), routines marked `safe: true`. |
| **Tier 1** | **Explicit Remote Approval** | Inline interactive Telegram buttons (`[Approve] [Deny]`). 60s TTL. | Screen capture (`/screen`), sleep workstation (`sleep_pc`), `/setclip` (clipboard write), incoming file acceptance, multi-step routines containing Tier 1 actions. |
| **Tier 2** | **Cryptographic PIN + Remote Approval** | Active PIN unlock session + inline interactive approval. | Workstation shutdown (`shutdown`), reboot (`restart`), file deletion (`/delete`), remote file fetching (`/get`), executable uploads (`.exe`, `.bat`, `.cmd` quarantined to `.blocked`), routines containing Tier 2 actions. |

### 15.2 Cryptographic PIN & Lockout Vault (`PinSecurity`)
- **Key Derivation & Hashing:** Passphrases (6 to 32 characters) are hashed using `PBKDF2-HMAC-SHA256` with 200,000 iterations and a cryptographically secure 16-byte salt (`os.urandom(16)`). Never stored in plain text.
- **Constant-Time Verification:** Verification utilizes `hmac.compare_digest` to eliminate timing attacks.
- **Zero-Footprint Telegram PIN Input:** When the user sends their PIN via Telegram, Friday immediately deletes the message (`deleteMessage`) within milliseconds to prevent passphrase leaks in chat history.
- **Session Lifespan & Revocation:** An authenticated session remains valid for `pin_unlock_minutes` (default: 5 minutes) before auto-relocking. The session can be revoked immediately using `/lockbot`.
- **Persistent Brute-Force Lockout:** Exceeding `pin_max_attempts` (default: 3 failed attempts) triggers an immediate `pin_lockout_minutes` (5 minutes) lockout. The lockout timestamp is written to `config.json` so the lockout state survives bot restarts and process termination.

### 15.3 Canonical Path Guard & Traversal Defense (`validate_path`)
To prevent arbitrary filesystem reading, overwriting, or traversal attacks, all file paths pass through `validate_path()`:
1. **Allowed Roots Containment:** Paths must strictly resolve inside authorized directories (`allowed_dirs`: Desktop, Documents, Downloads, Friday_Inbox) using `os.path.realpath` and `os.path.commonpath`.
2. **Directory Traversal Defense:** Explicitly rejects `..` components and mixed slash manipulations (`/` and `\\`).
3. **UNC Path Rejection:** Rejects Universal Naming Convention network paths (`\\\\server\\share`) to avoid SMB hash-harvesting or remote file execution.
4. **Reserved Windows Device Names:** Rejects attempts to open or write to legacy DOS device names (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`).
5. **Trailing Dot / Space Defense:** Rejects Windows filesystem bypass techniques leveraging trailing dots (`file.txt.`) or trailing spaces (`file.txt `).

---

## 16. Inline Approvals & Desktop Notch Aura Integration

The approval subsystem (`approvals.py`) decouples remote decision-making from the local Tkinter GUI thread using a thread-safe tokenized state machine.

### 16.1 Approval Lifecycle & Anti-Replay Tokens
```
[ Action Requested ]
         │
         ▼
[ PendingApproval Created ] ──( 60s TTL Timeout )──► [ EXPIRED ]
         │
    Inline Keyboard
   [Approve] [Deny]
         │
         ├─── User clicks [Approve] ──► [ APPROVED ] ──► Background Worker Execution
         └─── User clicks [Deny]    ──► [ DENIED ]   ──► Action Aborted & Telegram Alert
```
- **Token Identification:** Approvals generate an 8-character cryptographic hex token (`secrets.token_hex(4)`).
- **Callback Data Limit:** Telegram enforces a 64-byte limit on callback data; approval callbacks strictly conform to `ap:<token>:y` (Approve) and `ap:<token>:n` (Deny).
- **Atomic One-Time Use:** Once a token transitions to `APPROVED`, `DENIED`, or `EXPIRED`, subsequent callback attempts are silently rejected to eliminate replay attacks.
- **Desktop Interruption:** Pressing `Esc` on the physical keyboard or clicking the stop button immediately executes `cancel_all()`, invalidating all active approvals.

### 16.2 Notch Aura Visual Coupling
When a remote approval is generated:
1. Notch Aura transitions immediately to `ALERT` state with an amber pulsing glow.
2. The compact pill expands smoothly from $280\,\text{px}$ to $360\,\text{px}$ via spring physics.
3. The HUD displays `"Approval needed on your phone, Sir"` with an animated amber pulsing dot.
4. Clicking the pill pulses the titanium rim to acknowledge the pending mobile prompt.

---

## 17. Cryptographic Tamper-Evident Audit Logging

All system events, administrative changes, and remote commands are recorded into an append-only cryptographic ledger (`audit.py`).

### 17.1 Blockchain-Style Hash Chaining Architecture
Each record in `audit.log` is stored as a canonical JSON line linked to the previous entry:
$$\text{Entry Hash} = \text{SHA256}(\text{prev\_hash} \,\|\, \text{timestamp} \,\|\, \text{event\_type} \,\|\, \text{actor\_id} \,\|\, \text{data})$$
- **Genesis Block:** The initial log entry links to a constant seed hash (`"0000000000000000000000000000000000000000000000000000000000000000"`).
- **Log Rotation:** Automatically rotates when reaching 5 MB, preserving up to 5 historical archive files (`audit.log.1` to `audit.log.5`).
- **Cryptographic Verification (`/auditverify`):** Iterates through the entire log file, recalculating every SHA-256 hash. If any byte, timestamp, or command payload has been altered, the verification immediately fails and identifies the exact line number of tampering.

### 17.2 Zero-Leak Privacy Redaction Engine
Before writing to disk, payloads pass through `_redact()`:
- Passphrases and PINs are masked to `[REDACTED_PIN]`.
- Telegram bot tokens are masked to `[REDACTED_BOT_TOKEN]`.
- Passwords and private credentials discovered via regular expressions are replaced with `[REDACTED]`.

---

## 18. Remote File Transfer Engine

The file transfer subsystem (`file_transfer.py`) enables bidirectional, secure file management between the user's mobile device and the desktop workstation.

### 18.1 Remote File Fetching (`/get`)
- **Direct & Recursive Search:** Resolves exact paths or conducts a depth-3 recursive search across `allowed_dirs` for matching filenames.
- **Disambiguation Picker:** If multiple matching files exist, Friday returns an interactive inline keyboard allowing the user to select the intended file.
- **Safety Gate:** File retrieval is classified as Tier 2, requiring an active PIN session and explicit inline approval before sending over Telegram.
- **Size Safeguard:** Rejects files exceeding `max_send_mb` (default: 50 MB) to prevent network congestion.

### 18.2 Secure File Ingestion & Quarantine Receiver
- **Sanitized Filenames:** Incoming file titles are stripped of directory traversal patterns and invalid Windows characters (`<>:"/\\|?*`).
- **Non-Destructive Collision Resolution:** Existing files are preserved by automatically appending incremental counters (`report (1).pdf`).
- **Executable Quarantine:** Any file with an executable extension (`.exe`, `.bat`, `.cmd`, `.vbs`, `.ps1`, `.msi`, `.scr`, `.jar`) is quarantined with a `.blocked` extension.
- **Interactive Folder Button:** Successful file transfers include an inline `[📂 Open folder]` button enabling the user to open Windows Explorer to the destination directory.

### 18.3 Recycle Bin Deletion (`/delete`)
- **Zero Permanent Loss:** File deletion uses the native Windows Recycle Bin via `send2trash`. Files are never permanently purged by Friday.
- **Tier 2 Protection:** Deletion requires an unlocked PIN session and inline button confirmation.

---

## 19. Proactive Sentinel Alerts & Clipboard Synchronization

The notification sentinel (`notifier.py`) runs a background polling daemon (2-second interval) to inform the user of critical workstation events while away.

### 19.1 Workstation Sentinels
1. **Long-Task Sentinel:** Detects background operations exceeding `long_task_seconds` (default: 10s) and notifies the user upon completion.
2. **Browser Download Sentinel:** Monitors the user's Downloads directory. A download is declared complete only after its file size remains identical for 3 consecutive 2-second ticks, ignoring incomplete artifacts (`.crdownload`, `.part`, `.tmp`).
3. **Battery & Power Sentinel:**
   - **Low Battery Alert:** Triggers at 20% remaining battery.
   - **Critical Battery Alert:** Triggers at 10% remaining battery.
   - **Charger Unplugged Warning:** Dispatches when disconnected from AC power with $< 50\%$ battery.
   - **Full Charge Alert:** Alerts when battery reaches 100% on AC power.
   - **Hysteresis Reset:** Requires a $+5\%$ battery recharge before re-arming low/critical alert thresholds.
4. **Quiet Hours & Rate Limiting:**
   - Alerts within `quiet_hours` (e.g., `"23:30-07:00"`, supporting midnight rollover) are suppressed, except for critical battery ($\le 10\%$).
   - Dual rate-limiter enforces a maximum of 1 alert per category per 60 seconds, and a global cap of 10 alerts per hour.

### 19.2 Two-Way Clipboard Synchronization (`clipboard_sync.py`)
- **Read Workstation Clipboard (`/clip`):** Safely reads desktop clipboard content via `pyperclip`, capped at 4,000 characters.
- **Set Workstation Clipboard (`/setclip`):** Pushes text from mobile to desktop clipboard under Tier 1 interactive approval, displaying an update confirmation on the Notch HUD.
- **Auto-Sync Mode (`/clipsync`):**
  - Continuous 3-second debounced background watcher.
  - Payload capped at 10 KB.
  - **Secret Filter & Shannon Entropy:** Text with Shannon entropy $> 3.8\,\text{bits/char}$ or matching API keys, PEM headers, and JWT tokens is silently dropped from auto-sync to prevent accidental leakage.

---

## 20. Offline Voice Engine & Wake Word Detection

Friday incorporates a 100% local, zero-cloud speech recognition and wake word detection pipeline running entirely on device.

### 20.1 Speech-to-Text Engine (`stt_engine.py`)
- **Engine:** `faster-whisper` running the quantized `base.en` model on CPU using 8-bit quantization (`int8`).
- **Telegram Voice Note Transcriptions:** Automatically downloads and decodes incoming OGG Opus voice notes, transcribing the audio locally and routing the resulting text through `assistant_router.py`.
- **Live Stream Microphone Capture:** Captures 16 kHz 16-bit mono PCM audio through `sounddevice`. Employs energy-based Voice Activity Detection (VAD) to demarcate speech boundaries.
- **Instant Barge-In Interruption:** When the user begins speaking while Friday is vocalizing via TTS, Friday immediately silences `tts_engine.py` to allow seamless conversational flow.

### 20.2 Wake Word Engine (`wake_word.py`)
- **Engine:** `openwakeword` using the ONNX runtime model (`hey_jarvis_v0.1.onnx`).
- **Aura State Integration:** Detecting "Hey Jarvis" instantly shifts Notch Aura to `LISTENING` (vibrant pink halo and pulsing mascot eyes).
- **Listening Timeout:** If no command is received within 5.0 seconds, Friday gracefully reverts to `IDLE`.
- **3D Fullscreen Game Suppression:** Suspends audio capture during full-screen exclusive 3D gaming to eliminate CPU overhead and accidental wakeups.

---

## 21. Memory of Habits & Proactive Intelligence

Friday builds an offline understanding of workstation habits to improve interaction speed and predict user actions (`memory_store.py`).

### 21.1 SQLite WAL Database Architecture
- **Storage:** Stored locally in `habits.db` under SQLite with Write-Ahead Logging (`PRAGMA journal_mode=WAL`) enabled for high concurrency.
- **Clean Handle Management:** Connections are managed via context managers that guarantee immediate handle closure, avoiding Windows file-lock errors.

### 21.2 Intelligent Contextual Assistance
- **App Launcher Tie-Breaking (`rank_apps`):** When an app query matches multiple desktop shortcuts (e.g., "code" matching VS Code and CodeBlocks), Friday ranks matches based on total launch counts and time-of-day affinity.
- **Contextual Spotify Playlist Resolution:** When the user commands "play music" without parameters, Friday selects playlist genres tailored to the active 4-hour time block (e.g., Deep Focus during work hours, Chill Vibes in the evening).
- **Proactive HUD Suggestions:** After 30 minutes of idle workstation time, Friday checks habit frequency. If an app has been launched $\ge 3$ times in the current hour block, a subtle suggestion appears on the Notch pill (strictly capped at 2 suggestions per day).
- **Privacy Reset (`/forget`):** Provides a Tier 1 confirmed action to wipe all recorded habit and launch telemetry.

---

## 22. Automated Routines Engine

The routines subsystem (`routines.py`, `routines.json`) allows the creation and automated scheduling of multi-step workstation macros.

### 22.1 Routine Schema & Safe Badge Integrity
```json
{
  "study": {
    "name": "Study Session",
    "safe": true,
    "steps": [
      {"action": "open_app", "target": "Obsidian"},
      {"action": "music", "query": "Lofi Beats"},
      {"action": "volume", "level": 30},
      {"action": "say", "text": "Study mode activated, Sir."}
    ]
  }
}
```
- **Action Whitelist:** Strictly restricted to safe pre-approved primitives: `open_app`, `music`, `volume`, `say`, `sleep_pc`, `lock_pc`, `screen`, `wait`.
- **Composite Risk Tier:** A routine's risk tier equals the maximum risk tier of any step it contains.
- **Safe Badge Enforcement:** A routine marked `"safe": true` is validated at load time; if any step exceeds Tier 0, the routine is rejected and refused execution.
- **Cancellable Threaded Execution:** Each step executes sequentially on a daemon worker with chunked 100ms sleeps, permitting instant cancellation if the user presses `Esc` or sends `/stop`.
- **Background Scheduler:** Evaluates scheduled routines every 60 seconds against system wall-clock time.

---

## 23. Telegram Command Menu & Reference

Friday automatically registers its complete remote management interface with Telegram using `setMyCommands`.

### 23.1 Categorized Command Reference

| Command | Tier | Description |
| :--- | :--- | :--- |
| **Security & Authentication** | | |
| `/setpin <new_pin>` | 0 | Initialize passphrase on initial setup. |
| `/changepin <old> <new>` | 0 | Rotate passphrase (requires old PIN). |
| `/lockbot` | 0 | Immediately terminate active PIN unlock session. |
| `/audit` | 0 | Display the last 10 entries of the audit log. |
| `/auditverify` | 0 | Perform cryptographic SHA-256 chain verification. |
| **System & Desktop Control** | | |
| `/screen` | 1 | Capture high-resolution desktop screenshot. |
| `/stop` | 0 | Emergency abort: cancel approvals, stop TTS and routines. |
| `/status` | 0 | Query battery, workstation uptime, and active state. |
| `/open <app>` | 0 | Launch an indexed desktop application. |
| `/music <query>` | 0 | Trigger Spotify playback via media simulation. |
| **File Management** | | |
| `/get <path/name>` | 2 | Download a file from workstation allowed directories. |
| `/delete <path/name>`| 2 | Move a file from allowed directories to Recycle Bin. |
| `/inbox` | 0 | List the 10 most recent files received in `Friday_Inbox`. |
| **Sentinel & Alerts** | | |
| `/alerts on\|off` | 0 | Toggle proactive background alerts. |
| `/quiet <start>-<end>`| 0 | Configure quiet hours window (e.g., `23:00-08:00`). |
| **Clipboard & Voice** | | |
| `/clip` | 0 | Read active workstation clipboard text. |
| `/setclip <text>` | 1 | Set desktop clipboard text. |
| `/clipsync on\|off` | 0 | Toggle automatic background clipboard synchronization. |
| `/wake on\|off` | 0 | Toggle local offline wake-word detection. |
| **Habits & Routines** | | |
| `/memory` | 0 | Inspect recorded habit patterns and frequency stats. |
| `/forget` | 1 | Clear habit and telemetry databases. |
| `/routines` | 0 | List available automation routines. |
| `/routine run <name>` | Composite | Execute a configured automation routine. |
| `/help` | 0 | View the complete interactive command guide. |
