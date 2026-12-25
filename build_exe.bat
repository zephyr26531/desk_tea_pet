@echo off
rem Build a single-file DeskTeaPet.exe (no Python, no dependencies needed on the user's PC).
rem Output: dist\DeskTeaPet.exe   Keep this file ASCII-only.
setlocal
cd /d "%~dp0"

set "PYEXE="
py -3 -c "import sys" >nul 2>nul && set "PYEXE=py -3"
if not defined PYEXE python -c "import sys" >nul 2>nul && set "PYEXE=python"
if not defined PYEXE (
    echo Python 3.10+ is required to BUILD the exe. Users do not need it.
    pause
    exit /b 1
)

if not exist ".venv-build\Scripts\python.exe" (
    echo [1/4] Creating build environment...
    %PYEXE% -m venv .venv-build
    if errorlevel 1 goto :fail
)
echo [2/4] Installing build dependencies...
".venv-build\Scripts\python.exe" -m pip install -q -r requirements.txt pyinstaller
if errorlevel 1 (
    ".venv-build\Scripts\python.exe" -m pip install -q -r requirements.txt pyinstaller -i https://pypi.tuna.tsinghua.edu.cn/simple
    if errorlevel 1 goto :fail
)

echo [3/4] Generating icon...
".venv-build\Scripts\python.exe" tools_make_icon.py
if errorlevel 1 goto :fail

echo [4/4] Building exe, this takes a few minutes...
".venv-build\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --name DeskTeaPet --icon icon.ico ^
    --exclude-module tkinter --exclude-module unittest --exclude-module pydoc ^
    tea_pet.py
if errorlevel 1 goto :fail

echo.
echo Done: %~dp0dist\DeskTeaPet.exe
echo Give that single file to users. No source code, no installation.
pause
exit /b 0

:fail
echo.
echo Build failed, see the messages above.
pause
exit /b 1
