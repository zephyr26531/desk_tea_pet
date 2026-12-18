@echo off
rem Desk Tea Pet launcher. Keep this file ASCII-only: cmd mis-parses UTF-8 batch files.
setlocal
cd /d "%~dp0"

rem ---- 1. Find Python 3.10+
set "PYEXE="
py -3 -c "import sys" >nul 2>nul && set "PYEXE=py -3"
if not defined PYEXE python -c "import sys" >nul 2>nul && set "PYEXE=python"
if not defined PYEXE goto :nopython

rem ---- 2. First run: create a virtual env and install dependencies
if not exist ".venv\Scripts\python.exe" (
    echo [First run] Creating the environment...
    %PYEXE% -m venv .venv
    if errorlevel 1 goto :fail
)
if not exist ".venv\deps_ok.flag" (
    echo [First run] Installing PySide6, about 100 MB, please wait...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo Default index failed, retrying with a China mirror...
        ".venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
        if errorlevel 1 goto :fail
    )
    echo ok> ".venv\deps_ok.flag"
)

if /i "%~1"=="--setup-only" (
    echo Setup finished.
    exit /b 0
)

rem ---- 3. Launch (pythonw opens no console window)
start "" ".venv\Scripts\pythonw.exe" tea_pet.py
exit /b 0

:nopython
echo Python was not found.
echo Please install Python 3.10 or newer from https://www.python.org/downloads/
echo and tick "Add python.exe to PATH" in the installer, then double-click this file again.
pause
exit /b 1

:fail
echo.
echo Setup failed. Check your network and try again.
pause
exit /b 1
