@echo off
chcp 65001 >nul
title Crear reel de tarea
cd /d "%~dp0"
git pull -q >nul 2>&1
where node >nul 2>nul || (echo No encuentro Node.js. Instalalo desde https://nodejs.org y vuelve a abrir este archivo. & pause & exit /b 1)
if "%~1"=="" (
  echo Arrastra la carpeta del reel ^(la que tiene tarea.txt^) encima de este archivo.
  pause
  exit /b 1
)
node reels\reel-tarea.mjs "%~1"
if not errorlevel 1 start "" explorer "%~1"
pause
