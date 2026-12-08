@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\ready" goto run
set "PY="
py -3 -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY python3 -c "import sys, tkinter; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PY=python3"
if not defined PY goto nopython
echo First start: installing dependencies with %PY%, this takes about a minute...
if exist ".venv" rmdir /s /q ".venv"
%PY% -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto fail
echo Preparing fonts for the first start...
".venv\Scripts\python.exe" -c "import matplotlib.pyplot" || goto fail
echo ok> ".venv\ready"
:run
start "" ".venv\Scripts\pythonw.exe" app.py
echo The app window opens in a few seconds. If it does not, see app_error.log in this folder.
exit /b 0
:nopython
echo.
echo Python 3.11 or newer with Tkinter was not found on this computer.
echo 1. Download Python from https://www.python.org/downloads/
echo 2. In the installer, tick "Add python.exe to PATH" and keep "tcl/tk and IDLE" selected.
echo 3. Close this window and double-click run_windows.bat again.
echo Administrator rights are not needed.
echo.
pause
exit /b 1
:fail
echo.
echo Setup failed. See the messages above.
pause
exit /b 1
