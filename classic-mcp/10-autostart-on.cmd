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
choice /C YN /N /M "Start the MCP server at Windows logon? Y/N: "
if errorlevel 2 exit /b 1
set "S=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\ClassicStudioMCP.cmd"
> "%S%" echo @start "Classic Studio MCP" /min "%PY%" -X utf8 -B "%PKG%\server.py" --no-browser
echo Done: %S%
pause
