@echo off
rem Starts everything on Windows: the simulator (if "simulation" is "yes" in config.json),
rem robot control (RTDE_OSC_write) and robot data (RTDE_OSC_read). To start, double-click this file. Stop with Ctrl+C. The settings are in config.json.
rem The first start also installs what is needed.
setlocal
cd /d "%~dp0"

rem The first time, or if the setup didn't finish: install what is needed
if not exist ".venv\Scripts\python.exe" goto setup
.venv\Scripts\python.exe -c "import rtde_control, rtde_receive, pythonosc" >nul 2>nul
if not errorlevel 1 goto run

:setup
call Python\setup.bat nopause
if errorlevel 1 (
    pause
    exit /b 1
)

:run
.venv\Scripts\python.exe Python\robot.py --driverobot %*

echo.
pause
