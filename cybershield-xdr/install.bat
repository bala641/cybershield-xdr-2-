@echo off
setlocal enabledelayedexpansion
REM ============================================================================
REM CyberShield XDR - Universal Installer
REM ============================================================================
REM This installer automatically:
REM   - Checks for admin rights
REM   - Builds the application if needed (auto-detects Python)
REM   - Installs to Program Files
REM   - Creates shortcuts
REM   - Registers in Windows
REM
REM Usage:
REM   install.bat             - Interactive mode (asks questions)
REM   install.bat /silent     - Silent mode (no prompts)
REM   install.bat /auto       - Auto mode (no prompts, creates all shortcuts)
REM
REM Right-click and "Run as administrator"

echo.
echo ========================================
echo CyberShield XDR - Installer
echo ========================================
echo.

REM Check for silent/automated mode
set "SILENT_MODE=0"
set "AUTO_DESKTOP=0"
set "AUTO_LAUNCH=0"
set "AUTO_BUILD=1"

if /i "%1"=="/silent" set "SILENT_MODE=1"
if /i "%1"=="/S" set "SILENT_MODE=1"
if /i "%1"=="/auto" (
    set "SILENT_MODE=1"
    set "AUTO_DESKTOP=1"
)
if /i "%1"=="/nobuild" set "AUTO_BUILD=0"

if "%SILENT_MODE%"=="1" (
    echo [Mode: Automated Installation]
    echo.
)

REM ============================================================================
REM STEP 1: Check for Administrator Rights
REM ============================================================================
net session >nul 2>&1
if errorlevel 1 (
    echo ========================================
    echo ERROR: Administrator rights required
    echo ========================================
    echo.
    echo Please right-click install.bat and select:
    echo "Run as administrator"
    echo.
    if "%SILENT_MODE%"=="0" pause
    exit /b 1
)

echo [1/6] Admin rights: OK
echo.

REM ============================================================================
REM STEP 2: Check if Build Exists and is Complete
REM ============================================================================
echo [2/6] Checking for application build...

if exist "dist\CyberShield\CyberShield.exe" (
    REM Check if build is complete
    if exist "dist\CyberShield\_internal" (
        if exist "dist\CyberShield\_internal\python312.dll" (
            echo       Found complete build: dist\CyberShield\CyberShield.exe
            echo       Skipping build step
            goto :INSTALL_START
        ) else (
            echo       Found incomplete build - will rebuild
            if "%AUTO_BUILD%"=="1" (
                echo       Cleaning incomplete build...
                rmdir /S /Q "dist" 2>nul
                rmdir /S /Q "build" 2>nul
            )
        )
    ) else (
        echo       Found incomplete build - will rebuild
        if "%AUTO_BUILD%"=="1" (
            echo       Cleaning incomplete build...
            rmdir /S /Q "dist" 2>nul
            rmdir /S /Q "build" 2>nul
        )
    )
)

REM ============================================================================
REM STEP 3: Build Application if Needed
REM ============================================================================

if "%AUTO_BUILD%"=="0" (
    REM Auto-build disabled, check if build exists
    if not exist "dist\CyberShield\CyberShield.exe" (
        echo.
        echo ========================================
        echo ERROR: Built application not found
        echo ========================================
        echo.
        echo No build found at: dist\CyberShield\CyberShield.exe
        echo.
        echo Please build first:
        echo   1. Run: build.bat
        echo   2. Wait for "BUILD SUCCESSFUL"
        echo   3. Run: install.bat
        echo.
        if "%SILENT_MODE%"=="0" pause
        exit /b 1
    )
    goto :INSTALL_START
)

REM Auto-build is enabled, build now
echo       No complete build found
echo.
echo [3/6] Checking Python installation...

python --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo ========================================
    echo ERROR: Python not found
    echo ========================================
    echo.
    echo CyberShield requires Python to build.
    echo.
    echo Please install Python 3.11 or 3.12:
    echo   https://www.python.org/downloads/
    echo.
    echo Check "Add Python to PATH" during install.
    echo After installing Python, run this installer again.
    echo.
    if "%SILENT_MODE%"=="0" pause
    exit /b 1
)

