@echo off
REM CyberShield XDR - Uninstaller

echo ========================================
echo CyberShield XDR - Uninstaller
echo ========================================
echo.

REM Check for admin rights
net session >nul 2>&1
if errorlevel 1 (
    echo ERROR: Administrator rights required
    echo.
    echo Right-click uninstall.bat and select "Run as administrator"
    echo.
    pause
    exit /b 1
)

echo This will remove CyberShield XDR from your system.
echo.
set /p confirm="Continue with uninstallation? (y/n): "
if /i not "%confirm%"=="y" (
    echo.
    echo Uninstallation cancelled.
    pause
    exit /b 0
)

echo.
echo [1/5] Stopping CyberShield processes...
taskkill /F /IM CyberShield.exe >nul 2>&1
if errorlevel 1 (
    echo   - No running processes found
) else (
    echo   - Stopped CyberShield.exe
    timeout /t 2 >nul
)

echo.
echo [2/5] Removing shortcuts...
del "%USERPROFILE%\Desktop\CyberShield XDR.lnk" >nul 2>&1
if errorlevel 1 (
    echo   - Desktop shortcut: Not found
) else (
    echo   - Desktop shortcut: Removed
)

del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\CyberShield XDR.lnk" >nul 2>&1
if errorlevel 1 (
    echo   - Start Menu shortcut: Not found
) else (
    echo   - Start Menu shortcut: Removed
)

echo.
echo [3/5] Removing application files...
set "INSTALL_DIR=%PROGRAMFILES%\CyberShield"
if exist "%INSTALL_DIR%" (
    rmdir /S /Q "%INSTALL_DIR%"
    echo   - Removed: %INSTALL_DIR%
) else (
    echo   - Installation directory not found
)

echo.
echo [4/5] Handling data files...
set "DATA_DIR=%PROGRAMDATA%\CyberShield"
if exist "%DATA_DIR%" (
    echo.
    echo Data directory: %DATA_DIR%
    echo This contains your database, logs, and configuration.
    echo.
    set /p delete_data="Delete all data? (y/n): "
    if /i "%delete_data%"=="y" (
        rmdir /S /Q "%DATA_DIR%"
        echo   - Data directory removed
    ) else (
        echo   - Data directory preserved
        echo   - You can manually delete: %DATA_DIR%
    )
) else (
    echo   - Data directory not found
)

echo.
echo [5/6] Removing Windows registry entries...
set "UNINSTALL_KEY=HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield"

REM Check if registry key exists
reg query "%UNINSTALL_KEY%" >nul 2>&1
if errorlevel 1 (
    echo   - Registry entry: Not found
) else (
    reg delete "%UNINSTALL_KEY%" /f >nul 2>&1
    if errorlevel 1 (
        echo   - Registry entry: Failed to remove
    ) else (
        echo   - Registry entry: Removed from Add/Remove Programs
    )
)

echo.
echo [6/6] Cleanup complete
echo.
echo ========================================
echo Uninstallation Complete
echo ========================================
echo.
echo CyberShield XDR has been removed from your system.
echo.
if exist "%DATA_DIR%" (
    echo NOTE: Data preserved at: %DATA_DIR%
    echo.
)
echo Thank you for using CyberShield XDR!
echo.
pause
