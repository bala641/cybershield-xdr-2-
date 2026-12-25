#!/bin/bash
# CyberShield XDR macOS Installer
# Requires: Administrator privileges, Python 3.11+
# Usage: sudo ./install.command

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

LOG_FILE="/tmp/cybershield_install.log"

echo "CyberShield XDR macOS Installer" | tee "$LOG_FILE"
echo "===============================" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
echo "Installation log: $LOG_FILE" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Step 1: Require root privileges
if [[ $EUID -ne 0 ]]; then
   echo -e "${RED}ERROR: This script must be run as root${NC}" | tee -a "$LOG_FILE"
   echo "Usage: sudo ./install.command" | tee -a "$LOG_FILE"
   exit 1
fi

# Step 2: Detect Python 3.11+
echo "[Step 2/14] Checking Python 3.11+..." | tee -a "$LOG_FILE"
if ! command -v python3.11 &> /dev/null; then
    if ! command -v python3 &> /dev/null; then
        echo -e "${RED}ERROR: Python 3.11+ not found${NC}" | tee -a "$LOG_FILE"
        echo "Please install Python 3.11+ from https://www.python.org/downloads/" | tee -a "$LOG_FILE"
        exit 1
    fi
    # Check if python3 is 3.11+
    PY_VERSION=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
    PY_MAJOR=$(echo "$PY_VERSION" | cut -d. -f1)
    PY_MINOR=$(echo "$PY_VERSION" | cut -d. -f2)
    if [[ $PY_MAJOR -lt 3 ]] || [[ $PY_MAJOR -eq 3 && $PY_MINOR -lt 11 ]]; then
        echo -e "${RED}ERROR: Python $PY_VERSION found, but 3.11+ required${NC}" | tee -a "$LOG_FILE"
        exit 1
    fi
    PYTHON_CMD="python3"
else
    PYTHON_CMD="python3.11"
fi
$PYTHON_CMD --version | tee -a "$LOG_FILE"
echo -e "${GREEN}Python 3.11+ found${NC}" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Step 3: Note about libpcap (should be pre-installed on macOS)
echo "[Step 3/14] Checking libpcap..." | tee -a "$LOG_FILE"
echo "NOTE: libpcap is pre-installed on macOS" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Step 4: Create /Library/CyberShield directory
echo "[Step 4/14] Creating /Library/CyberShield..." | tee -a "$LOG_FILE"
BIN_DIR="/Library/CyberShield"
if [[ ! -d "$BIN_DIR" ]]; then
    mkdir -p "$BIN_DIR" 2>&1 | tee -a "$LOG_FILE"
    chmod 755 "$BIN_DIR" 2>&1 | tee -a "$LOG_FILE"
    echo "Created: $BIN_DIR" | tee -a "$LOG_FILE"
else
    echo "Already exists: $BIN_DIR" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 5: Create /Library/Application Support/CyberShield directory
echo "[Step 5/14] Creating /Library/Application Support/CyberShield..." | tee -a "$LOG_FILE"
DATA_DIR="/Library/Application Support/CyberShield"
if [[ ! -d "$DATA_DIR" ]]; then
    mkdir -p "$DATA_DIR/data" 2>&1 | tee -a "$LOG_FILE"
    mkdir -p "$DATA_DIR/logs" 2>&1 | tee -a "$LOG_FILE"
    chmod 755 "$DATA_DIR" 2>&1 | tee -a "$LOG_FILE"
    echo "Created: $DATA_DIR" | tee -a "$LOG_FILE"
else
    echo "Already exists: $DATA_DIR" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 6: Create virtual environment
echo "[Step 6/14] Creating virtual environment..." | tee -a "$LOG_FILE"
VENV_DIR="$DATA_DIR/venv"
if [[ ! -f "$VENV_DIR/bin/python" ]]; then
    $PYTHON_CMD -m venv "$VENV_DIR" 2>&1 | tee -a "$LOG_FILE"
    echo "Created venv: $VENV_DIR" | tee -a "$LOG_FILE"
