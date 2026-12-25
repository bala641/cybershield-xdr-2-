# CyberShield XDR - Automated Installation Guide

## Overview

The installer now supports three modes for different deployment scenarios:

| Mode | File | Prompts | Desktop Shortcut | Use Case |
|------|------|---------|------------------|----------|
| **Interactive** | `install.bat` | Yes | Ask user | Manual installation |
| **Silent** | `install.bat /silent` or `install_silent.bat` | No | No | Scripted deployment |
| **Auto** | `install.bat /auto` or `install_auto.bat` | No | Yes | Full automated setup |

---

## Installation Modes

### 1. Interactive Mode (Default)

**Usage:**
```batch
install.bat
```

**Behavior:**
- ✅ Asks for Npcap installation
- ✅ Asks to create desktop shortcut
- ✅ Asks to launch after install
- ✅ Pauses at errors
- ✅ Pauses at completion

**Best for:** Manual user installation

---

### 2. Silent Mode

**Usage:**
```batch
# Method 1: Command line flag
install.bat /silent

# Method 2: Dedicated script
install_silent.bat

# Method 3: Alternative flag
install.bat /S
```

**Behavior:**
- ❌ No prompts
- ❌ No desktop shortcut
- ✅ Start Menu shortcut
- ❌ No auto-launch
- ❌ No pause on completion
- ⚠️ Pauses only on critical errors

**Best for:**
- Group Policy deployment
- SCCM/Intune installations
- PowerShell remote execution
- Batch scripts

---

### 3. Auto Mode (Automated Full Install)

**Usage:**
```batch
# Method 1: Command line flag
install.bat /auto

# Method 2: Dedicated script
install_auto.bat
```

**Behavior:**
- ❌ No prompts
- ✅ Desktop shortcut
- ✅ Start Menu shortcut
- ❌ No auto-launch
- ❌ No pause on completion
- ⚠️ Pauses only on critical errors

**Best for:**
- Welcome/onboarding automation
- Developer setup scripts
- Full automated deployment with shortcuts

---

## Deployment Scenarios

### Scenario 1: Enterprise Group Policy

**Goal:** Deploy to 100+ workstations silently

**Script:**
```batch
@echo off
REM Deploy CyberShield XDR silently via GPO

REM Mount network share with installer
net use Z: \\fileserver\CyberShieldInstaller /persistent:no

REM Run silent installer
Z:\install.bat /silent

REM Check exit code
if %ERRORLEVEL% EQU 0 (
    echo Installation successful
    exit /b 0
) else (
    echo Installation failed with code %ERRORLEVEL%
    exit /b %ERRORLEVEL%
)
```

**Result:** Installed with Start Menu shortcut, no user interaction

---

### Scenario 2: PowerShell Remote Deployment

**Goal:** Deploy to multiple machines remotely

**Script:**
```powershell
# Install CyberShield XDR on remote computers

$computers = @("PC001", "PC002", "PC003")
$installerPath = "\\fileserver\CyberShieldInstaller"

foreach ($computer in $computers) {
    Write-Host "Installing on $computer..."
    
    Invoke-Command -ComputerName $computer -ScriptBlock {
        param($path)
        
        # Copy installer locally
        Copy-Item "$path\*" -Destination "C:\Temp\CyberShield" -Recurse -Force
        
        # Run silent install
        Start-Process -FilePath "C:\Temp\CyberShield\install.bat" `
                      -ArgumentList "/silent" `
                      -Wait `
                      -Verb RunAs
        
        # Cleanup
        Remove-Item "C:\Temp\CyberShield" -Recurse -Force
        
    } -ArgumentList $installerPath
    
    Write-Host "✓ Completed: $computer"
}
```

**Result:** Silently deployed to all computers

---

### Scenario 3: User Onboarding Script

**Goal:** New employee setup with full experience

**Script:**
```batch
@echo off
REM New Employee Workstation Setup

echo =========================================
echo Welcome to %COMPANY_NAME%
echo Setting up your workstation...
echo =========================================
echo.

REM Install CyberShield with all shortcuts
echo Installing CyberShield XDR...
\\fileserver\Software\CyberShield\install.bat /auto

if %ERRORLEVEL% EQU 0 (
    echo ✓ CyberShield XDR installed
) else (
    echo ✗ CyberShield installation failed
)

REM Continue with other software...
echo.
echo Workstation setup complete!
pause
```

**Result:** Full installation with desktop shortcut, no prompts

---

### Scenario 4: Chocolatey Package

**Goal:** Package for Chocolatey deployment

**chocolateyInstall.ps1:**
```powershell
$ErrorActionPreference = 'Stop'

$packageName = 'cybershield-xdr'
$toolsDir = "$(Split-Path -parent $MyInvocation.MyCommand.Definition)"
$installerPath = Join-Path $toolsDir 'install.bat'

# Run silent installer
$processArgs = @{
    FilePath = $installerPath
    ArgumentList = '/silent'
    Wait = $true
    PassThru = $true
    Verb = 'RunAs'
}

$process = Start-Process @processArgs
$exitCode = $process.ExitCode

if ($exitCode -ne 0) {
    throw "Installation failed with exit code $exitCode"
}

