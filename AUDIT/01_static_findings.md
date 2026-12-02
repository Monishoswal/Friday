# Phase B — Static Analysis Findings (`AUDIT/01_static_findings.md`)

Raw tool outputs saved in `AUDIT/static/` (`compileall.txt`, `ruff.txt`, `bandit.txt`, `radon_cc.txt`, `vulture.txt`, `pip_audit.txt`, `ast_scan.json`).
Audit tools installed in `.venv_audit`: `vulture`, `ruff`, `bandit`, `pip-audit`, `radon`.

## 1. Syntax & Bytecode (`python -m compileall App`)
- **Result:** 0 syntax errors across all 73 modules in `App/`.

## 2. Ruff Summary (`ruff check App`)
- **Total diagnostic lines:** 2296
- **Top rule codes:** `BLE001` (732), `S110` (395), `UP045` (292), `UP006` (278), `UP035` (127), `I001` (111), `F401` (90), `SIM102` (44), `F841` (43), `RUF059` (31), `C408` (29), `F541` (17)

## 3. Bandit Security Scan (`bandit -r App`)
- **Total findings:** 517
- **By severity:** Low: 493, Medium: 18, High: 6

| Issue | Severity/Confidence | Location |
|---|---|---|
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\actions.py:34:8` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_awareness.py:112:12` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_awareness.py:161:16` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_awareness.py:178:20` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_brain.py:96:8` |
| `B606:start_process_with_no_shell` Starting a process without a shell. | Low/Medium | `App\app_brain.py:178:16` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_brain.py:183:12` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_brain.py:252:12` |
| `B404:blacklist` Consider possible security implications associated with the subprocess module. | Low/High | `App\app_launcher.py:5:0` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:238:12` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:243:8` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:267:12` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:299:4` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:305:4` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:336:16` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:365:8` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:375:4` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:429:12` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:448:24` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:450:12` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:514:12` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:556:28` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:568:20` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:570:8` |
| `B110:try_except_pass` Try, Except, Pass detected. | Low/High | `App\app_launcher.py:577:8` |

## 4. `pip-audit` (Vulnerable Dependencies)
```
.\.venv_audit\Scripts\pip-audit.exe : ERROR:pip_audit._virtual_env:internal pip failure: ERROR: Cannot install -r
AUDIT\static\app_freeze.txt (line 43), -r AUDIT\static\app_freeze.txt (line 55) and starlette==0.41.3 because these
package versions have conflicting dependencies.
At line:8 char:1
+ .\.venv_audit\Scripts\pip-audit.exe -r AUDIT/static/app_freeze.txt >  ...
+ ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
+ CategoryInfo          : NotSpecified: (ERROR:pip_audit...g dependencies.:String) [], RemoteException
+ FullyQualifiedErrorId : NativeCommandError
ERROR: ResolutionImpossible: for help visit
https://pip.pypa.io/en/latest/topics/dependency-resolution/#dealing-with-dependency-conflicts
ERROR:pip_audit._cli:Failed to install packages:
['C:\\Users\\Monish\\AppData\\Local\\Temp\\tmpujqc5vsi\\Scripts\\python.exe', '-m', 'pip', 'install', '--no-input',
'--keyring-provider=subprocess', '--dry-run', '--report',
'C:\\Users\\Monish\\AppData\\Local\\Temp\\tmph8o9nwrt\\tmp8eyxl9jw', '-r', 'AUDIT\\static\\app_freeze.txt']
```

## 5. Complexity Hotspots (`radon cc -s -a App -n D`, Rank D/E/F)
- **Functions above Rank C (CC > 20):** 53

| Block | Complexity |
|---|---|
| `M 147:4 ApprovalManager.handle_callback - D (25)` | > 20 |
| `M 418:4 AppLauncher.refresh_index - F (51)` | > 20 |
| `M 597:4 AppLauncher.find_app - F (44)` | > 20 |
| `M 765:4 AppLauncher.close_app - E (33)` | > 20 |
| `M 688:4 AppLauncher.launch - D (26)` | > 20 |
| `M 283:4 AssistantRouter._route_internal - F (374)` | > 20 |
| `C 34:0 AssistantRouter - F (90)` | > 20 |
| `M 157:4 AssistantRouter.get_short_label - F (59)` | > 20 |
| `M 256:4 BatteryService._sentinel_worker - E (32)` | > 20 |
| `M 125:4 BatteryService.get_battery_status - D (25)` | > 20 |
| `M 263:4 CacheManager.clear_cache - F (51)` | > 20 |
| `M 53:4 ConversationEngine.classify_and_respond - E (38)` | > 20 |
| `M 240:4 ConversationMemory.process_memory_query - E (37)` | > 20 |
| `M 60:4 CommandDispatcher.dispatch_remote_command - F (446)` | > 20 |
| `C 36:0 CommandDispatcher - F (50)` | > 20 |
| `M 1930:4 CommandDispatcher._resolve_action_name - D (22)` | > 20 |
| `M 511:4 FileFinder.search_files - E (31)` | > 20 |
| `M 138:4 FileTransferManager.request_get_file - D (26)` | > 20 |
| `M 330:4 FileTransferManager.find_matching_file - D (25)` | > 20 |
| `M 413:4 FileTransferManager.send_file_to_telegram - D (21)` | > 20 |
| `M 244:4 FridaySentinel.handle_command - E (35)` | > 20 |
| `M 32:4 HistoryViewer.get_history - D (25)` | > 20 |
| `M 1538:4 AntigravityIsland._render - F (344)` | > 20 |
| `M 2718:4 AntigravityIsland._on_canvas_click - F (145)` | > 20 |
| `M 3395:4 AntigravityIsland._execute_plan - F (137)` | > 20 |
| `M 1302:4 AntigravityIsland._update_mode_targets_apple - F (70)` | > 20 |
| `M 870:4 AntigravityIsland._tick - F (68)` | > 20 |
| `M 1419:4 AntigravityIsland._update_mode_targets - F (42)` | > 20 |
| `M 5021:4 AntigravityIsland._handle_event - E (39)` | > 20 |
| `M 412:4 AntigravityIsland.__init__ - D (26)` | > 20 |

