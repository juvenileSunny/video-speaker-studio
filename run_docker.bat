@echo off
setlocal
cd /d "%~dp0"
where docker >nul 2>&1
if errorlevel 1 goto missing
docker info >nul 2>&1
if errorlevel 1 goto missing
docker compose version >nul 2>&1
if errorlevel 1 goto missing
echo Building and starting Video Speaker Studio CPU edition...
docker compose -f compose.yaml up -d --build --wait --wait-timeout 120
if errorlevel 1 goto failed
start "" "http://127.0.0.1:5051/"
echo Docker edition is running at http://127.0.0.1:5051/
echo Native Windows edition remains at port 5050.
echo Use stop_docker.bat to stop Docker without deleting data.
pause
exit /b 0
:missing
echo Install and start Docker Desktop in Linux container mode, then retry.
pause
exit /b 1
:failed
echo Build or startup failed. Check the error above and docker compose logs vss.
pause
exit /b 1
