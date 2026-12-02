@echo off
title Remove Friday Sentinel from Windows Startup
set "TARGET_VBS=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Start_Friday_Sentinel.vbs"
if exist "%TARGET_VBS%" del /f /q "%TARGET_VBS%"
echo ===================================================
echo [OK] Friday Sentinel removed from Windows Startup.
echo ===================================================
pause
