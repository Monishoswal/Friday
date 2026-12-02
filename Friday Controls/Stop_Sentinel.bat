@echo off
title Stop Friday Sentinel
echo Stopping Friday Sentinel background daemon...
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*friday_sentinel.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"
echo [OK] Friday Sentinel stopped.
ping 127.0.0.1 -n 2 >nul
exit /b 0
