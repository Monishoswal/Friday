# Phase C — Existing Tests & Coverage (`AUDIT/02_test_results.md`)

## 1. Full Suite Execution (3 Runs)
| Run | Passed | Failed | Skipped | Duration | Flaky Changes |
|---|---:|---:|---:|---:|---|
| Run 1 | 453 | 1 | 0 | 101.82 s | Baseline |
| Run 2 | 453 | 1 | 0 | 39.07 s | None |
| Run 3 | 453 | 1 | 0 | 36.97 s | None |

- **Consistent Failure:** `tests/test_music_mode.py::TestMusicMode::test_enter_music_mode_state_and_dimensions` (`AssertionError: 1.0 != 76.0` on `spring_w.target` — legacy test expects old expandable music pill width instead of fixed notch size).
- **Flaky Tests:** `0` across 3 runs.

## 2. Code Coverage (`pytest --cov=App --cov-report=term-missing`)
- **Total:** `23,420` statements, `12,499` missed, **`47%` coverage** (raw report in `AUDIT/static/pytest_cov.txt`; `pytest-cov` installed into `.venv_audit`).
- **Critical Modules Below 60% Coverage:**
  - `App/actions.py` (`0%`, 30 stmts)
  - `App/work_status.py` (`0%`, 123 stmts)
  - `App/watcher.py` (`11%`, 204 stmts)
  - `App/web_assistant.py` (`12%`, 173 stmts)
  - `App/bridge.py` (`16%`, 182 stmts)
  - `App/system_power.py` (`18%`, 51 stmts)
  - `App/startup.py` (`25%`, 114 stmts)
  - `App/telegram_bridge.py` (`26%`, 736 stmts)
  - `App/voice_cloner.py` (`29%`, 398 stmts)
  - `App/setup_wizard.py` (`30%`, 212 stmts)
  - `App/window_automator.py` (`31%`, 385 stmts)
  - `App/settings_window.py` (`33%`, 1,183 stmts)
  - `App/speech.py` (`33%`, 368 stmts)
  - `App/stt_engine.py` (`34%`, 146 stmts)
  - `App/telegram_extensions.py` (`34%`, 1,391 stmts)
  - `App/tts_engine.py` (`44%`, 240 stmts)
  - `App/wake_word.py` (`50%`, 121 stmts)
  - `App/clipboard_manager.py` (`52%`, 330 stmts)
  - `App/clipboard_sync.py` (`54%`, 161 stmts)
  - `App/dispatcher.py` (`54%`, 1,614 stmts)
  - `App/app_brain.py` (`57%`, 188 stmts)

## 3. Test Quality Audit (`AUDIT/static/test_quality.json`)
- **Total:** `53` test files, `454` test functions.
- **No-Assert Tests (`3`):**
  - `tests/test_apple_ui_milestones.py:305` (`test_04_each_state_draws_without_exception`)
  - `tests/test_battery_charge_protection.py:91` (`test_sentinel_triggers_at_95_when_active`)
  - `tests/test_zero_interference.py:137` (`test_sound_fx_zero_chimes`)
- **Mock-Heavy Files:** `41` of `53` test files rely on `MagicMock`/`Mock`/`patch`/`monkeypatch`.
- **Real Path / Network References:** `1` line flagged across `tests/`.

## 4. New Audit Regression Tests (`tests/audit/test_phase_c_findings.py`)
- `test_f001_go_to_hell_friday_does_not_shutdown` — `xfail(strict=True)` (confirmed: `"go to hell Friday"` routes to `FRIDAY_SHUTDOWN`)
- `test_f003_hotkey_config_key_consistency` — `xfail(strict=True)` (confirmed: `island.py` writes `hotkey_toggle_visibility`, `config.py` uses `hotkey_toggle`)
- Run result: `2 xfailed in 0.93s`.
