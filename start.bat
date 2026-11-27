@echo off
title Ilham Download Manager
color 0B
echo ============================================================
echo   Ilham Download Manager v2.4 (IDM Mode)
echo ============================================================
echo.
echo   Starting GUI + Integrated Backend Server (port 5000)...
echo   Klik Download di app atau Extension akan membuka jendela IDM.
echo.

cd /d "%~dp0"
python app.py

if errorlevel 1 (
    echo.
    echo   [!] Aplikasi berhenti dengan error.
    pause
)
