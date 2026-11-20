@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo First run setup_windows.bat.
  pause
  exit /b 1
)
echo Starting Video Speaker Studio...
start "" "http://127.0.0.1:5050"
.venv\Scripts\python.exe app.py
pause
