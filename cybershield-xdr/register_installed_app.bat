@echo off
REM CyberShield XDR - Register Already Installed App in Add/Remove Programs
REM Use this if you installed before the registry fix

echo ========================================
echo CyberShield XDR - Register in Windows
echo ========================================
echo.

REM Check for admin rights
net session >nul 2>&1
if errorlevel 1 (
    echo ERROR: Administrator rights required
    echo.
    echo Right-click this file and select "Run as administrator"
    echo.
    pause
    exit /b 1
)

echo This will register CyberShield XDR in Windows Add/Remove Programs.
echo.

set "INSTALL_DIR=%PROGRAMFILES%\CyberShield"

REM Check if app is installed
if not exist "%INSTALL_DIR%\CyberShield.exe" (
    echo ERROR: CyberShield not found at: %INSTALL_DIR%
    echo.
    echo Please run install.bat first.
    echo.
    pause
    exit /b 1
)

echo Found installation at: %INSTALL_DIR%
echo.
echo Registering in Windows...

REM Create uninstall registry key
set "UNINSTALL_KEY=HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield"

reg add "%UNINSTALL_KEY%" /v "DisplayName" /t REG_SZ /d "CyberShield XDR" /f >nul
reg add "%UNINSTALL_KEY%" /v "DisplayVersion" /t REG_SZ /d "1.0.0" /f >nul
reg add "%UNINSTALL_KEY%" /v "Publisher" /t REG_SZ /d "CyberShield" /f >nul
reg add "%UNINSTALL_KEY%" /v "InstallLocation" /t REG_SZ /d "%INSTALL_DIR%" /f >nul
reg add "%UNINSTALL_KEY%" /v "UninstallString" /t REG_SZ /d "\"%INSTALL_DIR%\uninstall.bat\"" /f >nul
reg add "%UNINSTALL_KEY%" /v "DisplayIcon" /t REG_SZ /d "%INSTALL_DIR%\CyberShield.exe,0" /f >nul
reg add "%UNINSTALL_KEY%" /v "NoModify" /t REG_DWORD /d 1 /f >nul
reg add "%UNINSTALL_KEY%" /v "NoRepair" /t REG_DWORD /d 1 /f >nul

REM Calculate install size
for /f %%A in ('powershell -Command "(Get-ChildItem '%INSTALL_DIR%' -Recurse | Measure-Object -Property Length -Sum).Sum / 1KB"') do set INSTALL_SIZE=%%A
reg add "%UNINSTALL_KEY%" /v "EstimatedSize" /t REG_DWORD /d %INSTALL_SIZE% /f >nul

REM Copy uninstall.bat if not present
if exist "uninstall.bat" (
    if not exist "%INSTALL_DIR%\uninstall.bat" (
        copy /Y "uninstall.bat" "%INSTALL_DIR%\uninstall.bat" >nul
        echo.
        echo Copied uninstall.bat to installation directory.
    )
)

echo.
echo ========================================
echo Registration Complete!
echo ========================================
echo.
echo CyberShield XDR is now registered in Windows.
echo.
echo You can now:
echo   - View it in Settings ^> Apps ^> Installed apps
echo   - Uninstall it from Add/Remove Programs
echo   - Or run: %INSTALL_DIR%\uninstall.bat
echo.
pause
