# CyberShield XDR - Windows Desktop Application Implementation Plan

**Project Goal:** Transform CyberShield XDR into a complete Windows desktop security monitoring application with real-time monitoring, native UI, notifications, installer, and EXE packaging.

---

## Current Status: Recovery Complete ✅

**Core Engine:** Fully operational
- ✅ Network monitoring (Scapy-based)
- ✅ Host/process monitoring (psutil-based)
- ✅ Event correlation (30s window)
- ✅ CVE intelligence (NVD/EPSS/KEV)
- ✅ Risk scoring (weighted formula)
- ✅ Response engine (dry-run safe)
- ✅ SQLite database
- ✅ Flask dashboard (web-based)
- ✅ Authentication & CSRF protection

**Tests:** 117+ passing (125 total, 5 macOS-specific failures expected on Windows)

---

## Implementation Phases

### PHASE 1: Desktop UI Foundation

#### Objective
Replace web-based dashboard with native Windows desktop application using PySide6 (Qt for Python).

#### Why PySide6?
- **Official Qt bindings** for Python
- **Native Windows look and feel** (Windows 11 styling)
- **Rich widget library** for security dashboards
- **Thread-safe** signal/slot mechanism for real-time updates
- **Mature** and actively maintained
- **LGPL license** compatible with our open-source project

#### Components to Build

**1.1 Main Window (`cybershield/desktop/main_window.py`)**
```python
class CyberShieldMainWindow(QMainWindow):
    - Status bar with monitoring indicator
    - Menu bar (File, View, Actions, Help)
    - Tab widget:
      * Dashboard tab
      * Incidents tab
      * Network Activity tab
      * Process Monitor tab
      * Settings tab
```

**1.2 Dashboard Tab (`cybershield/desktop/widgets/dashboard.py`)**
```python
class DashboardWidget(QWidget):
    - Live statistics cards:
      * Total incidents
      * Critical/High/Medium/Low counts
      * Network packets monitored
      * Processes monitored
      * Active blocks
    - Recent incidents list (last 10)
    - Risk score gauge
    - Monitoring status indicator
```

**1.3 Incidents Tab (`cybershield/desktop/widgets/incidents.py`)**
```python
class IncidentsWidget(QWidget):
    - Incident table (QTableView):
      * Timestamp
      * Type
      * Source
      * Risk Score
      * Status
    - Filter controls (severity, type, date range)
    - Detail panel (selected incident)
    - Action buttons (Block IP, Kill Process, Ignore)
```

**1.4 Network Activity Tab (`cybershield/desktop/widgets/network.py`)**
```python
class NetworkActivityWidget(QWidget):
    - Real-time connection table
    - Protocol filter
    - Port scan visualization
    - Traffic rate chart
```

**1.5 Process Monitor Tab (`cybershield/desktop/widgets/processes.py`)**
```python
class ProcessMonitorWidget(QWidget):
    - Running processes table
    - CPU usage chart
    - Suspicious process highlighter
    - Allowlist management
```

**1.6 Settings Tab (`cybershield/desktop/widgets/settings.py`)**
```python
class SettingsWidget(QWidget):
    - Detection thresholds
    - Notification preferences
    - Monitoring interface selection
    - Dry-run toggle
    - Database path
    - Log level
```

#### Technical Requirements

**Thread Architecture:**
- **Main Thread:** Qt UI event loop
- **Monitor Thread:** Engine.run() in background
- **Update Thread:** Periodic database polling for UI updates

**Signal/Slot Communication:**
```python
class EngineSignals(QObject):
    incident_detected = Signal(dict)  # New incident
    status_updated = Signal(dict)      # Status change
    error_occurred = Signal(str)       # Error message
```

**Database Polling:**
- Poll database every 2 seconds for new incidents
- Use QTimer for non-blocking updates
- Display most recent 100 incidents in tables

#### Files to Create

```
cybershield/desktop/
├── __init__.py
├── main_window.py          # Main application window
├── engine_thread.py        # Background monitoring thread
├── database_poller.py      # Database polling for UI updates
├── signals.py              # Qt signals for thread communication
├── widgets/
│   ├── __init__.py
│   ├── dashboard.py        # Statistics dashboard
│   ├── incidents.py        # Incident list and details
│   ├── network.py          # Network activity monitor
│   ├── processes.py        # Process monitor
│   ├── settings.py         # Configuration panel
│   └── dialogs.py          # Confirmation dialogs
├── resources/
│   ├── icons/              # Application icons
│   └── styles/             # QSS stylesheets
└── utils/
    ├── formatters.py       # Data formatting utilities
    └── validators.py       # Input validation

```

#### Dependencies to Add

```txt
PySide6>=6.6.0
PySide6-Addons>=6.6.0
```

