# Phase F — Reliability & Chaos Tests (`AUDIT/05_reliability.md`)

| Fault Scenario | Result | Observed Behavior & Recovery |
|---|---|---|
| 1. Groq DNS / No Internet | **PASS** | Returns None without crash |
| 2. Groq 500 / Invalid JSON | **PASS** | 500->None, bad_json->None |
| 3. Telegram API Down | **PASS** | send_message returned None cleanly (no crash) |
| 4. Microphone Missing | **PASS** | Handled missing mic without raising |
| 5. TTS / Kokoro Missing | **PASS** | Gracefully handled missing/unloaded Kokoro model |
| 6. STT / Whisper Corrupt/Missing | **PASS** | Returned '' without crash |
| 7. Config Missing / Corrupt JSON | **PASS** | Fallback dict keys=57 |
| 8. Cache Permission Denied | **PASS** | Survived PermissionError: {'success': True, 'files_deleted': 4, 'bytes_freed': 16113, 'mb_freed': 0.02, 'c |
| 9. WMI Failure (Battery) | **PASS** | Returned ['available', 'percent', 'plugged', 'status_text', 'secsleft', 'time_left_str', 'is_low', 'is_critical', 'is_full', 'progress_bar', 'summary', 'protection_enabled', 'protection_threshold', 'is_protected'] |
| 10. COM Error (CoreAudio) | **PASS** | Returned False safely |
| 11. Win32 ShowWindow Error | **PASS** | ok=False, msg=No active window found to minimize, Sir. |
| 12. Island _render / run_on_ui Guard | **PASS** | _tick wraps _render in try/except=True, run_on_ui=True |

## Not Tested in Automated Chaos Harness
- **Windows Defender / Antivirus script block**, **2s slow-network live audio race**, and **live thread-crash recovery** during active GUI session (`NOT TESTED` safely without destabilizing owner's live session).