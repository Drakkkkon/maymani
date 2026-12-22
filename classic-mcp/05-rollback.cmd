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
echo Close Classic Studio, the MCP tunnel and AI clients before continuing.
choice /C YN /N /M "Closed? Y/N: "
if errorlevel 2 exit /b 1
"%PY%" -X utf8 -B "%~dp0install.py" --studio-dir "%STUDIO%" --rollback
set "RC=%ERRORLEVEL%"
echo Exit code: %RC%
pause
exit /b %RC%
