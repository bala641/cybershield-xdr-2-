# CyberShield XDR - Desktop Application Guide

**Version:** 1.0.0  
**Platform:** Windows 10/11 (x64)  
**Last Updated:** December 2026

---

## Table of Contents

1. [Overview](#overview)
2. [Quick Start](#quick-start)
3. [Installation](#installation)
4. [Running the Application](#running-the-application)
5. [Uninstallation](#uninstallation)
6. [Troubleshooting](#troubleshooting)
7. [Building from Source](#building-from-source)
8. [Technical Details](#technical-details)

---

## Overview

CyberShield XDR is a Windows desktop application that provides:

- ✅ Real-time security monitoring with CVE-aware threat detection
- ✅ Interactive dashboard with auto-login (pywebview window)
- ✅ Alert notifications for detected threats
- ✅ CSV export of security events
- ✅ Demo mode for safe testing without admin rights
- ✅ Live mode for actual network monitoring (requires Npcap)

**Key Features:**
- Single EXE application (no Python required for end users)
- Automatic one-time login (no manual token entry)
- Secure CSRF protection and session management
- Professional UI with custom logo

---

## Quick Start

### For End Users (Pre-built EXE)

1. **Download** the application package
2. **Run** `install.bat` as administrator
3. **Launch** from Desktop or Start Menu shortcut
4. Dashboard opens automatically in demo mode

### For Developers

```bash
# Clone and setup
cd cybershield-xdr
python -m pip install -r requirements.txt

# Run from source
python cybershield_app.py --demo

# Build EXE
.\build.bat
```

---

## Installation

### Prerequisites

- **Operating System:** Windows 10 or Windows 11 (64-bit)
- **Administrator Rights:** Required for installation
- **Npcap** (optional): For live network monitoring
  - Download from: https://npcap.com/#download
  - Demo mode works without Npcap

### Installation Steps

1. **Extract** the application package to a folder

2. **Right-click** `install.bat` → **Run as administrator**

3. The installer will:
   - ✓ Check system prerequisites
   - ✓ Check for Npcap (optional)
   - ✓ Copy files to `C:\Program Files\CyberShield\`
   - ✓ Create data directory at `C:\ProgramData\CyberShield\`
   - ✓ Create Desktop shortcut (if chosen)
   - ✓ Create Start Menu shortcut
   - ✓ Register in Windows Add/Remove Programs

4. **Launch** the application when prompted

### Installation Locations

| Item | Location |
|------|----------|
| Application | `C:\Program Files\CyberShield\` |
| Data & Logs | `C:\ProgramData\CyberShield\` |
| Desktop Shortcut | `%USERPROFILE%\Desktop\CyberShield XDR.lnk` |
| Start Menu | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\` |
| Registry Key | `HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield` |

---

## Running the Application

### Method 1: Using Shortcuts

**Desktop Shortcut:**
- Double-click "CyberShield XDR" on your desktop
- Runs in demo mode automatically

**Start Menu:**
- Press Windows key
- Type "CyberShield"
- Click "CyberShield XDR"

### Method 2: Direct Execution

**Demo Mode (Recommended for testing):**
```cmd
"C:\Program Files\CyberShield\CyberShield.exe" --demo
```

**Live Mode (Requires Admin):**
```cmd
# Right-click CyberShield.exe → Run as administrator
"C:\Program Files\CyberShield\CyberShield.exe"
```

### Method 3: From Project Directory

```cmd
# Quick launcher
.\RUN_ME.bat

# Or manually
cd dist\CyberShield
.\CyberShield.exe --demo
```

### Application Modes

| Mode | Command | Admin Required | Description |
|------|---------|----------------|-------------|
| **Demo** | `--demo` | No | Simulated events, safe for testing |
| **Live** | (default) | Yes | Real network monitoring, requires Npcap |

---

## Uninstallation

### Method 1: Windows Settings (Recommended)

1. Open **Settings** (Win + I)
2. Go to **Apps** → **Installed apps**
3. Search for **"CyberShield XDR"**
4. Click the **three dots (...)** → **Uninstall**
5. Confirm and follow prompts

### Method 2: Uninstall Script

1. Navigate to `C:\Program Files\CyberShield\`
2. Right-click `uninstall.bat` → **Run as administrator**
3. Choose whether to keep or delete data files

### Method 3: Manual Removal

```cmd
# As administrator:

# Stop any running processes
taskkill /F /IM CyberShield.exe

# Remove application files
rmdir /S /Q "C:\Program Files\CyberShield"

# Remove shortcuts
del "%USERPROFILE%\Desktop\CyberShield XDR.lnk"
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\CyberShield XDR.lnk"

# Remove data (optional)
rmdir /S /Q "C:\ProgramData\CyberShield"

# Remove registry entry
reg delete "HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\CyberShield" /f
```

---

## Troubleshooting

### App Not in Add/Remove Programs

**Problem:** Installed the app but it doesn't appear in Windows Settings.

**Solution:**
1. Right-click `register_installed_app.bat` → Run as administrator
2. This adds the missing registry entries
3. Verify: Settings → Apps → Search "CyberShield"

See: `docs/desktop/REGISTRY_FIX.md` for details

### Login Error: "AuthManager has no attribute 'one_time_link'"

**Problem:** Old build with incorrect auth method.

**Solution:**
1. Rebuild the application: `.\build.bat`
2. The launcher now uses the correct `/api/login-code` endpoint

See: `docs/desktop/AUTH_FIX.md` for details

### Dashboard Window Not Opening

**Problem:** Application starts but dashboard doesn't appear.

**Checklist:**
- ✓ Check if Flask server started (look for "Dashboard: Starting...")
- ✓ Verify pywebview is installed: `pip list | findstr pywebview`
- ✓ Check for port conflicts (port 5000)
- ✓ Review error messages in console output

**Solution:**
```bash
# Run from source to see detailed errors
python cybershield_app.py --demo
```

### Icon Not Showing

**Problem:** Application or window doesn't display the logo.

**Solution:**
```cmd
# Copy icons to dist folder
python copy_icons.py

# Or rebuild
.\build.bat
```

See: `docs/desktop/LOGO.md` for details

### Npcap Warning During Installation

**Problem:** Installer warns that Npcap is not detected.

**Impact:** Live network monitoring won't work (demo mode works fine)

**Solution:**
1. Download Npcap: https://npcap.com/#download
2. Run installer as administrator
3. Use default settings
4. Restart CyberShield if already running

---

## Building from Source

### Requirements

- **Python:** 3.11 or 3.12
- **Git:** For cloning repository
- **Admin Rights:** For testing installation

### Build Steps

```bash
# 1. Clone repository
git clone <repository-url>
cd cybershield-xdr

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run tests (optional)
python -m pytest tests/ -q

# 5. Test from source
python cybershield_app.py --demo

# 6. Build EXE
.\build.bat

# 7. Test built EXE
cd dist\CyberShield
.\CyberShield.exe --demo

# 8. Install (optional)
cd ..\..
.\install.bat
```

### Build Outputs

| File | Location | Description |
|------|----------|-------------|
| Executable | `dist\CyberShield\CyberShield.exe` | Main application |
| Dependencies | `dist\CyberShield\_internal\` | Python libraries and DLLs |
| Icons | `dist\CyberShield\icon.*` | Logo files |
| Spec File | `CyberShield.spec` | PyInstaller configuration |

### Build Script Options

```batch
# Standard build
.\build.bat

# View build log
type build_log_icon.txt

# Clean and rebuild
rmdir /S /Q build dist
.\build.bat
```

---

## Technical Details

### Architecture

```
cybershield_app.py (Main Entry Point)
├── Flask Server (Background Thread)
│   ├── Dashboard Web App
│   ├── Auth & CSRF Protection
│   └── API Endpoints
├── pywebview Window (Main Thread)
│   ├── Auto-Login Flow
│   └── Dashboard Display
├── Detection Engine
│   ├── Event Processing
│   ├── CVE Intelligence
│   └── Risk Scoring
└── Alert Window (Tkinter)
    └── Threat Notifications
```

### Auto-Login Flow

1. Application generates or loads master token from `C:\ProgramData\CyberShield\.token`
2. Requests one-time login code from Flask server via secure headers
3. Opens pywebview window with login URL containing the code
4. Dashboard validates code, creates session, and redirects to main page
5. Code is single-use and expires after 60 seconds

**Security Features:**
- Master token never appears in URL or logs
- One-time codes prevent replay attacks
- CSRF tokens protect state-changing operations
- Session cookies are HTTP-only and secure

### Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Application Framework | Python 3.12 | Core logic |
| Web Framework | Flask | Dashboard backend |
| UI Window | pywebview | Native window for dashboard |
| Alerts | tkinter | Notification windows |
| Packaging | PyInstaller | EXE creation |
| Network Capture | scapy + Npcap | Packet analysis |
| Database | SQLite | Event storage |
| Testing | pytest | Test suite |

### File Structure

```
cybershield-xdr/
├── cybershield_app.py          # Main entry point (desktop app)
├── main.py                     # CLI entry point
├── config.py                   # Configuration
├── requirements.txt            # Python dependencies
├── build.bat                   # Build script
├── install.bat                 # Installer
├── uninstall.bat               # Uninstaller
├── register_installed_app.bat  # Registry fix
├── RUN_ME.bat                  # Quick launcher
├── icon.png / icon.ico         # Application logo
├── cybershield/                # Main package
│   ├── auth.py                 # Authentication
│   ├── database.py             # SQLite wrapper
│   ├── engine.py               # Detection engine
│   ├── correlation.py          # Event correlation
│   ├── risk.py                 # Risk scoring
│   ├── response.py             # Automated response
│   ├── simulator.py            # Demo mode
│   ├── paths.py                # Path helpers
│   ├── dashboard/              # Web dashboard
│   │   ├── app.py              # Flask application
│   │   └── templates/          # HTML templates
│   ├── sensors/                # Data collectors
│   │   ├── network_sensor.py
│   │   ├── system_sensor.py
│   │   └── software.py
│   └── cve/                    # CVE intelligence
│       └── lookup.py
├── tests/                      # Test suite
├── data/                       # Sample data
├── docs/                       # Documentation
│   └── desktop/                # Desktop app docs
└── dist/                       # Built application
    └── CyberShield/
        ├── CyberShield.exe
        └── _internal/
```

### Database Schema

**events** table:
- id, ts (timestamp), domain, kind, source
- level (info/warning/critical), risk (0-10)
- enrichment (JSON), software (JSON), cves (JSON)
- action, action_detail

**actions** table:
- id, event_id, ts, action_type, detail
- success, error

---

## Additional Documentation

| Document | Purpose |
|----------|---------|
| `README.md` | Project overview and CLI usage |
| `docs/desktop/AUTH_FIX.md` | Auto-login implementation details |
| `docs/desktop/REGISTRY_FIX.md` | Windows registration fix |
| `docs/desktop/LOGO.md` | Icon integration guide |
| `IMPLEMENTATION_SUMMARY.md` | Development history |

---

## Support

For issues or questions:
1. Check the troubleshooting section above
2. Review documentation in `docs/desktop/`
3. Run tests: `python -m pytest tests/ -v`
4. Check logs: `C:\ProgramData\CyberShield\logs\`

---

## License

See LICENSE file for details.

---

**End of Desktop Application Guide**
