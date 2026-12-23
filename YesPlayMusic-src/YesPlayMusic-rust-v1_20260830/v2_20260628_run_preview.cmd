@echo off
setlocal
set "ROOT=%~dp0"
set "BACKEND=%ROOT%..\..\Netease_url-main"
set "HTML=%ROOT%v2_20260628_yesplaymusic_netease_url_runnable.html"
set "PORT=51230"
set "HOST=127.0.0.1"
set "DOWNLOADS_DIR=%LOCALAPPDATA%\YesPlayMusic\NeteaseUrl\downloads"
set "LOG_FILE=%LOCALAPPDATA%\YesPlayMusic\NeteaseUrl\logs\music_api.log"
set "COOKIE_FILE=%LOCALAPPDATA%\YesPlayMusic\NeteaseUrl\config\cookie.txt"

if not exist "%BACKEND%\main.py" (
  echo Netease_url-main backend not found: "%BACKEND%"
  pause
  exit /b 1
)

if not exist "%BACKEND%\.venv\Scripts\python.exe" (
  echo Python runtime not found: "%BACKEND%\.venv\Scripts\python.exe"
  pause
  exit /b 1
)

if not exist "%HTML%" (
  echo Preview HTML not found: "%HTML%"
  pause
  exit /b 1
)

mkdir "%LOCALAPPDATA%\YesPlayMusic\NeteaseUrl\downloads" >nul 2>nul
mkdir "%LOCALAPPDATA%\YesPlayMusic\NeteaseUrl\logs" >nul 2>nul
mkdir "%LOCALAPPDATA%\YesPlayMusic\NeteaseUrl\config" >nul 2>nul

powershell -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:51230/health' -UseBasicParsing -TimeoutSec 2 | Out-Null; exit 0 } catch { exit 1 }"
if errorlevel 1 (
  start "Netease URL Backend" /min "%BACKEND%\.venv\Scripts\python.exe" "%BACKEND%\main.py"
  timeout /t 3 /nobreak >nul
)

start "" "%HTML%"
echo Opened YesPlayMusic Netease URL preview.
echo Backend: http://127.0.0.1:51230
echo Runtime: %LOCALAPPDATA%\YesPlayMusic\NeteaseUrl
endlocal
