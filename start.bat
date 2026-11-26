@echo off
rem Starts robot control (RTDE_OSC_write) and robot data (RTDE_OSC_read) together on
rem Windows: double-click this file. Stop with Ctrl+C. Run setup.bat once before.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo The Python environment is missing: run setup.bat first.
    pause
    exit /b 1
)

echo Robot IP address - press Enter for the simulator in Docker, 127.0.0.1.
echo Real robot: burger menu ^> About on the teach pendant.
set "IP="
set /p "IP=IP: "
if "%IP%"=="" set "IP=127.0.0.1"

echo.
echo Starting with robot %IP% - the robot WILL move on OSC commands. Stop with Ctrl+C.
echo OSC: commands to port 10001, feedback on 10000, robot data on 10002.
echo.
.venv\Scripts\python.exe Python\robot.py --driverobot --ip %IP%

echo.
pause
