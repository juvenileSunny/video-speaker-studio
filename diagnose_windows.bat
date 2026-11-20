@echo off
setlocal
cd /d "%~dp0"
echo ===== Windows Python versions =====
py -0p
 echo.
echo ===== Project environment =====
if not exist ".venv\Scripts\python.exe" (
  echo No .venv Python found. Run setup_windows.bat first.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -c "import sys,struct,platform;print('Executable:',sys.executable);print('Version:',sys.version);print('Bitness:',struct.calcsize('P')*8);print('Machine:',platform.machine())"
echo.
echo ===== pip version =====
.venv\Scripts\python.exe -m pip --version
echo.
echo ===== ONNX Runtime package availability on official PyPI =====
.venv\Scripts\python.exe -m pip index versions onnxruntime --index-url https://pypi.org/simple
echo.
echo Send this output (and any installation errors) if you need help.
pause