else
    echo "Already exists: $VENV_DIR" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 7: Install Python dependencies
echo "[Step 7/14] Installing Python dependencies..." | tee -a "$LOG_FILE"
"$VENV_DIR/bin/pip" install --upgrade pip >> "$LOG_FILE" 2>&1
"$VENV_DIR/bin/pip" install -r requirements-pinned.txt >> "$LOG_FILE" 2>&1
if [[ $? -ne 0 ]]; then
    echo -e "${RED}ERROR: Failed to install dependencies. See log for details.${NC}" | tee -a "$LOG_FILE"
    exit 1
fi
echo -e "${GREEN}Dependencies installed${NC}" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Step 8-9: PyInstaller builds (simplified - assume pre-built or manual step)
echo "[Step 8-9/14] Packaging executables..." | tee -a "$LOG_FILE"
echo -e "${YELLOW}NOTE: This installer assumes pre-packaged binaries or manual PyInstaller build.${NC}" | tee -a "$LOG_FILE"
echo "If binaries are not available, run PyInstaller manually:" | tee -a "$LOG_FILE"
echo "  pyinstaller --onefile --name CyberShieldEngine engine_main.py" | tee -a "$LOG_FILE"
echo "  pyinstaller --onefile --name CyberShieldTray --windowed tray_main.py" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
echo "Skipping PyInstaller build in this installation." | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Step 10: Generate authentication token
echo "[Step 10/14] Generating authentication token..." | tee -a "$LOG_FILE"
TOKEN_FILE="$DATA_DIR/.token"
if [[ ! -f "$TOKEN_FILE" ]]; then
    "$PYTHON_CMD" -c "import secrets; print(secrets.token_hex(32))" > "$TOKEN_FILE" 2>> "$LOG_FILE"
    chmod 0640 "$TOKEN_FILE" 2>&1 | tee -a "$LOG_FILE"
    chown root:admin "$TOKEN_FILE" 2>&1 | tee -a "$LOG_FILE"
    echo "Token generated: $TOKEN_FILE" | tee -a "$LOG_FILE"
    echo -e "${GREEN}Authentication token generated${NC}" | tee -a "$LOG_FILE"
else
    echo "Token already exists: $TOKEN_FILE" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 11: Create LaunchDaemon plist
echo "[Step 11/14] Creating LaunchDaemon..." | tee -a "$LOG_FILE"
PLIST_FILE="/Library/LaunchDaemons/com.cybershield.engine.plist"
if [[ ! -f "$PLIST_FILE" ]]; then
    cat > "$PLIST_FILE" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.cybershield.engine</string>
    <key>ProgramArguments</key>
    <array>
        <string>$BIN_DIR/CyberShieldEngine</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>$DATA_DIR/logs/engine.stdout.log</string>
    <key>StandardErrorPath</key>
    <string>$DATA_DIR/logs/engine.stderr.log</string>
</dict>
</plist>
EOF
    chmod 644 "$PLIST_FILE" 2>&1 | tee -a "$LOG_FILE"
    chown root:wheel "$PLIST_FILE" 2>&1 | tee -a "$LOG_FILE"
    echo "Created: $PLIST_FILE" | tee -a "$LOG_FILE"
    
    # Load LaunchDaemon (if binary exists)
    if [[ -f "$BIN_DIR/CyberShieldEngine" ]]; then
        launchctl bootstrap system "$PLIST_FILE" 2>&1 | tee -a "$LOG_FILE" || {
            echo -e "${YELLOW}Warning: Failed to load LaunchDaemon. May already be loaded.${NC}" | tee -a "$LOG_FILE"
        }
        echo -e "${GREEN}LaunchDaemon loaded${NC}" | tee -a "$LOG_FILE"
    else
        echo -e "${YELLOW}Skipping LaunchDaemon load - binary not found at $BIN_DIR/CyberShieldEngine${NC}" | tee -a "$LOG_FILE"
    fi
