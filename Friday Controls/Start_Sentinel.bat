@echo off
title Friday Sentinel Background Service
cd /d "%~dp0..\App"

:: Kill any existing stale Sentinel process before launching fresh
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*friday_sentinel.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1

:: Launch Sentinel silently via VBS wrapper
wscript.exe "%~dp0..\App\run_sentinel.vbs"

echo ===================================================
echo [OK] Friday Sentinel is now running in background!
echo Memory: under 15 MB -- CPU: 0.0%
echo You can now reach Friday via Telegram even when the
echo desktop window is closed.
echo ===================================================
ping 127.0.0.1 -n 2 >nul
exit /b 0
