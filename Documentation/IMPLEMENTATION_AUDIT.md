# Implementation Audit (M0)

## 1. Entry Points
- `island.py`: Primary production entry point (`AntigravityIsland` Tkinter Dynamic Island application with IPC socket mutex port 49152).
- `aura_demo.py`: Standalone CLI / Tkinter demo to cycle and inspect visual aura states.
- `aura_island.py` & `aura_island_ui.py`: Standalone prototype scripts for aura squircle physics.
- `setup_models.py`: Helper script to download local offline models (faster-whisper, openWakeWord).
- `setup_telegram.py`: Interactive CLI configuration utility for Telegram bot tokens.
- `startup.py`: Registry integration script for Windows startup (`HKCU\Software\Microsoft\Windows\CurrentVersion\Run`).

## 2. Background Threads & Polling Loops
- `watcher.py` (`TranscriptWatcher`): Dedicated thread polling `transcript.jsonl` every 0.3s.
- `speech.py` (`SpeechRecognizer`): Audio stream thread running `_run_active_hearing_loop` via PyAudio / speech_recognition.
- `clipboard_manager.py` (`ClipboardManager`): Worker thread polling Windows clipboard text every 0.5s.
- `clipboard_sync.py`: Network/remote clipboard synchronization loop.
- `telegram_bridge.py` (`TelegramBridge`): Bot long-polling daemon thread communicating with Telegram Bot API.
- `game_detector.py`: Background thread evaluating foreground window titles / fullscreen status.
- `wake_word.py` (`WakeWordDetector`): Audio stream capture thread running openWakeWord model.
- `tts_engine.py` (`TTSEngine`): Background `_worker` queue thread processing pyttsx3 audio synthesis.
- `island.py`: Tkinter 60 FPS animation/physics loop (`self.after(16, self._tick)`).
- `timer.py`: Precision focus timer countdown thread.
- `routines.py`: Scheduled routines daemon thread polling system time every 30s.

## 3. Screenshot & OCR Call Sites
- **Screenshots**:
  - `screen.py:8` (`take_screenshot()` using `ImageGrab.grab()`, saving `screen_<timestamp>.png` and `screen_latest.png`).
  - `inspector.py:52` (`capture_target_window()` using `ImageGrab.grab(bbox=...)`, saving `target_window.png`).
  - `telegram_bridge.py:591` (invokes `take_screenshot()` for Telegram `/screen` command).
  - `routines.py:376` (invokes `take_screenshot()` during scheduled screenshot routines).
- **OCR**:
  - `ocr.py:62` (`extract_text_from_image(image_path)` via PowerShell Windows.Media.Ocr).
  - `island.py:2162` (`extract_text_from_image(img_path)`).
  - `island.py:2169-2170` (attempted import of missing class `ScreenSnipper` from `ocr.py`).

## 4. Duplicate / Overlapping Files
- `aura_island.py` vs `aura_island_ui.py`: **100% byte-for-byte identical duplicates**
  - SHA-256: `0b190cf5d56619efe3e47bda994ac8ca01eb0225ab1852550d06095206d422f2`
  - Size: 13,716 bytes (368 lines each).
  - Both are unimported by `island.py` (physics logic was directly ported into `mascot.py` and `island.py`). Recommend retiring or consolidating one in a future milestone.
