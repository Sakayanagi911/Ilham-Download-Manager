@echo off
REM ═══════════════════════════════════════════════════════
REM  Ilham Download Manager — Clean Build & Release Script
REM  1. Generate .ico icon
REM  2. Run PyInstaller one-dir build
REM  3. Populate clean dist\IlhamDownloadManager\ (bin, browser-extension, README.txt)
REM  4. Build Setup .exe + clean release folder in installer_output\
REM  5. Clean up temporary build\ & __pycache__ junk
REM ═══════════════════════════════════════════════════════
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo.
echo ============================================
echo   Ilham Download Manager — Build & Package
echo ============================================

echo.
echo [1/5] Generating app icon...
python generate_ico.py
if errorlevel 1 (
    echo ERROR: Icon generation failed.
    exit /b 1
)

echo.
echo [2/5] Installing / verifying build dependencies...
pip install pyinstaller pystray Pillow --quiet
if errorlevel 1 (
    echo ERROR: Failed to install dependencies.
    exit /b 1
)

echo.
echo [3/5] Running PyInstaller...
if exist "dist\IlhamDownloadManager" rmdir /s /q "dist\IlhamDownloadManager"
python -m PyInstaller --noconfirm --clean --log-level WARN build_exe.spec
if errorlevel 1 (
    echo ERROR: PyInstaller build failed.
    exit /b 1
)

echo.
echo [4/5] Copying FFmpeg, Browser Extension, and README into app bundle...
if not exist "dist\IlhamDownloadManager\bin" mkdir "dist\IlhamDownloadManager\bin"
if exist "bin\ffmpeg.exe" (
    copy /Y "bin\ffmpeg.exe" "dist\IlhamDownloadManager\bin\" >nul
    if exist "bin\ffprobe.exe" copy /Y "bin\ffprobe.exe" "dist\IlhamDownloadManager\bin\" >nul
    if exist "bin\*.dll" copy /Y "bin\*.dll" "dist\IlhamDownloadManager\bin\" >nul
    echo   Copied bundled FFmpeg/FFprobe/DLLs from bin\
) else (
    for /f "delims=" %%F in ('where ffmpeg.exe 2^>nul') do (
        set "FFBIN=%%~dpF"
        copy /Y "%%F" "dist\IlhamDownloadManager\bin\ffmpeg.exe" >nul
        if exist "!FFBIN!ffprobe.exe" copy /Y "!FFBIN!ffprobe.exe" "dist\IlhamDownloadManager\bin\ffprobe.exe" >nul
        if exist "!FFBIN!*.dll" copy /Y "!FFBIN!*.dll" "dist\IlhamDownloadManager\bin\" >nul
        echo   Copied system FFmpeg from !FFBIN!
        goto :done_ffmpeg
    )
)
:done_ffmpeg

if exist "dist\IlhamDownloadManager\browser-extension" rmdir /s /q "dist\IlhamDownloadManager\browser-extension"
xcopy /E /I /Y /Q "browser-extension" "dist\IlhamDownloadManager\browser-extension" >nul
copy /Y "README_INSTALL.txt" "dist\IlhamDownloadManager\README.txt" >nul

echo.
echo [5/5] Building Windows Installer & Preparing Shareable Folder...
if exist "installer_output" rmdir /s /q "installer_output"
mkdir "installer_output"
copy /Y "README_INSTALL.txt" "installer_output\README.txt" >nul
xcopy /E /I /Y /Q "browser-extension" "installer_output\browser-extension" >nul

set "ISCC="
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC (
    for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do set "ISCC=%%I"
)

if defined ISCC (
    "%ISCC%" /Q installer.iss
    if errorlevel 1 (
        echo ERROR: Inno Setup build failed.
        exit /b 1
    )
) else (
    echo [!] Inno Setup 6 ^(ISCC.exe^) tidak ditemukan — melewati pembuatan Setup .exe.
)

REM Clean temporary PyInstaller cache junk
if exist "build" rmdir /s /q "build"
if exist "__pycache__" rmdir /s /q "__pycache__"

echo.
echo ============================================
echo   BUILD & PACKAGING COMPLETE!
echo   Shareable Installer Folder: installer_output\
echo   Portable App Folder:        dist\IlhamDownloadManager\
echo ============================================
