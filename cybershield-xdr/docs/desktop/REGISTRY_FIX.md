# CyberShield XDR - Windows Registry Registration Fix

## Problem

The installed application doesn't appear in Windows Settings > Apps > Installed apps, making it impossible to uninstall through the normal Windows interface.

## Root Cause

The installer (`install.bat`) was not creating Windows Registry entries in:
```
HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield
```

Windows uses these registry keys to display applications in "Add or Remove Programs".

## Solution

Updated both `install.bat` and `uninstall.bat` to properly manage Windows registry entries, following Microsoft's standard installer format.

## Registry Entries Created

### Key Location
```
HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield
```

### Values

| Name | Type | Value | Purpose |
|------|------|-------|---------|
| DisplayName | REG_SZ | "CyberShield XDR" | App name in list |
| DisplayVersion | REG_SZ | "1.0.0" | Version number |
| Publisher | REG_SZ | "CyberShield" | Publisher name |
| InstallLocation | REG_SZ | `C:\Program Files\CyberShield` | Installation path |
| UninstallString | REG_SZ | `"C:\Program Files\CyberShield\uninstall.bat"` | Uninstall command |
| DisplayIcon | REG_SZ | `C:\Program Files\CyberShield\CyberShield.exe,0` | Icon to display |
| EstimatedSize | REG_DWORD | (calculated) | Size in KB |
| NoModify | REG_DWORD | 1 | Disable Modify button |
| NoRepair | REG_DWORD | 1 | Disable Repair button |

## Implementation

### install.bat Changes

Added section 6/7 that creates registry entries:

```batch
REM Register in Add/Remove Programs
echo.
echo [6/7] Registering in Windows...
set "UNINSTALL_KEY=HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield"

REM Create uninstall registry key
reg add "%UNINSTALL_KEY%" /v "DisplayName" /t REG_SZ /d "CyberShield XDR" /f >nul
reg add "%UNINSTALL_KEY%" /v "DisplayVersion" /t REG_SZ /d "1.0.0" /f >nul
reg add "%UNINSTALL_KEY%" /v "Publisher" /t REG_SZ /d "CyberShield" /f >nul
reg add "%UNINSTALL_KEY%" /v "InstallLocation" /t REG_SZ /d "%INSTALL_DIR%" /f >nul
reg add "%UNINSTALL_KEY%" /v "UninstallString" /t REG_SZ /d "\"%INSTALL_DIR%\uninstall.bat\"" /f >nul
reg add "%UNINSTALL_KEY%" /v "DisplayIcon" /t REG_SZ /d "%INSTALL_DIR%\CyberShield.exe,0" /f >nul
reg add "%UNINSTALL_KEY%" /v "NoModify" /t REG_DWORD /d 1 /f >nul
reg add "%UNINSTALL_KEY%" /v "NoRepair" /t REG_DWORD /d 1 /f >nul

REM Calculate install size (approximate)
for /f %%A in ('powershell -Command "(Get-ChildItem '%INSTALL_DIR%' -Recurse | Measure-Object -Property Length -Sum).Sum / 1KB"') do set INSTALL_SIZE=%%A
reg add "%UNINSTALL_KEY%" /v "EstimatedSize" /t REG_DWORD /d %INSTALL_SIZE% /f >nul

REM Copy uninstall.bat to install directory
if exist "uninstall.bat" (
    copy /Y "uninstall.bat" "%INSTALL_DIR%\uninstall.bat" >nul
    echo   - Registered in Add/Remove Programs
) else (
    echo   - WARNING: uninstall.bat not found
)
```

### uninstall.bat Changes

Added section 5/6 that removes registry entries:

```batch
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
```

## Fixing Already-Installed Apps

If you installed CyberShield before this fix, use the registration script.

### Quick Fix Script: register_installed_app.bat

**Purpose:** Register an existing installation without reinstalling

**Usage:**
1. Right-click `register_installed_app.bat`
2. Select "Run as administrator"
3. Follow the prompts

**What it does:**
- ✅ Checks if CyberShield is installed at `C:\Program Files\CyberShield\`
- ✅ Creates all required registry entries
- ✅ Copies `uninstall.bat` to installation directory
- ✅ Calculates and sets installation size
- ✅ Makes app appear in Add/Remove Programs

**Script:**
```batch
@echo off
REM Check for admin rights
net session >nul 2>&1
if errorlevel 1 (
    echo ERROR: Administrator rights required
    pause
    exit /b 1
)

