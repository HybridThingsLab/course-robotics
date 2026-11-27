@echo off
rem Starts robot control (RTDE_OSC_write) and robot data (RTDE_OSC_read) together on
rem Windows: double-click this file. Stop with Ctrl+C. The robot IP is set in config.json.
rem Run setup.bat once before.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The Python environment is missing: run setup.bat first.
    pause
    exit /b 1
)

.venv\Scripts\python.exe Python\robot.py --driverobot

echo.
pause
