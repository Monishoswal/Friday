@echo off
title Friday Settings
setlocal EnableDelayedExpansion

:: Navigate to App directory
cd /d "%~dp0..\App"

:: Locate Python executable
set "PYTHON_EXE="
if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\pythonw.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\pythonw.exe"
) else if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\pythonw.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Microsoft\WindowsApps\pythonw.exe"
) else (
    where pythonw.exe >nul 2>&1
    if !errorlevel! equ 0 (
        set "PYTHON_EXE=pythonw.exe"
    ) else (
        set "PYTHON_EXE=python.exe"
    )
)

:: Launch standalone Settings Window
start "" "!PYTHON_EXE!" "settings_window.py"
exit /b 0
