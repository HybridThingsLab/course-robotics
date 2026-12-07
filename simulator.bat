@echo off
rem Starts the robot simulator (URSim in Docker) on Windows: double-click this file.
rem Needs Docker Desktop: https://docs.docker.com/desktop/  The first start also
rem installs what is needed.
setlocal
cd /d "%~dp0"

rem The first time, or if the setup didn't finish: install what is needed
if not exist ".venv\Scripts\python.exe" goto setup
.venv\Scripts\python.exe -c "import rtde_control, rtde_receive, pythonosc" >nul 2>nul
if not errorlevel 1 goto run

:setup
call setup.bat nopause
if errorlevel 1 (
    pause
    exit /b 1
)

:run
.venv\Scripts\python.exe Python\simulator.py %*

echo.
pause
