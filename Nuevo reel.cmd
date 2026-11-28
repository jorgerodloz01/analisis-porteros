@echo off
chcp 65001 >nul
title Nuevo reel de tarea
cd /d "%~dp0"
git pull -q >nul 2>&1
set "NOMBRE="
set /p NOMBRE=Nombre del reel (por ejemplo: blocaje segunda accion):
if "%NOMBRE%"=="" set "NOMBRE=tarea"
for /f %%i in ('powershell -NoProfile -Command "Get-Date -Format yyyy-MM-dd"') do set "HOY=%%i"
set "DEST=%USERPROFILE%\Videos\REELS\%HOY% %NOMBRE%"
if not exist "%DEST%" mkdir "%DEST%"
if not exist "%DEST%\tarea.txt" copy /y "reels\plantilla\tarea.txt" "%DEST%\tarea.txt" >nul
echo.
echo Carpeta creada: %DEST%
echo 1. Copia ahi el clip de la camara.
echo 2. Rellena tarea.txt y guardalo.
echo 3. Arrastra la carpeta encima de «Crear reel.cmd».
start "" explorer "%DEST%"
start "" notepad "%DEST%\tarea.txt"
timeout /t 8 >nul
