@echo off
setlocal
chcp 65001 >nul
set "STUDIO=%LOCALAPPDATA%\Programs\ClassicStudio"
set "PY=%STUDIO%\runtime\python.exe"
if not exist "%PY%" (
  echo Classic Studio Python not found: %PY%
  pause
  exit /b 1
)
set "S=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\ClassicStudioMCP.cmd"
if exist "%S%" del "%S%"
echo Autostart is off.
pause
