@echo off
setlocal
cd /d "%~dp0"
if not exist compose.public.yaml (
  echo Extract the entire ZIP before running this file.
  pause
  exit /b 1
)
docker compose -f compose.public.yaml pull
if errorlevel 1 goto fail
docker compose -f compose.public.yaml up -d --wait --wait-timeout 240
if errorlevel 1 goto fail
start "" "http://127.0.0.1:5051/"
pause
exit /b 0
:fail
echo Update failed. Check Docker Desktop and network.
pause
exit /b 1
