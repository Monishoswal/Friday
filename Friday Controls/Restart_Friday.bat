@echo off
title Restart Friday
echo ===================================================
echo              Restarting Friday...
echo ===================================================
call "%~dp0Stop_Friday.bat"
ping 127.0.0.1 -n 2 >nul
call "%~dp0Start_Friday.bat"
exit /b 0