Write-Host "CyberShield XDR installed successfully" -ForegroundColor Green
```

**Result:** Integrates with Chocolatey package manager

---

## Exit Codes

| Code | Meaning | Action |
|------|---------|--------|
| 0 | Success | Installation completed |
| 1 | Admin rights required | Run as administrator |
| 1 | Build not found | Run build.bat first |
| 1 | Copy failed | Check permissions/disk space |

**Check exit code:**
```batch
install.bat /silent
if %ERRORLEVEL% EQU 0 (
    echo Success
) else (
    echo Failed: %ERRORLEVEL%
)
```

---

## Verification

### Check Installation Succeeded

**Method 1: File exists**
```batch
if exist "C:\Program Files\CyberShield\CyberShield.exe" (
    echo Installed
) else (
    echo Not installed
)
```

**Method 2: Registry key**
```batch
reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield" >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    echo Registered
) else (
    echo Not registered
)
```

**Method 3: PowerShell**
```powershell
Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield" `
    -Name DisplayName -ErrorAction SilentlyContinue
```

---

## Logging

### Enable Logging for Silent Installs

**Option 1: Redirect to file**
```batch
install.bat /silent > install_log.txt 2>&1
```

**Option 2: Tee output**
```batch
install.bat /silent 2>&1 | tee install_log.txt
```

**Option 3: PowerShell with logging**
```powershell
& "install.bat" "/silent" *>&1 | Tee-Object -FilePath "install_log.txt"
```

### Log Analysis

**Success indicators:**
- "Installation complete!"
- "Registered in Add/Remove Programs"
- Exit code 0

**Failure indicators:**
- "ERROR:" messages
- "Failed to copy files"
- Exit code 1

---

## Network Deployment Best Practices

### 1. Pre-flight Checks

```batch
@echo off
REM Pre-installation checks

REM Check OS version
ver | findstr /i "10\. 11\." >nul || (
    echo ERROR: Windows 10/11 required
    exit /b 1
)

REM Check free disk space (require 500 MB)
for /f "tokens=3" %%a in ('dir C:\ ^| find "bytes free"') do set FREE=%%a
if %FREE% LSS 500000000 (
    echo ERROR: Insufficient disk space
    exit /b 1
)

REM Check if already installed
if exist "C:\Program Files\CyberShield" (
    echo Already installed, skipping
    exit /b 0
)

REM Proceed with installation
install.bat /silent
```

### 2. Post-installation Validation

```batch
@echo off
REM Validate installation

set "INSTALL_DIR=C:\Program Files\CyberShield"

REM Check executable
if not exist "%INSTALL_DIR%\CyberShield.exe" (
    echo FAIL: Executable not found
    exit /b 1
)

REM Check shortcuts
if not exist "%APPDATA%\Microsoft\Windows\Start Menu\Programs\CyberShield XDR.lnk" (
    echo WARN: Start menu shortcut missing
)

REM Check registry
reg query "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield" >nul 2>&1
if errorlevel 1 (
    echo FAIL: Not registered in Windows
    exit /b 1
)

echo SUCCESS: Installation validated
exit /b 0
```

### 3. Rollback on Failure

```batch
@echo off
REM Install with rollback

REM Attempt installation
install.bat /silent
set INSTALL_RESULT=%ERRORLEVEL%

if %INSTALL_RESULT% NEQ 0 (
    echo Installation failed, rolling back...
    
    REM Run uninstaller if partially installed
    if exist "C:\Program Files\CyberShield\uninstall.bat" (
        call "C:\Program Files\CyberShield\uninstall.bat" /silent
    )
    
    REM Manual cleanup if needed
    rmdir /S /Q "C:\Program Files\CyberShield" 2>nul
    reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield" /f 2>nul
    
    echo Rollback complete
    exit /b 1
)

echo Installation successful
exit /b 0
```

---

## Troubleshooting Automated Installs

### Installation Hangs

**Cause:** Interactive prompt in silent mode

**Solution:** Ensure using `/silent` or `/auto` flag

```batch
# Wrong - will hang
install.bat

# Right - automated
install.bat /silent
```

### Desktop Shortcut Not Created in Auto Mode

**Cause:** Using `/silent` instead of `/auto`

**Solution:**
```batch
# Silent mode: No desktop shortcut
install.bat /silent

# Auto mode: Desktop shortcut included
install.bat /auto
```

### Installation Succeeds but Not in Add/Remove Programs

**Cause:** Registry entries failed to create

**Solution:** Run registry fix
```batch
register_installed_app.bat
```

### Exit Code is 1 but No Error Message

**Cause:** Running without admin rights

**Solution:** Use RunAs or elevate privileges
```batch
# PowerShell elevation
Start-Process "install.bat" -ArgumentList "/silent" -Verb RunAs -Wait

# Or runas command
runas /user:Administrator "install.bat /silent"
```

---

## Silent Uninstall

The uninstaller also supports silent mode:

```batch
# Silent uninstall (keeps data)
"C:\Program Files\CyberShield\uninstall.bat" /silent

# Silent uninstall (remove all data)
"C:\Program Files\CyberShield\uninstall.bat" /silent /removedata
```

See: [Uninstall Documentation](DESKTOP_APP_GUIDE.md#uninstallation)

---

## Summary

✅ **Three installation modes** for different scenarios  
✅ **No user interaction required** in silent/auto modes  
✅ **Exit codes** for automation error handling  
✅ **Logging support** for troubleshooting  
✅ **Enterprise-ready** for Group Policy and SCCM  
✅ **PowerShell integration** for remote deployment  
✅ **Pre/post validation** scripts included  
✅ **Rollback support** for failed installations  

The installer is now fully automated and enterprise-ready.

---

**Last Updated:** December 2026
