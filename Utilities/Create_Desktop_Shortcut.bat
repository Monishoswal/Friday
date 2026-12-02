@echo off
title Create Friday Desktop Shortcut
cd /d "%~dp0"
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $target = (Resolve-Path '%~dp0..\Friday Controls\Start_Friday.bat').Path; $workdir = (Resolve-Path '%~dp0..\Friday Controls').Path; $s = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Friday.lnk'); $s.TargetPath = $target; $s.WorkingDirectory = $workdir; $s.Description = 'Friday AI Dynamic Island'; $s.Save()"
echo.
echo ===================================================
echo [OK] Friday shortcut created on your Desktop!
echo Points to: Friday Controls\Start_Friday.bat
echo ===================================================
echo.
pause
