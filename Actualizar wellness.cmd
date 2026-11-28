@echo off
chcp 65001 >nul
cd /d "%~dp0"
rem Se actualiza sola antes de cada sincronización (sin internet, sigue con la versión que tenga).
git pull -q >nul 2>&1
node wellness\sincronizar.mjs %*
if /i "%~1"=="--auto" exit /b
echo.
pause
