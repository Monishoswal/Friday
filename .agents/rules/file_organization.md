---
trigger: always_on
---

# Friday Project File Organization Rules

Whenever any new file is created, generated, or modified in the Friday project, it MUST be placed directly in its respective categorized folder. 

**STRICT RULE:** Never place loose files directly into the root directory `C:\Users\Monish\Downloads\Friday`. The root directory MUST ALWAYS contain only clean folders.

### Categorization Mapping:
1. **`App/`**:
   - All core Python modules, application logic, and background services (`*.py`).
   - All runtime state, logs, and databases (`*.db`, `*.db-shm`, `*.db-wal`, `audit.log`).
   - All configuration files (`config.json`, `routines.json`, `app_index.json`, `*.jsonl`).
   - Project dependencies and package locks (`requirements.txt`).
   - Internal execution and helper scripts (`run_friday.bat`, `run_friday.vbs`, `run.bat`, `run_ocr_native.ps1`).

2. **`Friday Controls/`**:
   - Dedicated user control launchers (`Start_Friday.bat`, `Stop_Friday.bat`, `Restart_Friday.bat`).

3. **`Documentation/`**:
   - All guides, architectural documentation, manuals, readmes, and milestone reports (`README.md`, `*.md`, `REPORTS/`).

4. **`Utilities/`**:
   - Maintenance tools, setup assistants, audio/microphone checkers, desktop shortcut generators, and startup management batch files (`Setup_Groq.bat`, `Test_Microphone.bat`, `Create_Desktop_Shortcut.bat`, `Install_Startup.bat`, `Remove_Startup.bat`).

5. **`Friday_Inbox/`**:
   - Automated file intake and drop directory for external transfers.

6. **`models/`**:
   - AI model weights, tokenizers, and offline speech model caches.

7. **`tests/`**:
   - Automated pytest suites (`test_*.py`), fixtures (`conftest.py`), and test configuration (`pytest.ini`).
