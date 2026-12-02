@echo off
cd /d "%~dp0"
where pythonw >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    start "" pythonw.exe island.py
) else (
    start "" python.exe island.py
)
exit
