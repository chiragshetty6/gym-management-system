@echo off
setlocal
cd /d "%~dp0"
title Muscle Planet - Gym Management System
if not exist ".venv\Scripts\python.exe" (
    echo Python environment not found. Move run.bat and launch.py into your existing gym_management folder.
    pause
    exit /b 1
)
if not exist "app.py" (
    echo app.py not found. Move run.bat and launch.py into your existing gym_management folder.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" "launch.py"
pause
