# Phase H — Canonical Findings Register (`AUDIT/08_findings.md`)

```
ID: F-001
Title: Negative/casual phrases trigger destructive or unwanted actions in router
Area: router
Severity: S1 major feature broken or severe lag
Confidence: confirmed
Evidence: Phase D1 corpus (AUDIT/static/d1_router_results.json): "go to hell Friday" -> FRIDAY_SHUTDOWN; "shutdown is a Windows command" -> FRIDAY_SHUTDOWN; "shut down google chrome" -> FRIDAY_SHUTDOWN; "the server went into sleep mode in the story" -> FRIDAY_SLEEP; "maximize your potential" -> WINDOW_STATE (5/40 negative false positives).
Repro: pytest tests/audit/test_phase_c_findings.py::test_f001_go_to_hell_friday_does_not_shutdown
Root cause: Substring/keyword matching in App/assistant_router.py:_route_internal triggers FRIDAY_SHUTDOWN/FRIDAY_SLEEP/WINDOW_STATE without negation, quote, or target-object guards.
User impact: Saying casual or frustrated phrases shuts down Friday, sleeps the PC, or maximizes windows unexpectedly.
Proposed fix: Tighten keyword boundaries, ignore negated/meta-discussion phrases, and route "shut down <app>" to APP_CLOSE in App/assistant_router.py.
Effort: S
Risk of fix: low (covered by tests/audit/corpus_router.yaml)
Telegram-visible: no
```

```
ID: F-002
Title: Legacy music mode unit test fails against fixed-notch design
Area: ui
Severity: S3 polish
Confidence: confirmed
Evidence: 3x pytest runs in Phase C: FAILED tests/test_music_mode.py::TestMusicMode::test_enter_music_mode_state_and_dimensions (AssertionError: 1.0 != 76.0 on spring_w.target).
Repro: python -m pytest tests/test_music_mode.py -q
Root cause: Fixed-notch geometry keeps width constant instead of expanding spring_w.target to 76.0.
User impact: Full test suite reports 1 permanent failure on every run.
Proposed fix: Update tests/test_music_mode.py:77 to assert fixed-notch width behavior.
Effort: S
Risk of fix: low (test-only change)
Telegram-visible: no
```

```
ID: F-003
Title: Hotkey rebind writes mismatched config key hotkey_toggle_visibility
Area: ui
Severity: S2 noticeable annoyance
Confidence: confirmed
Evidence: App/island.py:4753 writes config_data["hotkey_toggle_visibility"] while App/config.py DEFAULT_CONFIG defines "hotkey_toggle".
Repro: pytest tests/audit/test_phase_c_findings.py::test_f003_hotkey_config_key_consistency
Root cause: Key name drift between island.py hotkey rebind and config.py defaults.
User impact: Custom toggle hotkey may not persist cleanly across restarts.
Proposed fix: Use "hotkey_toggle" consistently in App/island.py:4753.
Effort: S
Risk of fix: low
Telegram-visible: no
```

```
ID: F-004
Title: Offline router misses common documented and Hinglish phrasings
Area: router
Severity: S2 noticeable annoyance
Confidence: confirmed
Evidence: Phase D1 254-phrase offline corpus: 165/254 passed (65.0%), documented command recall 71.1% ("Pause the music" -> TALK, "resume" -> TALK, "volume 50 percent" -> TALK, "turn volume up" -> TALK).
Repro: python AUDIT/tools/build_and_run_d1.py
Root cause: App/assistant_router.py:_route_internal lacks concise synonym/regex rules for short media/volume phrases when Groq is offline.
User impact: Offline or Groq-rate-limited voice/text commands fall back to generic chat instead of executing.
Proposed fix: Add deterministic rules for short pause/resume/volume/Hinglish phrasings in App/assistant_router.py.
Effort: M
Risk of fix: low (verified against 254-phrase corpus)
Telegram-visible: no
```

```
ID: F-005
Title: Live idle CPU averages 8.58% (misses <2% target) and RAM reaches 700-975 MB
Area: performance
Severity: S1 major feature broken or severe lag
Confidence: confirmed
Evidence: Phase A/E live PID 17148 (pythonw.exe island.py): 8.58% mean CPU (23.4% 1s burst), 700.8-975.0 MB RSS, 46-47 threads, 1,878-1,884 handles. App/island.py:1044 sets frame_delay=33ms (30 FPS wakeup) even when idle.
Repro: python AUDIT/tools/phase_e_perf.py
Root cause: Constant 30 FPS Tkinter _tick() wakeups during idle plus eager loading of Whisper/Kokoro/phonemizer/OpenCV across 46+ threads.
User impact: High battery drain, fan noise, and heavy RAM pressure on an 8 GB laptop.
Proposed fix: Increase idle settled frame_delay in App/island.py:1044 to 250-500ms (event-driven wake on hover/state change) and lazy-load TTS/STT models.
Effort: M
Risk of fix: low
Telegram-visible: no
```

