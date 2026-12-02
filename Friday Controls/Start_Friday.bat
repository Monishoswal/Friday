@echo off
title Friday Dynamic Island Launcher
setlocal EnableDelayedExpansion

echo ===================================================
echo           Starting Friday Dynamic Island...
echo ===================================================

:: Navigate to App directory
cd /d "%~dp0..\App"

:: Cleanly close any stale or background Friday processes before starting (target island.py specifically)
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*island.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1
ping 127.0.0.1 -n 2 >nul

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

:: Launch Friday detached in background
start "" "!PYTHON_EXE!" "island.py"

:: Ensure Friday Sentinel background daemon is also active (single-instance protected)
if exist "%~dp0..\App\run_sentinel.vbs" (
    start "" wscript.exe "%~dp0..\App\run_sentinel.vbs"
)

echo.
echo [OK] Friday has been launched successfully!
echo You can find Friday at the top-center camera notch on your screen.
ping 127.0.0.1 -n 2 >nul
exit /b 0
