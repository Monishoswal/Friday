@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if %ERRORLEVEL% equ 0 (
    start "" pyw -3 island.py
) else (
    start "" python island.py
)
