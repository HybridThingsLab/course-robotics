@echo off
rem One-time setup on Windows: double-click this file, or run setup.bat in a terminal.
rem Installs uv if needed, creates the project's Python environment .venv, installs
rem ur-rtde and python-osc, then checks that they can be imported.
rem Safe to run again: steps that are already done are skipped or quick.
setlocal
cd /d "%~dp0"

echo.
echo == 1/4  uv, which manages Python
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
echo == 2/4  Python environment .venv
if exist ".venv\Scripts\python.exe" (
    echo Already there - keeping it. To start fresh, delete the .venv folder and run this again.
) else (
    uv venv --python 3.12 --managed-python
    if errorlevel 1 (set "MSG=the environment could not be created" & goto fail)
)

echo.
echo == 3/4  Robot libraries: ur-rtde and python-osc
uv pip install --python .venv\Scripts\python.exe -r pyproject.toml
if errorlevel 1 (set "MSG=the installation failed" & goto fail)

echo.
echo == 4/4  Check: import the libraries
.venv\Scripts\python.exe -c "import rtde_control, rtde_receive, pythonosc; print('ur-rtde and python-osc are ready')"
if errorlevel 1 (set "MSG=the libraries could not be imported" & goto fail)

echo.
echo Setup complete.
echo Start the scripts in a terminal in the project folder:
echo   .venv\Scripts\activate.bat
echo   cd Python\RTDE_OSC_write\src
echo   python main.py --driverobot --docker
echo In VS Code, open the project folder and pick the interpreter in .venv.
echo.
pause
exit /b 0

:fail
echo.
echo Setup stopped: %MSG%
echo Details are above.
echo.
pause
exit /b 1