for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VERSION=%%i
echo       Python %PYTHON_VERSION%: OK
echo.

echo [4/6] Building CyberShield XDR...
if "%SILENT_MODE%"=="0" (
    echo       This takes 2-3 minutes, please wait...
)
echo.

REM Install PyInstaller if needed
python -c "import PyInstaller" >nul 2>&1
if errorlevel 1 (
    echo       Installing build dependencies...
    python -m pip install --quiet --upgrade pip
    python -m pip install --quiet -r requirements.txt
    if errorlevel 1 (
        echo.
        echo ERROR: Failed to install dependencies
        if "%SILENT_MODE%"=="0" pause
        exit /b 1
    )
)

REM Clean old builds
if exist "build" rmdir /S /Q build >nul 2>&1
if exist "dist" rmdir /S /Q dist >nul 2>&1
if exist "CyberShield.spec" del CyberShield.spec >nul 2>&1

REM Build with PyInstaller
echo       Running PyInstaller...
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
    --log-level=WARN ^
    cybershield_app.py >nul 2>&1

if errorlevel 1 (
    echo.
    echo ========================================
    echo ERROR: Build failed
    echo ========================================
    echo.
    echo For detailed errors, run: build.bat
    echo.
    if "%SILENT_MODE%"=="0" pause
    exit /b 1
)

REM Copy icons
copy /Y icon.png dist\CyberShield\icon.png >nul 2>&1
copy /Y icon.ico dist\CyberShield\icon.ico >nul 2>&1

REM Verify build
if not exist "dist\CyberShield\CyberShield.exe" (
    echo.
    echo ERROR: Build verification failed
    echo CyberShield.exe not created
    echo.
    if "%SILENT_MODE%"=="0" pause
    exit /b 1
)

echo       Build completed successfully!
echo.

REM ============================================================================
REM STEP 5: Install Application
REM ============================================================================
:INSTALL_START

echo [5/6] Installing to Program Files...

set "INSTALL_DIR=%PROGRAMFILES%\CyberShield"

REM Remove old installation
if exist "%INSTALL_DIR%" (
    echo       Removing old installation...
    rmdir /S /Q "%INSTALL_DIR%" 2>nul
)

echo       Creating directory: %INSTALL_DIR%
mkdir "%INSTALL_DIR%" 2>nul

REM Verify source exists
if not exist "dist\CyberShield\CyberShield.exe" (
    echo.
    echo ERROR: Source files not found
    echo Cannot find: dist\CyberShield\CyberShield.exe
    echo.
    if "%SILENT_MODE%"=="0" pause
    exit /b 1
)

REM Copy application files
echo       Copying application files...
xcopy /E /I /Y /Q "dist\CyberShield\*" "%INSTALL_DIR%" >nul 2>&1

if errorlevel 1 (
    echo.
    echo ERROR: Failed to copy files
    echo.
    echo Please check:
    echo   - Close CyberShield if running
    echo   - Check disk space
    echo   - Try: CLEAN_AND_REBUILD.bat
    echo.
    if "%SILENT_MODE%"=="0" pause
    exit /b 1
)

REM Verify installation
if not exist "%INSTALL_DIR%\CyberShield.exe" (
    echo.
    echo ERROR: Installation verification failed
    echo.
    if "%SILENT_MODE%"=="0" pause
    exit /b 1
)

echo       Files copied: OK

REM Create data directory
set "DATA_DIR=%PROGRAMDATA%\CyberShield"
if not exist "%DATA_DIR%" (
    mkdir "%DATA_DIR%" 2>nul
    mkdir "%DATA_DIR%\logs" 2>nul
)

REM ============================================================================
REM STEP 6: Create Shortcuts and Register
REM ============================================================================
echo.
echo [6/6] Creating shortcuts and registering...

REM Desktop shortcut
if "%SILENT_MODE%"=="1" (
    if "%AUTO_DESKTOP%"=="1" (
        set "create_desktop=y"
    ) else (
        set "create_desktop=n"
    )
) else (
    set /p create_desktop="Create Desktop shortcut? (y/n): "
)

