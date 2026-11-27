@echo off
title Ilham Download Manager - Installer
color 0A
echo ============================================================
echo   Ilham Download Manager - Auto Installer
echo ============================================================
echo.

:: Check Python
echo [1/4] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo   [!] Python not found!
    echo   Please install Python from https://www.python.org/downloads/
    echo   IMPORTANT: Check "Add Python to PATH" during installation!
    echo.
    pause
    start https://www.python.org/downloads/
    exit /b 1
)
python --version
echo   [OK] Python found!
echo.

:: Install Python packages
echo [2/4] Installing Python dependencies...
pip install --upgrade pip
pip install -r requirements.txt
echo   [OK] Python packages installed!
echo.

:: Check FFmpeg
echo [3/4] Checking FFmpeg...
ffmpeg -version >nul 2>&1
if errorlevel 1 (
    echo   [!] FFmpeg not found!
    echo.
    echo   Option A - Install via winget:
    echo     winget install Gyan.FFmpeg
    echo.
    echo   Option B - Manual install:
    echo     1. Download from https://www.gyan.dev/ffmpeg/builds/
    echo     2. Extract to C:\ffmpeg
    echo     3. Add C:\ffmpeg\bin to system PATH
    echo.
    echo   Attempting winget install...
    winget install Gyan.FFmpeg
    echo.
) else (
    echo   [OK] FFmpeg found!
)
echo.

:: Generate icons
echo [4/4] Generating extension icons...
python generate_icons.py
echo   [OK] Icons generated!
echo.

echo ============================================================
echo   Installation Complete!
echo ============================================================
echo.
echo   To start the app:
echo     1. Run "start.bat" to launch everything
echo     2. OR run individual components:
echo        - python app.py     (Desktop GUI)
echo        - python server.py  (Backend server for extension)
echo.
echo   To install browser extension:
echo     1. Open chrome://extensions (or brave://extensions)
echo     2. Enable "Developer mode"
echo     3. Click "Load unpacked"
echo     4. Select the "browser-extension" folder
echo.
pause
