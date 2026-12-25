@echo off
REM CyberShield XDR - Build Script
REM Creates a single-folder EXE with PyInstaller

echo ========================================
echo CyberShield XDR - Build Script
echo ========================================
echo.

REM Clean previous builds
if exist "build" (
    echo Cleaning previous build directory...
    rmdir /S /Q build
)
if exist "dist" (
    echo Cleaning previous dist directory...
    rmdir /S /Q dist
)
if exist "CyberShield.spec" (
    echo Removing old spec file...
    del CyberShield.spec
)

echo.
echo Building CyberShield XDR...
echo.

REM Run PyInstaller
python -m PyInstaller ^
    --name=CyberShield ^
    --onedir ^
    --windowed ^
    --noupx ^
    --icon=icon.ico ^
    --add-data="cybershield/dashboard/templates;cybershield/dashboard/templates" ^
    --add-data="data;data" ^
    --add-data="icon.png;." ^
    --add-data="icon.ico;." ^
    --hidden-import=cybershield ^
    --hidden-import=cybershield.sensors ^
    --hidden-import=cybershield.cve ^
    --hidden-import=cybershield.dashboard ^
    --hidden-import=flask ^
    --hidden-import=flask.app ^
    --hidden-import=jinja2 ^
    --hidden-import=werkzeug ^
    --hidden-import=psutil ^
    --hidden-import=sqlite3 ^
    --hidden-import=tkinter ^
    --collect-all=flask ^
    --collect-all=jinja2 ^
    cybershield_app.py

if errorlevel 1 (
    echo.
    echo ========================================
    echo BUILD FAILED
    echo ========================================
    pause
    exit /b 1
)

REM Copy icon files to dist folder
echo.
echo Copying icon files...
copy /Y icon.png dist\CyberShield\icon.png >nul
copy /Y icon.ico dist\CyberShield\icon.ico >nul
if exist dist\CyberShield\icon.png (
    echo Icon files copied successfully
) else (
    echo Warning: Icon files not copied
)

echo.
echo ========================================
echo BUILD SUCCESSFUL
echo ========================================
echo.
echo Executable location: dist\CyberShield\CyberShield.exe
echo.
echo To run: cd dist\CyberShield ^&^& CyberShield.exe --demo
echo.

pause
