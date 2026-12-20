@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python checker.py
) else (
    py -3 checker.py
)
if errorlevel 1 pause
