@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where python >nul 2>&1
  if errorlevel 1 (
    echo Install Python 3.12 or 3.13 with Add Python to PATH enabled.
    pause
    exit /b 1
  )
  python -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\pilot-ready" (
  ".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt
  if errorlevel 1 goto failed
  echo installed> ".venv\pilot-ready"
)
".venv\Scripts\python.exe" scripts\local.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo CareerPilot could not start. Check the output above and README.md.
pause
exit /b 1
