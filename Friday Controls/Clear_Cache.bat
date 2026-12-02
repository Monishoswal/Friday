@echo off
title Clear Friday Cache & History
setlocal EnableDelayedExpansion

echo ===================================================
echo           Clearing Friday Cache & History...
echo ===================================================

cd /d "%~dp0..\App"

:: Locate Python executable
set "PYTHON_EXE="
if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Microsoft\WindowsApps\PythonSoftwareFoundation.Python.3.13_qbz5n2kfra8p0\python.exe"
) else if exist "%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe" (
    set "PYTHON_EXE=%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe"
) else (
    where python.exe >nul 2>&1
    if !errorlevel! equ 0 (
        set "PYTHON_EXE=python.exe"
    ) else (
        where py.exe >nul 2>&1
        if !errorlevel! equ 0 (
            set "PYTHON_EXE=py.exe"
        )
    )
)

if "!PYTHON_EXE!"=="" (
    echo [ERROR] Python not found.
    pause
    exit /b 1
)

"!PYTHON_EXE!" -c "from cache_manager import cache_manager; res = cache_manager.clear_cache(); print(f'\n[OK] Cache cleared successfully!\n- Space freed: {res[\"mb_freed\"]} MB\n- Files removed: {res[\"files_deleted\"]}\n- Cleaned: Screenshots, voice clips, logs, session context & past orders.')"

echo.
echo ===================================================
echo [OK] Friday cache has been completely cleaned up.
echo All core models, configs, and learned user facts
echo remain 100%% safe and intact.
echo ===================================================
echo.
pause
exit /b 0
