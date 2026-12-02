@echo off
title Remove Friday from Windows Startup
cd /d "%~dp0"
set "TARGET_BAT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Start_Friday.bat"
if exist "%TARGET_BAT%" del /f /q "%TARGET_BAT%" >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "AntigravityIsland" /f >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v "Friday" /f >nul 2>&1
echo.
echo ===================================================
echo [OK] Friday has been removed from Windows Startup.
echo ===================================================
echo.
pause
