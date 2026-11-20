@echo off
cd /d "%~dp0"
echo Installing requirements into whichever Python environment is active...
python -c "import sys,struct; print('Executable:',sys.executable);print('Python:',sys.version.split()[0]);print('Bits:',struct.calcsize('P')*8)"
if errorlevel 1 (pause & exit /b 1)
python -m pip install --upgrade pip
if errorlevel 1 (pause & exit /b 1)
python -m pip install -r requirements.txt
if errorlevel 1 (echo Installation failed; check Python version and platform. & pause & exit /b 1)
python -m pip check
pause
