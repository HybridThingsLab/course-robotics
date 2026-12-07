@echo off
rem Setup on Windows. start.bat and simulator.bat run it when it is needed (with nopause);
rem to run it yourself, double-click this file.
rem Installs uv if needed, creates the project's Python environment .venv, installs
rem ur-rtde and python-osc, then checks that they can be imported.
rem Safe to run again: steps that are already done are skipped or quick.
setlocal
cd /d "%~dp0"

echo.
echo == 1/3  uv, which manages Python
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul
if errorlevel 1 (
    echo Installing uv from astral.sh ...
    powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
)
where uv >nul 2>nul
if errorlevel 1 (set "MSG=uv could not be installed" & goto fail)
uv --version

echo.
echo == 2/3  Python 3.12 and the robot libraries: ur-rtde, python-osc
rem exactly the versions in uv.lock; --inexact keeps packages you installed yourself
uv sync --locked --inexact --managed-python
if errorlevel 1 (set "MSG=the installation failed" & goto fail)

echo.
echo == 3/3  Check: import the libraries
.venv\Scripts\python.exe -c "import rtde_control, rtde_receive, pythonosc; print('ur-rtde and python-osc are ready')"
if errorlevel 1 (set "MSG=the libraries could not be imported" & goto fail)

echo.
echo Setup complete.
echo Next: set the robot IP in config.json, then double-click start.bat.
echo Simulator: double-click simulator.bat first.
echo In VS Code, open the project folder and pick the interpreter in .venv.
echo.
if not "%~1"=="nopause" pause
exit /b 0

:fail
echo.
echo Setup stopped: %MSG%
echo Details are above.
echo.
if not "%~1"=="nopause" pause
exit /b 1
