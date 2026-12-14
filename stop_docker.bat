@echo off
setlocal
cd /d "%~dp0"
rem Both Compose files use the same project name and service.
if exist compose.public.yaml (
  docker compose -f compose.public.yaml down
) else (
  docker compose -f compose.yaml down
)
if errorlevel 1 (
  echo Stop failed. Check Docker Desktop.
  pause
  exit /b 1
)
echo Docker stopped. Saved projects and downloaded models remain in their volumes.
pause
