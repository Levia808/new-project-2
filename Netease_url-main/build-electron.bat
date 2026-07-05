@echo off
setlocal
cd /d "%~dp0"
set "npm_config_registry=https://registry.npmmirror.com"
set "ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/"
set "ELECTRON_BUILDER_BINARIES_MIRROR=https://npmmirror.com/mirrors/electron-builder-binaries/"
if not exist ".venv\Scripts\python.exe" (
  echo Python virtual environment is missing. Run start-web.bat once before packaging.
  pause
  exit /b 1
)
call npm.cmd install
if errorlevel 1 goto failed
call npm.cmd run dist
if errorlevel 1 goto failed
echo.
echo Build complete. Check the dist directory.
pause
exit /b 0

:failed
echo.
echo Electron build failed. Press any key to close this window.
pause >nul
exit /b 1