## 6. Functions Longer Than 150 Lines (AST Scan) + Safe-Split Suggestions
- **Count:** 26

| File | Function | Lines | Span | Safe-Split Suggestion |
|---|---|---:|---|---|
| `App/assistant_router.py` | `_route_internal` | 1914 | L283-L2196 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/dispatcher.py` | `dispatch_remote_command` | 1869 | L60-L1928 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/telegram_extensions.py` | `attach_recent_commands_to_telegram` | 1269 | L958-L2226 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island.py` | `_render` | 1079 | L1538-L2616 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island.py` | `_execute_plan` | 800 | L3395-L4194 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/telegram_extensions.py` | `extended_execute_plan_direct` | 725 | L1051-L1775 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/conversation_engine.py` | `classify_and_respond` | 449 | L53-L501 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island.py` | `__init__` | 406 | L412-L817 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island.py` | `_on_canvas_click` | 351 | L2718-L3068 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/telegram_bridge.py` | `_execute_plan_direct` | 297 | L737-L1033 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/telegram_extensions.py` | `send_live_virtual_screen` | 297 | L219-L515 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/telegram_extensions.py` | `handle_extension_callback` | 282 | L674-L955 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/telegram_extensions.py` | `extended_handle_callback_query` | 275 | L1782-L2056 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/location_service.py` | `attach_to_telegram_bridge` | 257 | L358-L614 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island_apple.py` | `_render_state_content` | 249 | L662-L910 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/conversation_memory.py` | `process_memory_query` | 238 | L240-L477 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island_style.py` | `draw_apple_state_content` | 218 | L590-L807 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/cache_manager.py` | `clear_cache` | 203 | L263-L465 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/friday_sentinel.py` | `handle_command` | 190 | L244-L433 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island.py` | `_tick` | 178 | L870-L1047 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/tts_engine.py` | `speak_async` | 164 | L140-L303 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/app_launcher.py` | `refresh_index` | 161 | L418-L578 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/settings_window.py` | `_build_layout` | 155 | L501-L655 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/bridge.py` | `send_prompt_silently_cdp` | 153 | L88-L240 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/island_style.py` | `get_eye_params` | 153 | L341-L493 | Extract cohesive sub-handlers by command/stage into private helper methods |
| `App/watcher.py` | `_process_entry` | 152 | L139-L290 | Extract cohesive sub-handlers by command/stage into private helper methods |

## 7. Manual / AST Pattern Findings
- **Bare `except:`:** 0
- **Silent `except ...: pass`:** 405 (hides errors across modules)
- **`eval`/`exec`:** 0
- **`requests` calls without `timeout=`:** 0
- **`shell=True` or `os.system`:** 8
  - `App/bridge.py:66: subprocess.check_output(..., shell=True)`
  - `App/mirror_assistant.py:73: subprocess.Popen(..., shell=True)`
  - `App/setup_telegram.py:66: subprocess.run(..., shell=True)`
  - `App/setup_telegram.py:68: subprocess.Popen(..., shell=True)`
  - `App/spotify_controller.py:147: os.system()`
  - `App/spotify_controller.py:184: os.system()`
  - `App/telegram_bridge.py:905: subprocess.Popen(..., shell=True)`
  - `App/test_mic.py:21: os.system()`
- **`time.sleep` in `App/island.py`:** 2
  - `App/island.py:3662: time.sleep(0.7)`
  - `App/island.py:4204: time.sleep(0.12)`
- **Hardcoded `C:\Users\Monish` paths in `App/`:** 0
- **`TODO`/`FIXME`/`HACK` comments:** 0

## 8. Dead Code (`vulture App --min-confidence 80`)
- **Items flagged:** 20 (verify before deleting; see `AUDIT/static/vulture.txt`).