```
ID: F-006
Title: Live audit log cryptographic hash chain broken at line 189
Area: security
Severity: S0 data loss/security/crash
Confidence: confirmed
Evidence: Phase D9-001: audit_logger.verify_chain() returned False: "Broken chain at line 189: expected prev_hash b2273444..., found 13067fae...".
Repro: python -c "import sys; sys.path.insert(0,'App'); from audit import audit_logger; print(audit_logger.verify_chain())"
Root cause: Concurrent appends or partial write/truncation in App/audit.py without inter-thread/file locking during prev_hash read + write.
User impact: Tamper-evident audit verification fails, undermining forensic trust.
Proposed fix: Serialize read-last-hash + append under a dedicated lock and handle log rotation cleanly in App/audit.py.
Effort: S
Risk of fix: low
Telegram-visible: no
```

```
ID: F-007
Title: Clipboard manager lacks sensitive-pattern filter for passwords, OTPs, and tokens
Area: security
Severity: S1 major feature broken or severe lag
Confidence: confirmed
Evidence: Phase D8-002: clipboard_manager has no _is_sensitive / is_sensitive filter; App/config.py keeps 20 items for 7 days.
Repro: python AUDIT/tools/phase_d_suite.py (D8-002)
Root cause: App/clipboard_manager.py stores copied text without checking for API keys, JWTs, passwords, or card/OTP patterns.
User impact: Sensitive credentials copied on PC persist in plain JSON history on disk.
Proposed fix: Add regex-based sensitive-text exclusion in App/clipboard_manager.py before persisting entries.
Effort: S
Risk of fix: low
Telegram-visible: no
```

```
ID: F-008
Title: Subprocess shell=True and os.system calls flagged by Bandit HIGH
Area: security
Severity: S1 major feature broken or severe lag
Confidence: confirmed
Evidence: Phase B Bandit scan (AUDIT/static/bandit.txt): B602 shell=True at App/mirror_assistant.py:73, App/setup_telegram.py:68, App/telegram_bridge.py:905; B605 os.system at App/spotify_controller.py:147,184.
Repro: .\.venv_audit\Scripts\bandit.exe -r App
Root cause: Legacy shell command strings passed to subprocess/os.system instead of argument lists.
User impact: Potential command-injection risk if untrusted strings reach those call sites.
Proposed fix: Convert non-Telegram calls (mirror_assistant.py, setup_telegram.py, spotify_controller.py) to shell=False list args; leave telegram_bridge.py untouched unless approved.
Effort: S
Risk of fix: low
Telegram-visible: no (except telegram_bridge.py:905 which is yes)
```

```
ID: F-009
Title: speech.py uses cloud recognize_google and per-listen ambient calibration
Area: voice
Severity: S1 major feature broken or severe lag
Confidence: confirmed
Evidence: Phase D2-001 (App/speech.py): recognize_google=True, adjust_for_ambient_noise=True.
Repro: Inspect App/speech.py for recognize_google and adjust_for_ambient_noise.
Root cause: SpeechRecognition fallback calibrates noise on every listen (clipping initial syllables) and requires internet for recognize_google.
User impact: First words after wake word are clipped and voice fails offline when speech.py path is used.
Proposed fix: Prefer local stt_engine.py (faster-whisper) with rolling pre-buffer instead of per-turn adjust_for_ambient_noise.
Effort: M
Risk of fix: medium
Telegram-visible: no
```

```
ID: F-010
Title: Extreme cyclomatic complexity and 405 silent except-pass blocks hinder reliability
Area: performance
Severity: S2 noticeable annoyance
Confidence: confirmed
Evidence: Phase B radon/AST (AUDIT/01_static_findings.md): CommandDispatcher.dispatch_remote_command CC=446, AssistantRouter._route_internal CC=374, AntigravityIsland._render CC=344; 26 functions >150 lines; 405 silent except:pass blocks.
Repro: .\.venv_audit\Scripts\radon.exe cc -s -a App -n D
Root cause: Monolithic command/routing/render functions accumulated features without modular helpers, and errors are swallowed silently.
User impact: Hard-to-debug silent failures and higher regression risk on edits.
Proposed fix: Incrementally extract helper functions and log caught exceptions in critical paths.
Effort: L
Risk of fix: medium
Telegram-visible: no
```

```
ID: F-011
Title: Duplicate 310.45 MB fp32 Kokoro model stored alongside 88.08 MB int8 model
Area: packaging
Severity: S2 noticeable annoyance
Confidence: confirmed
Evidence: Phase A baseline (AUDIT/baseline.md): models/kokoro/kokoro-v1.0.onnx (310.45 MB) and models/kokoro/kokoro-v1.0.int8.onnx (88.08 MB) both present.
Repro: Inspect models/kokoro/ directory sizes.
Root cause: Both fp32 and int8 ONNX weights remain in models/kokoro/.
User impact: Wastes 310 MB of disk space on laptop and bloats offline bundles if included.
Proposed fix: Verify tts_engine.py uses int8 only and remove unused fp32 model from distribution.
Effort: S
Risk of fix: low
Telegram-visible: no
```
