@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    python -m venv .venv
) else (
    py -3 -m venv .venv
)
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
echo Setup complete. Run run.bat.
pause
exit /b 0
:fail
echo Setup failed. Check that Python 3.11-3.13 is installed and pip has Internet access.
pause
exit /b 1
