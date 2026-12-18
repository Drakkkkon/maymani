@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Moe_youtube server
if exist "python\python.exe" (
  "python\python.exe" moe_youtube_server.py
) else (
  where py >nul 2>nul && (py moe_youtube_server.py) || (python moe_youtube_server.py)
)
echo.
echo Server stopped. Press any key to close.
pause >nul
