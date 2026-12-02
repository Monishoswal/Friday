@echo off
title Install Friday Sentinel to Windows Startup
cd /d "%~dp0"
set "TARGET_VBS=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Start_Friday_Sentinel.vbs"
powershell -NoProfile -Command "$vbsPath = (Resolve-Path '%~dp0..\App\run_sentinel.vbs').Path; $content = \"Set WshShell = CreateObject(`\"WScript.Shell`\")`r`nWshShell.Run `\"`\"`\"$vbsPath`\"`\"`\", 0, False\"; Set-Content -Path $env:TARGET_VBS -Value $content"

echo ===================================================
echo [OK] Friday Sentinel installed to Windows Startup!
echo.
echo It will now automatically launch silently on boot.
echo Even if you close Friday's desktop UI, Sentinel stays
echo listening on Telegram and lets you summon Friday or
echo launch apps anytime from your phone!
echo ===================================================
echo.
pause