---

### PHASE 2: Windows Notifications

#### Objective
Implement native Windows 10/11 toast notifications for critical security events.

#### Technology Choice

**Windows 10/11:** Use `win10toast` or `winotify` for native toast notifications
- **Fallback:** PySide6 QSystemTrayIcon with balloon tips

#### Notification Strategy

**Alert Levels:**
- **Critical** (risk >= 0.8): Immediate notification
- **High** (risk >= 0.6): Notification after 10s delay
- **Medium** (risk >= 0.4): Notification after 60s delay (grouped)
- **Low** (risk < 0.4): No notification (dashboard only)

**Notification Throttling:**
- Maximum 1 notification per 10 seconds
- Group similar incidents: "Port scan detected (3 times from 192.168.1.100)"
- Mute button: Disable notifications for 1 hour

**Notification Actions:**
- Click: Open CyberShield and show incident details
- Dismiss: Mark as acknowledged

#### Components to Build

**2.1 Notification Manager (`cybershield/desktop/notifications.py`)**
```python
class NotificationManager:
    def notify_incident(incident: dict) -> None
    def group_similar(incidents: list) -> list
    def is_throttled() -> bool
    def mute_for(minutes: int) -> None
```

**2.2 Notification Queue (`cybershield/desktop/notification_queue.py`)**
```python
class NotificationQueue:
    - Priority queue for incidents
    - Deduplication logic
    - Rate limiting
```

#### Files to Create

```
cybershield/desktop/
├── notifications.py         # Windows notification manager
├── notification_queue.py    # Notification queueing/throttling
└── notification_formatter.py # Format incident data for display
```

#### Dependencies to Add

```txt
winotify>=1.1.0  # Windows 10/11 toast notifications
```

---

### PHASE 3: System Tray Integration

#### Objective
Run CyberShield in background with system tray icon and controls.

#### System Tray Features

**Icon States:**
- 🟢 Green: Monitoring active, no threats
- 🟡 Yellow: Monitoring active, medium threats detected
- 🔴 Red: Monitoring active, critical threats detected
- ⚫ Gray: Monitoring paused

**Context Menu:**
```
├── 📊 Open Dashboard
├── ▶️  Start Monitoring
├── ⏸️  Pause Monitoring
├── 🔔 Mute Notifications (1 hour)
├── ⚙️  Settings
├── ───────────────
└── ❌ Exit CyberShield
```

