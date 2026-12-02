@echo off
title Ilham Download Manager
color 0B
echo ============================================================
echo   Ilham Download Manager v1.0.2 (Version 1.0.2)
echo ============================================================
echo.
echo   Starting GUI + Integrated Backend Server (port 5000)...
echo   Clicking Download in the desktop app or browser extension opens the IDM window.
echo.

cd /d "%~dp0"
python app.py

if errorlevel 1 (
    echo.
    echo   [!] Application exited with an error.
    pause
)
