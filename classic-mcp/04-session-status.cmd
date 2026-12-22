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
set "PKG=%STUDIO%\mcp-0.5.11"
if not exist "%PKG%\preflight.py" (
  echo Run 01-install.cmd first.
  pause
  exit /b 1
)
"%PY%" -X utf8 -B "%PKG%\install.py" --session status
set "RC=%ERRORLEVEL%"
echo Exit code: %RC%
pause
exit /b %RC%