set "INSTALL_DIR=%PROGRAMFILES%\CyberShield"

REM Check if app is installed
if not exist "%INSTALL_DIR%\CyberShield.exe" (
    echo ERROR: CyberShield not found
    pause
    exit /b 1
)

REM Create registry entries (same as install.bat)
set "UNINSTALL_KEY=HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield"
reg add "%UNINSTALL_KEY%" /v "DisplayName" /t REG_SZ /d "CyberShield XDR" /f >nul
# ... (additional reg add commands)

echo Registration Complete!
pause
```

## Verification

### Check if Fix Worked

**Method 1: Windows Settings**
1. Press `Win + I` to open Settings
2. Go to **Apps** → **Installed apps**
3. Search for "CyberShield"
4. You should see: **CyberShield XDR** with version 1.0.0

**Method 2: Registry Editor**
1. Press `Win + R`
2. Type `regedit` and press Enter
3. Navigate to:
   ```
   HKEY_LOCAL_MACHINE\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield
   ```
4. Verify all values are present

**Method 3: Command Line**
```cmd
reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield"
```

Expected output:
```
DisplayName       REG_SZ    CyberShield XDR
DisplayVersion    REG_SZ    1.0.0
Publisher         REG_SZ    CyberShield
InstallLocation   REG_SZ    C:\Program Files\CyberShield
UninstallString   REG_SZ    "C:\Program Files\CyberShield\uninstall.bat"
DisplayIcon       REG_SZ    C:\Program Files\CyberShield\CyberShield.exe,0
EstimatedSize     REG_DWORD 0x...
NoModify          REG_DWORD 0x1
NoRepair          REG_DWORD 0x1
```

## Uninstallation Methods

After registration, you can uninstall using:

### Method 1: Windows Settings (Easiest)
1. Settings → Apps → Installed apps
2. Find "CyberShield XDR"
3. Click (...) → Uninstall
4. Confirm

### Method 2: Uninstall Script
1. Navigate to `C:\Program Files\CyberShield\`
2. Right-click `uninstall.bat`
3. Run as administrator

### Method 3: Manual Cleanup

If uninstaller fails:

```batch
@echo off
REM Run as administrator

REM Stop processes
taskkill /F /IM CyberShield.exe

REM Remove files
rmdir /S /Q "C:\Program Files\CyberShield"

REM Remove shortcuts
del "%USERPROFILE%\Desktop\CyberShield XDR.lnk"
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\CyberShield XDR.lnk"

REM Remove data (optional)
rmdir /S /Q "C:\ProgramData\CyberShield"

REM Remove registry
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield" /f

echo Uninstall complete
pause
```

## Troubleshooting

### "Access Denied" Error

**Problem:** Cannot write to registry

**Solution:**
- Must run script as administrator
- Right-click → "Run as administrator"

### App Still Not in Add/Remove Programs

**Check:**
1. Registry key exists: `reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield"`
2. DisplayName value is set
3. Restart Settings app (close and reopen)

### Registry Entry Shows but Uninstall Fails

**Problem:** `uninstall.bat` not in installation directory

**Solution:**
```cmd
copy uninstall.bat "C:\Program Files\CyberShield\uninstall.bat"
```

## Standards Compliance

This implementation follows Microsoft's Uninstall Registry Key guidelines:
- https://learn.microsoft.com/en-us/windows/win32/msi/uninstall-registry-key

Matches behavior of professional MSI installers like:
- Visual Studio Code
- Git for Windows
- Python
- Other mainstream applications

## Files Modified

| File | Purpose |
|------|---------|
| `install.bat` | Added registry creation (Step 6/7) |
| `uninstall.bat` | Added registry removal (Step 5/6) |
| `register_installed_app.bat` | New: Fix existing installations |
| `docs/desktop/REGISTRY_FIX.md` | This documentation |

## Summary

✅ Install.bat now registers app in Windows  
✅ Uninstall.bat now removes registry entries  
✅ Apps appear in Settings > Installed apps  
✅ Uninstall works through Windows interface  
✅ Follows Microsoft standards  
✅ Quick fix available for existing installations  

The application now behaves like a professionally installed Windows application.

---

**Last Updated:** December 2026
