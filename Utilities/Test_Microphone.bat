@echo off
title Friday Live Microphone & Hearing Check
setlocal EnableDelayedExpansion

echo ===================================================
echo     Friday Live Microphone ^& Hearing Check
echo ===================================================
echo.
echo Launching interactive mic check...
echo Speak into your microphone and watch the live volume bar!
echo.

cd /d "%~dp0..\App"

set "PYTHON_EXE="
if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe"
) else if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe"
) else (
    set "PYTHON_EXE=python.exe"
)

"!PYTHON_EXE!" test_mic.py --duration 30

echo.
echo Press any key to exit...
pause >nul