**Behavior:**
- Clicking tray icon: Toggle main window visibility
- Closing main window: Minimize to tray (don't exit)
- Exit only via tray menu

#### Components to Build

**3.1 System Tray (`cybershield/desktop/system_tray.py`)**
```python
class CyberShieldTray(QSystemTrayIcon):
    - Icon state management
    - Context menu
    - Balloon tip notifications (fallback)
    - Window show/hide control
```

#### Files to Create

```
cybershield/desktop/
├── system_tray.py          # System tray manager
└── tray_menu.py            # Context menu builder
```

---

### PHASE 4: Background Service Architecture

#### Objective
Enable CyberShield to run as a background service with startup registration.

#### Architecture Decision

**Approach:** User-session application (NOT a Windows Service)

**Why?**
- Windows Services cannot show UI/notifications in user session
- Running as user application avoids permission issues
- Easier installation (no admin required for startup)
- Can still monitor network/processes with appropriate permissions

**Startup Registration:**
- Add shortcut to: `shell:startup` folder
- Registry entry: `HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run`
- User can disable via Task Manager > Startup tab

#### Components to Build

**4.1 Startup Manager (`cybershield/desktop/startup.py`)**
```python
class StartupManager:
    @staticmethod
    def register_startup() -> bool
    
    @staticmethod
    def unregister_startup() -> bool
    
    @staticmethod
    def is_registered() -> bool
```

**4.2 Application Lifecycle (`cybershield/desktop/lifecycle.py`)**
```python
class AppLifecycle:
    - Single instance check (prevent multiple instances)
    - Graceful shutdown handling
    - Crash recovery
```

#### Files to Create

```
cybershield/desktop/
├── startup.py              # Windows startup registration
├── lifecycle.py            # Application lifecycle management
└── single_instance.py      # Prevent multiple instances
```

---

### PHASE 5: Packaging & Installation

#### Objective
Create distributable Windows application with one-click installer.

#### PyInstaller Configuration

**Main Executable:** `CyberShield.exe`
- Entry point: `cybershield/desktop/main.py`
- Windowed mode (no console)
- Icon: `assets/cybershield.ico`
- Include all dependencies

**Build Script** (`build.bat`):
```batch
@echo off
pyinstaller ^
    --name=CyberShield ^
    --windowed ^
    --onedir ^
    --icon=assets/cybershield.ico ^
    --add-data="cybershield/dashboard/templates;cybershield/dashboard/templates" ^
    --add-data="data;data" ^
    --add-data="assets;assets" ^
    --hidden-import=cybershield ^
    --hidden-import=scapy ^
    --hidden-import=PySide6 ^
    cybershield/desktop/main.py

echo Build complete: dist/CyberShield/CyberShield.exe
```

#### Installer Script (`install.bat`)

```batch
@echo off
echo ========================================
echo CyberShield XDR Installer
echo ========================================
echo.

REM Check Windows version
ver | findstr /i "10\." > nul
if errorlevel 1 (
    ver | findstr /i "11\." > nul
    if errorlevel 1 (
        echo ERROR: Windows 10 or 11 required
        pause
        exit /b 1
    )
)

REM Check Python
python --version > nul 2>&1
if errorlevel 1 (
    echo Python not found. Installing Python 3.12...
    REM Download and install Python
    powershell -Command "Invoke-WebRequest -Uri https://www.python.org/ftp/python/3.12.0/python-3.12.0-amd64.exe -OutFile python-installer.exe"
    python-installer.exe /quiet InstallAllUsers=0 PrependPath=1
    del python-installer.exe
)

REM Check Npcap
sc query npcap > nul 2>&1
if errorlevel 1 (
    echo Npcap not found. Required for network monitoring.
    echo Please install from: https://npcap.com/#download
    echo.
    set /p install_npcap="Download and install Npcap now? (y/n): "
    if /i "%install_npcap%"=="y" (
        start https://npcap.com/#download
        pause
    )
)

REM Create directories
echo Creating directories...
if not exist "%PROGRAMDATA%\CyberShield" mkdir "%PROGRAMDATA%\CyberShield"
if not exist "%PROGRAMDATA%\CyberShield\logs" mkdir "%PROGRAMDATA%\CyberShield\logs"

REM Install from dist (if EXE exists) or build from source
if exist "dist\CyberShield\CyberShield.exe" (
    echo Installing from build...
    xcopy /E /I /Y "dist\CyberShield" "%PROGRAMFILES%\CyberShield"
) else (
    echo Building from source...
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
    python -m pip install PySide6 winotify pyinstaller
    call build.bat
    xcopy /E /I /Y "dist\CyberShield" "%PROGRAMFILES%\CyberShield"
)

REM Create Start Menu shortcut
echo Creating Start Menu shortcut...
powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%APPDATA%\Microsoft\Windows\Start Menu\Programs\CyberShield XDR.lnk'); $Shortcut.TargetPath = '%PROGRAMFILES%\CyberShield\CyberShield.exe'; $Shortcut.Save()"

REM Create Desktop shortcut
set /p desktop_shortcut="Create Desktop shortcut? (y/n): "
if /i "%desktop_shortcut%"=="y" (
    powershell -Command "$WshShell = New-Object -ComObject WScript.Shell; $Shortcut = $WshShell.CreateShortcut('%USERPROFILE%\Desktop\CyberShield XDR.lnk'); $Shortcut.TargetPath = '%PROGRAMFILES%\CyberShield\CyberShield.exe'; $Shortcut.Save()"
)

REM Ask about startup
set /p enable_startup="Start CyberShield automatically with Windows? (y/n): "
if /i "%enable_startup%"=="y" (
    reg add "HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run" /v "CyberShield" /t REG_SZ /d "\"%PROGRAMFILES%\CyberShield\CyberShield.exe\" --minimized" /f
)

echo.
echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo CyberShield XDR has been installed.
echo.
echo Start from: Start Menu > CyberShield XDR
echo Data stored in: %PROGRAMDATA%\CyberShield
echo.
set /p launch_now="Launch CyberShield now? (y/n): "
if /i "%launch_now%"=="y" (
    start "" "%PROGRAMFILES%\CyberShield\CyberShield.exe"
)

pause
```

#### Uninstaller Script (`uninstall.bat`)

```batch
@echo off
echo ========================================
echo CyberShield XDR Uninstaller
echo ========================================
echo.

REM Stop application if running
taskkill /F /IM CyberShield.exe > nul 2>&1

REM Remove startup entry
reg delete "HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Run" /v "CyberShield" /f > nul 2>&1

REM Remove shortcuts
del "%APPDATA%\Microsoft\Windows\Start Menu\Programs\CyberShield XDR.lnk" > nul 2>&1
del "%USERPROFILE%\Desktop\CyberShield XDR.lnk" > nul 2>&1

REM Ask about data
set /p delete_data="Delete application data and logs? (y/n): "
if /i "%delete_data%"=="y" (
    rmdir /S /Q "%PROGRAMDATA%\CyberShield"
) else (
    echo Database and logs preserved in: %PROGRAMDATA%\CyberShield
)

REM Remove program files
rmdir /S /Q "%PROGRAMFILES%\CyberShield"

echo.
echo Uninstall complete!
pause
```

#### Files to Create

```
installer/
├── build.bat               # PyInstaller build script
├── install.bat             # One-click installer
├── uninstall.bat           # Uninstaller
├── build_installer.iss     # Inno Setup script (optional advanced installer)
└── requirements-frozen.txt # Pinned dependency versions
```

---

### PHASE 6: Testing & Validation

#### Desktop Application Tests

**Unit Tests:**
- Settings persistence
- Notification throttling
- Startup registration
- Single instance enforcement

**Integration Tests:**
- Engine <-> UI communication
- Database polling
- Notification display
- System tray interaction

**Manual Testing:**
- Install on clean Windows 10/11 VM
- Test all UI tabs
- Trigger simulated attacks
- Verify notifications
- Test startup behavior
- Uninstall cleanly

#### Test Files to Create

```
tests/desktop/
├── test_main_window.py
├── test_notifications.py
├── test_system_tray.py
├── test_startup.py
└── test_packaging.py
```

---

## Implementation Schedule

### Week 1: Desktop UI Foundation
- Day 1-2: Set up PySide6, create main window skeleton
- Day 3-4: Build dashboard tab with live statistics
- Day 5-6: Build incidents tab with table view
- Day 7: Build network/process monitor tabs

### Week 2: Real-time Updates & Notifications
- Day 1-2: Implement database poller and signal/slot architecture
- Day 3-4: Connect engine to UI with background thread
- Day 5-6: Implement Windows notifications
- Day 7: Implement notification throttling and grouping

### Week 3: System Tray & Background Operation
- Day 1-2: Implement system tray with context menu
- Day 3-4: Implement minimize-to-tray behavior
- Day 5-6: Implement startup registration
- Day 7: Test background operation

### Week 4: Packaging & Installation
- Day 1-2: Create PyInstaller build script
- Day 3-4: Create install.bat and uninstall.bat
- Day 5-6: Test installation on clean VMs
- Day 7: Final testing and bug fixes

---

## Success Criteria

### Desktop Application
✅ Native Windows application (not web-based)
✅ Real-time monitoring without page refresh
✅ Incident table with filter/search
✅ Click incident to view details
✅ Response actions (Block IP, Kill Process)
✅ Settings panel for configuration

### Notifications
✅ Windows 10/11 toast notifications
✅ Click notification to view incident
✅ Notification throttling (max 1 per 10s)
✅ Grouped similar incidents
✅ Mute for 1 hour option

### System Tray
✅ Tray icon with status indicator
✅ Context menu with controls
✅ Minimize to tray (not exit)
✅ Start/Pause monitoring from tray

### Background Operation
✅ Runs in background after window close
✅ Optional startup with Windows
✅ Single instance enforcement
✅ Graceful shutdown

### Installation
✅ One-click install.bat
✅ Automatic Npcap check/prompt
✅ Start Menu shortcut
✅ Optional Desktop shortcut
✅ Optional startup registration
✅ Clean uninstall.bat

### Packaging
✅ Standalone CyberShield.exe
✅ No Python installation required (after packaging)
✅ All dependencies bundled
✅ Works on Windows 10/11
✅ File size < 100 MB

---

## Technical Constraints

### Must Preserve
- All existing detection algorithms
- Event correlation logic
- Risk scoring formula
- CVE intelligence integration
- Database schema
- Authentication security
- Dry-run safety defaults

### Must Not
- Automatically kill processes without confirmation
- Automatically block IPs without confirmation
- Run as Windows Service (UI/notification issues)
- Require administrator rights for normal operation
- Store writable data in Program Files
- Weaken existing security tests

---

## Development Commands

### Run from Source (Development)
```powershell
python cybershield/desktop/main.py
```

### Build EXE
```powershell
build.bat
```

### Install from Build
```powershell
install.bat
```

### Run Tests
```powershell
python -m pytest tests/ -v
python -m pytest tests/desktop/ -v
```

---

## Next Steps

**Immediate:**
1. ✅ Install PySide6: `pip install PySide6`
2. ✅ Create `cybershield/desktop/` directory structure
3. ✅ Build main window skeleton
4. ✅ Implement dashboard tab with live stats

**After Desktop UI:**
5. Add Windows notifications
6. Add system tray
7. Create installer scripts
8. Test on clean Windows VM
9. Package with PyInstaller
10. Final validation

---

**Status:** Ready to begin PHASE 1 - Desktop UI Foundation
