@echo off
setlocal
cd /d "%~dp0"
set "npm_config_registry=https://registry.npmmirror.com"
set "ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/"
set "ELECTRON_BUILDER_BINARIES_MIRROR=https://npmmirror.com/mirrors/electron-builder-binaries/"
if not exist ".venv\Scripts\python.exe" (
  echo Creating Python virtual environment...
  python -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\.deps-installed" (
  echo Installing Python dependencies...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  echo installed > ".venv\.deps-installed"
)
if not exist "node_modules\electron" (
  call npm.cmd install
  if errorlevel 1 goto failed
)
call npm.cmd run desktop
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo Electron desktop startup failed. Press any key to close this window.
pause >nul
exit /b 1
