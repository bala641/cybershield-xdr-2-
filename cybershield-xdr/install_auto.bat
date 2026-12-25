@echo off
REM CyberShield XDR - Automated Installer
REM Fully automated installation with all shortcuts
REM Creates both Desktop and Start Menu shortcuts

echo CyberShield XDR - Automated Installation
echo =========================================
echo.

REM Check for admin rights
net session >nul 2>&1
if errorlevel 1 (
    echo ERROR: Administrator rights required
    echo.
    echo Please run as administrator
    exit /b 1
)

REM Call main installer in auto mode
call install.bat /auto

exit /b %ERRORLEVEL%
