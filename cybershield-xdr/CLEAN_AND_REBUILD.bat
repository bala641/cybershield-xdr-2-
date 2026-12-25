@echo off
REM ============================================================================
REM CyberShield XDR - Clean and Rebuild
REM ============================================================================
REM This script removes old/incomplete builds and runs a fresh installation
REM Use this if you're getting "File not found" or copy errors

echo.
echo ========================================
echo CyberShield XDR - Clean and Rebuild
echo ========================================
echo.
echo This will:
echo   1. Remove old build files
echo   2. Clean build cache
echo   3. Run fresh installation
echo.

set /p confirm="Continue? (y/n): "
if /i not "%confirm%"=="y" (
    echo.
    echo Cancelled.
    pause
    exit /b 0
)

echo.
echo [1/3] Cleaning old build directories...

if exist "dist" (
    echo       Removing: dist\
    rmdir /S /Q dist 2>nul
)

if exist "build" (
    echo       Removing: build\
    rmdir /S /Q build 2>nul
)

if exist "CyberShield.spec" (
    echo       Removing: CyberShield.spec
    del CyberShield.spec 2>nul
)

if exist "__pycache__" (
    echo       Removing: __pycache__\
    rmdir /S /Q __pycache__ 2>nul
)

echo       Cleanup complete!

echo.
echo [2/3] Verifying cleanup...

if exist "dist" (
    echo       WARNING: dist\ still exists
    echo       Please close any programs using these files
) else (
    echo       dist\ removed: OK
)

if exist "build" (
    echo       WARNING: build\ still exists
) else (
    echo       build\ removed: OK
)

echo.
echo [3/3] Starting fresh installation...
echo.
echo ========================================
echo.

REM Run the one-click installer
call INSTALL_CYBERSHIELD.bat

exit /b %ERRORLEVEL%
