@echo off
setlocal
cd /d "%~dp0"
if not exist "dist\win-unpacked\Netease URL.exe" (
  echo Portable exe not found. Build it first with build-electron.bat.
  pause
  exit /b 1
)
start "" "%~dp0dist\win-unpacked\Netease URL.exe"
