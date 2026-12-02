@echo off
title Install Friday to Windows Startup
cd /d "%~dp0"
set "TARGET_BAT=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Start_Friday.bat"
powershell -NoProfile -Command "$target = (Resolve-Path '%~dp0..\Friday Controls\Start_Friday.bat').Path; $content = \"@echo off`r`nstart `\"`\" `\"$target`\"`r`nexit\"; Set-Content -Path $env:TARGET_BAT -Value $content"
echo.
echo ===================================================
echo [OK] Friday has been added to Windows Startup!
echo It will now launch automatically when Windows boots.
echo ===================================================
echo.
pause
