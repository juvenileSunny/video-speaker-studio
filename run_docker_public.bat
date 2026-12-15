@echo off
setlocal
cd /d "%~dp0"
if not exist compose.public.yaml (
  echo Extract the entire ZIP before running this file.
  pause
  exit /b 1
)
where docker >nul 2>&1
if errorlevel 1 goto missing
docker info >nul 2>&1
if errorlevel 1 goto missing
docker compose version >nul 2>&1
if errorlevel 1 goto missing
echo Starting the published CPU edition. Requires a public GHCR image.
docker compose -f compose.public.yaml up -d --wait --wait-timeout 240
if errorlevel 1 goto failed
start "" "http://127.0.0.1:5051/"
echo Docker edition is running at http://127.0.0.1:5051/
echo Stop it using stop_docker.bat or Docker Desktop. Models and projects persist.
pause
exit /b 0
:missing
echo Install and start Docker Desktop in Linux container mode, then retry.
pause
exit /b 1
:failed
echo Could not start. Check Docker Desktop, network, port 5051 and package visibility.
echo The public launcher will not work before the image is published.
pause
exit /b 1
