@echo off
title Stop Friday
echo ===================================================
echo           Stopping Friday Dynamic Island...
echo ===================================================

:: Terminate any Python process running island.py cleanly by command line (leaves Sentinel intact)
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*island.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }" >nul 2>&1

echo.
echo [OK] Friday Dynamic Island has been cleanly stopped.
echo Note: Friday Sentinel remains active in background so you can summon Friday anytime via Telegram.
ping 127.0.0.1 -n 2 >nul
exit /b 0
