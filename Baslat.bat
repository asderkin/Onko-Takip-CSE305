@echo off
cd /d "%~dp0"
py -3 --version >nul 2>&1 && goto launcher
set "ONKO_PYTHON=%LocalAppData%\Python\bin\python.exe"
if exist "%ONKO_PYTHON%" goto managed
set "ONKO_PYTHON=%UserProfile%\AppData\Local\Python\bin\python.exe"
if exist "%ONKO_PYTHON%" goto managed
python --version >nul 2>&1 && goto pathpython
echo Python 3.10 or newer is required. See README.md.
pause
exit /b 1

:launcher
py -3 app.py --open %*
goto result
:managed
"%ONKO_PYTHON%" app.py --open %*
goto result
:pathpython
python app.py --open %*
:result
if errorlevel 1 pause