else
    echo "LaunchDaemon already exists: $PLIST_FILE" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 12: Copy tray app to /Applications (if exists)
echo "[Step 12/14] Installing tray app..." | tee -a "$LOG_FILE"
if [[ -d "CyberShieldTray.app" ]]; then
    cp -r CyberShieldTray.app /Applications/ 2>&1 | tee -a "$LOG_FILE"
    echo -e "${GREEN}Tray app installed to /Applications${NC}" | tee -a "$LOG_FILE"
else
    echo -e "${YELLOW}Tray app not found - skipping${NC}" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 13: Create user LaunchAgent for tray (requires current user)
echo "[Step 13/14] Creating tray LaunchAgent..." | tee -a "$LOG_FILE"
if [[ -n "${SUDO_USER:-}" ]]; then
    USER_HOME=$(eval echo ~$SUDO_USER)
    USER_LAUNCH_AGENTS="$USER_HOME/Library/LaunchAgents"
    USER_PLIST="$USER_LAUNCH_AGENTS/com.cybershield.tray.plist"
    
    if [[ ! -d "$USER_LAUNCH_AGENTS" ]]; then
        sudo -u "$SUDO_USER" mkdir -p "$USER_LAUNCH_AGENTS" 2>&1 | tee -a "$LOG_FILE"
    fi
    
    if [[ ! -f "$USER_PLIST" ]]; then
        cat > "$USER_PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.cybershield.tray</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Applications/CyberShieldTray.app/Contents/MacOS/CyberShieldTray</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <false/>
</dict>
</plist>
EOF
        chown "$SUDO_USER:staff" "$USER_PLIST" 2>&1 | tee -a "$LOG_FILE"
        chmod 644 "$USER_PLIST" 2>&1 | tee -a "$LOG_FILE"
        echo "Created: $USER_PLIST" | tee -a "$LOG_FILE"
        
        # Load user LaunchAgent
        sudo -u "$SUDO_USER" launchctl load "$USER_PLIST" 2>&1 | tee -a "$LOG_FILE" || {
            echo -e "${YELLOW}Warning: Failed to load LaunchAgent${NC}" | tee -a "$LOG_FILE"
        }
    else
        echo "LaunchAgent already exists: $USER_PLIST" | tee -a "$LOG_FILE"
    fi
else
    echo -e "${YELLOW}Warning: Running as root directly (not via sudo). Tray LaunchAgent not configured.${NC}" | tee -a "$LOG_FILE"
    echo "To configure manually for a user, create ~/Library/LaunchAgents/com.cybershield.tray.plist" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 14: Wait for engine health check (optional)
echo "[Step 14/14] Waiting for engine startup..." | tee -a "$LOG_FILE"
echo -e "${YELLOW}Skipping health check - manual verification recommended${NC}" | tee -a "$LOG_FILE"
echo "Check status at: http://127.0.0.1:5000/api/status" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

echo "" | tee -a "$LOG_FILE"
echo "===============================" | tee -a "$LOG_FILE"
echo -e "${GREEN}Installation Complete!${NC}" | tee -a "$LOG_FILE"
echo "===============================" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
echo "Data directory: $DATA_DIR" | tee -a "$LOG_FILE"
echo "Binary directory: $BIN_DIR" | tee -a "$LOG_FILE"
echo "Log file: $LOG_FILE" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
echo "Next steps:" | tee -a "$LOG_FILE"
echo "1. Build executables with PyInstaller if not done yet" | tee -a "$LOG_FILE"
echo "2. Copy CyberShieldEngine binary to $BIN_DIR" | tee -a "$LOG_FILE"
echo "3. Run: sudo launchctl bootstrap system $PLIST_FILE" | tee -a "$LOG_FILE"
echo "4. Access dashboard at http://127.0.0.1:5000" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

exit 0
