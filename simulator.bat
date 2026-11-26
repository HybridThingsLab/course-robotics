@echo off
rem Starts the robot simulator (URSim in Docker) on Windows: double-click this file.
rem Needs Docker Desktop: https://docs.docker.com/desktop/  Run setup.bat once before.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The Python environment is missing: run setup.bat first.
    pause
    exit /b 1
)

.venv\Scripts\python.exe Python\simulator.py %*

echo.
pause
