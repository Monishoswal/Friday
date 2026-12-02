# Friday Desktop AI Agent — Manual Verification Guide

This guide provides end-to-end testing procedures across Desktop and Mobile Telegram to verify all Friday subsystem integrations.

---

## Pre-Flight Checklist
1. Ensure `config.json` has your `telegram_allowed_user_id` and bot token configured.
2. Launch Friday:
   ```cmd
   python island.py
   ```
3. Confirm Friday's OLED Obsidian notch is seated flush against the absolute top bezel (`pos_y = 0`) with zero top margin.
4. Verify Cosmo mascot eyes are rendered in idle Cyan (`#38bdf8`) with white catchlight dots.

---

## Phase 1: Security Core, Approvals & Tamper-Evident Audit

### 1.1 Whitelist Verification
- **Test:** Send a message to your Telegram bot from a non-whitelisted account.
- **Expected:** The message is silently dropped. Friday does not respond, does not expand, and logs nothing unauthorized.

### 1.2 PIN Passphrase & Session Unlock
- **Test:** Send `/setpin FridayPass123` on Telegram.
- **Expected:**
  1. The bot instantly deletes the message containing the raw PIN to protect your secret.
  2. Friday confirms: *"PIN successfully set and session unlocked for 5 minutes, Sir."*
  3. Send `/lockbot` to lock the session immediately.
  4. Send 3 wrong PIN attempts. Friday replies with lockout active for 5 minutes and remaining time.
  5. Restart Friday and verify the lockout persists.

### 1.3 Inline Approvals & Desktop HUD
- **Test:** Send `/screen` or `sleep pc` from Telegram.
- **Expected:**
  1. Telegram displays an inline keyboard with `[Approve]` and `[Deny]`.
  2. The Desktop Island compact pill widens to 360px and displays:
     `"Approval needed on your phone, Sir"` with an amber pulsing indicator.
  3. Clicking the compact pill does not open an OS window; it pulses an amber ripple.
  4. Tap `[Approve]` on Telegram: Friday takes the screenshot/executes the action and updates Telegram message to show approval timestamp.
  5. Tap `[Deny]` on a second action: Friday cancels the action.
  6. Send `/stop` or press `Esc` on Desktop: all pending approvals are atomically cancelled.

### 1.4 Cryptographic Audit Chain Verification
- **Test:** Send `/audit 5` on Telegram to view recent records.
- **Test:** Send `/auditverify` on Telegram.
- **Expected:** Friday confirms: *"🛡️ Audit Chain Integrity: All cryptographic SHA-256 block hashes verified intact, Sir."*

---

## Phase 2: File Transfer Engine

### 2.1 Remote File Retrieval (`/get`)
- **Test:** Send `/get sample.txt` or `/get <path>` on Telegram.
- **Expected:**
  1. Path Guard ensures target is strictly inside authorized folders (`Desktop`, `Documents`, `Downloads`, `Friday_Inbox`).
  2. If locked, Friday prompts for Tier 2 PIN authentication.
  3. An approval card appears on Telegram with filename and size.
  4. On approval, Friday dispatches the file as a Telegram Document (or Photo for images).
  5. Files > 50 MB are declined with a clear Telegram limit explanation.

### 2.2 Receiving Files from Phone to PC
- **Test:** Send an image or document from Telegram to Friday.
- **Expected:**
  1. Friday requests Tier 1 inline approval with sanitized filename and size.
  2. On approval, file is saved to `~/Friday_Inbox`.
  3. Friday replies with file size, SHA-256 hash, and inline button `[Open folder]`.
  4. Tapping `[Open folder]` opens the Inbox directory in Windows File Explorer.
- **Test:** Send an executable file (`setup.exe` or `test.bat`).
- **Expected:** Friday marks it as Tier 2 (requires PIN), saves it with `.blocked` extension (`setup.exe.blocked`), and never auto-executes.

### 2.3 Safe Recycling (`/delete`)
- **Test:** Send `/delete ~/Documents/test.txt`.
- **Expected:** Requires PIN and approval. File is moved to the Windows Recycle Bin (via `send2trash`). It is NOT permanently destroyed.

### 2.4 Inbox Inspection (`/inbox`)
- **Test:** Send `/inbox` on Telegram.
- **Expected:** Displays the 10 most recent files saved in `Friday_Inbox` with size and timestamp.

---

## Phase 3: Phone Alerts & Clipboard Sync

### 3.1 Clipboard Synchronization
- **Test:** Copy text on your PC and send `/clip` from Telegram.
  - **Expected:** Friday replies with the PC clipboard text (up to 4000 characters).
- **Test:** Send `/setclip Hello from phone, Sir` on Telegram.
  - **Expected:** Prompts for Tier 1 approval. On approval, PC clipboard is updated, and the Desktop Island shows `"📋 Clipboard updated from phone, Sir"`.
- **Test:** Send `/clipsync on` on Telegram.
  - **Expected:** Enables 2-way auto-push. Copy normal text on PC -> Pushed to Telegram after 3s debounce. Copying passwords or API keys is suppressed by the secret filter.

### 3.2 Battery & Download Alerts
- **Test:** Send `/alerts` to inspect alert configuration and quiet hours.
- **Test:** Set quiet hours with `/quiet 23:00-08:00`.
- **Expected:** Non-critical notifications are silenced during the window. Critical battery alerts (<= 10%) bypass quiet hours.

---

## Phase 4: Offline Voice & Wake Word

### 4.1 Telegram Voice Notes
- **Test:** Send a Telegram voice message (e.g. saying *"Open Spotify and play music"*).
- **Expected:** Friday downloads the OGG Opus audio, transcribes it locally using Faster-Whisper CPU int8, replies with `"🎙️ Heard: \"Open Spotify and play music\""`, and executes the command.

### 4.2 Local Wake Word ("Hey Jarvis")
- **Test:** Send `/wake on` or toggle in Friday Customize menu.
- **Expected:** Saying *"Hey Jarvis"* triggers the Notch Aura to switch to **LISTENING** (Pink `#f472b6` aura + pulsing eyes), expands the Island, and awaits command for 5 seconds before returning to IDLE.
- **Test:** Launch a full-screen application or game.
- **Expected:** Wake word is suppressed in game mode (`is_game_hidden`).

---

## Phase 5: Memory of Habits

### 5.1 Telemetry & Contextual Defaults
- **Test:** Send `/memory` on Telegram.
- **Expected:** Displays top 5 launched applications, top music queries, and peak activity hours.
- **Test:** Say or send *"play music"* without specifying an artist or playlist.
- **Expected:** Friday picks your habitual music for the current hour block (e.g. lo-fi in the morning, synthwave at night).
- **Test:** Send `/forget app` or `/forget all`.
- **Expected:** Prompts for Tier 1 confirmation and clears telemetry.

---

## Phase 6: Automated Routines

### 6.1 Inspecting & Running Routines
- **Test:** Send `/routines` on Telegram.
- **Expected:** Displays available routines (`study` [Safe], `night_mode` [Tier 1]).
- **Test:** Send `/routine run study`.
- **Expected:** Tier 0 safe routine executes sequentially without interrupting your workflow:
  1. Opens Notion.
  2. Opens Spotify.
  3. Plays study beats.
  4. Adjusts volume to 25.
- **Test:** Send `/routine run night_mode`.
- **Expected:** Prompts for Tier 1 approval because it contains `sleep pc`.

### 6.2 Instant Cancellation
- **Test:** During any long routine, send `/stop` or press `Esc` on Desktop.
- **Expected:** Friday halts at the current step immediately, logs the cancellation, and collapses to IDLE.
