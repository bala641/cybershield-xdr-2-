@echo off
echo ======================================
echo CyberShield XDR Quick Launcher
echo ======================================
echo.

cd /d "%~dp0dist\CyberShield"
if not exist "CyberShield.exe" (
    echo ERROR: CyberShield.exe not found!
    echo Please run build.bat first.
    echo.
    pause
    exit /b 1
)

echo Starting CyberShield XDR in demo mode...
echo.
start "" "CyberShield.exe" --demo
echo.
echo Dashboard window should open shortly.
echo Close this window or press any key to exit.
pause > nul
