@echo off
setlocal
cd /d "%~dp0"

echo ==============================================================
echo   Building Ilham Download Manager v1.0.3 (Rust + Tauri 2)
echo ==============================================================

where cargo >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Rust/Cargo not found. Install from https://rustup.rs/
    exit /b 1
)

echo.
echo [1/4] Compiling Rust + Tauri 2 release binary...
pushd src-tauri
cargo test
if errorlevel 1 (
    popd
    exit /b 1
)
cargo build --release
if errorlevel 1 (
    popd
    exit /b 1
)
popd

echo.
echo [2/4] Staging distribution folder...
if exist "dist\IlhamDownloadManager" rmdir /s /q "dist\IlhamDownloadManager"
mkdir "dist\IlhamDownloadManager"
copy /y "src-tauri\target\release\IlhamDownloadManager.exe" "dist\IlhamDownloadManager\IlhamDownloadManager.exe" >nul
xcopy /e /i /y "browser-extension" "dist\IlhamDownloadManager\browser-extension" >nul
copy /y "README_INSTALL.txt" "dist\IlhamDownloadManager\README.txt" >nul

echo.
echo [3/4] Compiling Inno Setup installer...
set "ISCC="
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"

if "%ISCC%"=="" (
    echo [WARN] Inno Setup 6 not found. Skipping installer build.
    goto :done
)

"%ISCC%" installer.iss
if errorlevel 1 exit /b 1

echo.
echo [4/4] Creating portable ZIP release archive...
powershell -NoProfile -Command "Compress-Archive -Path 'installer_output\IlhamDownloadManager_Setup_1.0.3.exe','dist\IlhamDownloadManager\browser-extension','dist\IlhamDownloadManager\README.txt' -DestinationPath 'installer_output\IlhamDownloadManager_v1.0.3_Windows.zip' -Force"

:done
echo.
echo Build complete!
dir /b "installer_output" 2>nul
endlocal