if /i "%create_desktop%"=="y" (
    powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%USERPROFILE%\Desktop\CyberShield XDR.lnk'); $Shortcut.TargetPath = '%INSTALL_DIR%\CyberShield.exe'; $Shortcut.Arguments = '--demo'; $Shortcut.WorkingDirectory = '%INSTALL_DIR%'; $Shortcut.Description = 'CyberShield XDR - Security Monitoring'; $Shortcut.Save()" 2>nul
    echo       Desktop shortcut: Created
) else (
    echo       Desktop shortcut: Skipped
)

REM Start Menu shortcut (always)
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%APPDATA%\Microsoft\Windows\Start Menu\Programs\CyberShield XDR.lnk'); $Shortcut.TargetPath = '%INSTALL_DIR%\CyberShield.exe'; $Shortcut.Arguments = '--demo'; $Shortcut.WorkingDirectory = '%INSTALL_DIR%'; $Shortcut.Description = 'CyberShield XDR - Security Monitoring'; $Shortcut.Save()" 2>nul
echo       Start Menu shortcut: Created

REM Register in Windows
set "UNINSTALL_KEY=HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield"
reg add "%UNINSTALL_KEY%" /v "DisplayName" /t REG_SZ /d "CyberShield XDR" /f >nul
reg add "%UNINSTALL_KEY%" /v "DisplayVersion" /t REG_SZ /d "1.0.0" /f >nul
reg add "%UNINSTALL_KEY%" /v "Publisher" /t REG_SZ /d "CyberShield" /f >nul
reg add "%UNINSTALL_KEY%" /v "InstallLocation" /t REG_SZ /d "%INSTALL_DIR%" /f >nul
reg add "%UNINSTALL_KEY%" /v "UninstallString" /t REG_SZ /d "\"%INSTALL_DIR%\uninstall.bat\"" /f >nul
reg add "%UNINSTALL_KEY%" /v "DisplayIcon" /t REG_SZ /d "%INSTALL_DIR%\CyberShield.exe,0" /f >nul
reg add "%UNINSTALL_KEY%" /v "NoModify" /t REG_DWORD /d 1 /f >nul
reg add "%UNINSTALL_KEY%" /v "NoRepair" /t REG_DWORD /d 1 /f >nul

for /f %%A in ('powershell -Command "(Get-ChildItem '%INSTALL_DIR%' -Recurse | Measure-Object -Property Length -Sum).Sum / 1KB"') do set INSTALL_SIZE=%%A
reg add "%UNINSTALL_KEY%" /v "EstimatedSize" /t REG_DWORD /d %INSTALL_SIZE% /f >nul

if exist "uninstall.bat" copy /Y "uninstall.bat" "%INSTALL_DIR%\uninstall.bat" >nul
echo       Registered in Windows: OK

REM ============================================================================
REM Installation Complete
REM ============================================================================
echo.
echo.
echo ========================================
echo Installation Completed Successfully!
echo ========================================
echo.
echo Application: %INSTALL_DIR%\CyberShield.exe
echo Data:        %DATA_DIR%
echo.
echo Desktop shortcut: %create_desktop%
echo Start Menu:       Yes
echo.
echo ========================================
echo How to Run
echo ========================================
echo.
echo Demo Mode (Recommended):
echo   - Use Desktop or Start Menu shortcut
echo   - Or: "%INSTALL_DIR%\CyberShield.exe" --demo
echo.
echo ========================================
echo.

if "%SILENT_MODE%"=="1" (
    set "launch_now=n"
) else (
    set /p launch_now="Launch CyberShield XDR now? (y/n): "
)

if /i "%launch_now%"=="y" (
    echo.
    echo Starting CyberShield XDR in demo mode...
    start "" "%INSTALL_DIR%\CyberShield.exe" --demo
    timeout /t 2 >nul
)

echo.
echo Installation complete!
echo.

if "%SILENT_MODE%"=="0" pause
exit /b 0
