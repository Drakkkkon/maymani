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
echo [1/2] Program tests on synthetic files
"%PY%" -X utf8 -I -B "%~dp0tests\run_tests.py"
if errorlevel 1 (
  echo Program tests failed. Build stays blocked.
  pause
  exit /b 1
)
echo [2/2] Windows sandbox, network, compiler and IPA tests
"%PY%" -X utf8 -I -B "%PKG%\preflight.py"
set "RC=%ERRORLEVEL%"
if "%RC%"=="0" (echo ALL TESTS PASSED) else (echo NOT PASSED. Build stays blocked.)
if exist "%STUDIO%\mcp-reports" explorer "%STUDIO%\mcp-reports"
echo Exit code: %RC%
pause
exit /b %RC%
