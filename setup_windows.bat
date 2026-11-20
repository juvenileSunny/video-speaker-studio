@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ==============================================
echo Video Speaker Studio - Windows installer
 echo ==============================================
echo.
where py >nul 2>&1
if errorlevel 1 (
  echo ERROR: Windows Python launcher not found.
  echo Install 64-bit Python 3.11 from https://www.python.org/downloads/
  pause
  exit /b 1
)
py -3.11 --version >nul 2>&1
if errorlevel 1 (
  echo ERROR: Python 3.11 is not installed.
  echo Install 64-bit Python 3.11 from https://www.python.org/downloads/
  echo Your other Python versions can remain installed.
  pause
  exit /b 1
)
py -3.11 -c "import struct,sys; print('Selected Python:',sys.version.split()[0]); print('Architecture:',struct.calcsize('P')*8,'bit'); sys.exit(0 if struct.calcsize('P')*8 == 64 else 1)"
if errorlevel 1 (
  echo ERROR: Python 3.11 is 32-bit. Install the 64-bit x86-64 version.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  if exist ".venv" (
    echo ERROR: .venv exists but is incomplete. Rename .venv to .venv_old and retry.
    pause
    exit /b 1
  )
  echo Creating dedicated Python 3.11 virtual environment...
  py -3.11 -m venv .venv
  if errorlevel 1 (pause & exit /b 1)
)
.venv\Scripts\python.exe -c "import sys,struct;print('Environment Python:',sys.version.split()[0]);print('Environment architecture:',struct.calcsize('P')*8,'bit');sys.exit(0 if sys.version_info[:2]==(3,11) and struct.calcsize('P')*8==64 else 1)"
if errorlevel 1 (
  echo ERROR: Existing .venv is not 64-bit Python 3.11.
  echo Rename the .venv folder to .venv_old, then run setup_windows.bat again.
  echo Your other Python installations do NOT need to be uninstalled.
  pause
  exit /b 1
)
set "PIP_INDEX_URL=https://pypi.org/simple"
echo.
echo Updating pip using official PyPI...
.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 (echo ERROR: pip update failed. & pause & exit /b 1)
echo.
echo Installing compatible ONNX Runtime wheel first...
.venv\Scripts\python.exe -m pip install --only-binary=:all: "onnxruntime>=1.14,<2"
if errorlevel 1 (
  echo.
  echo ERROR: Could not install ONNX Runtime for 64-bit Python 3.11.
  echo Check internet access, pip configuration, and antivirus/firewall restrictions.
  echo Run diagnose_windows.bat for environment information.
  pause
  exit /b 1
)
echo.
echo Installing the app and AI dependencies...
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo ERROR: Dependency installation failed.
  echo Run diagnose_windows.bat and copy the full output if help is needed.
  pause
  exit /b 1
)
echo.
echo Checking installed packages...
.venv\Scripts\python.exe -m pip check
if errorlevel 1 (echo WARNING: Dependency warnings detected. & pause & exit /b 1)
echo.
echo Setup complete. Double-click run_windows.bat next.
pause
