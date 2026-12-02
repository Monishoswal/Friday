@echo off
title Friday Groq AI Setup
setlocal EnableDelayedExpansion

echo ===================================================
echo             Friday Groq Cloud AI Setup
echo ===================================================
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

"!PYTHON_EXE!" setup_groq.py

echo.
pause
