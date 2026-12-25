#!/bin/bash
# CyberShield XDR macOS Uninstaller
# Requires: Administrator privileges
# Usage: sudo ./uninstall.command

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

LOG_FILE="/tmp/cybershield_uninstall.log"

echo "CyberShield XDR macOS Uninstaller" | tee "$LOG_FILE"
echo "=================================" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
echo "Uninstallation log: $LOG_FILE" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# Require root privileges
if [[ $EUID -ne 0 ]]; then
   echo -e "${RED}ERROR: This script must be run as root${NC}" | tee -a "$LOG_FILE"
   echo "Usage: sudo ./uninstall.command" | tee -a "$LOG_FILE"
   exit 1
fi

BIN_DIR="/Library/CyberShield"
DATA_DIR="/Library/Application Support/CyberShield"
PLIST_FILE="/Library/LaunchDaemons/com.cybershield.engine.plist"

# Step 1: Stop and unload LaunchDaemon
echo "[1/6] Stopping engine..." | tee -a "$LOG_FILE"
if [[ -f "$PLIST_FILE" ]]; then
    launchctl bootout system "$PLIST_FILE" 2>&1 | tee -a "$LOG_FILE" || {
        echo -e "${YELLOW}Warning: Failed to unload LaunchDaemon (may not be loaded)${NC}" | tee -a "$LOG_FILE"
    }
    echo -e "${GREEN}Engine stopped${NC}" | tee -a "$LOG_FILE"
else
    echo "LaunchDaemon not found - already uninstalled" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 2: Delete LaunchDaemon plist
echo "[2/6] Removing LaunchDaemon..." | tee -a "$LOG_FILE"
if [[ -f "$PLIST_FILE" ]]; then
    rm -f "$PLIST_FILE" 2>&1 | tee -a "$LOG_FILE"
    echo "Removed: $PLIST_FILE" | tee -a "$LOG_FILE"
    echo -e "${GREEN}LaunchDaemon removed${NC}" | tee -a "$LOG_FILE"
else
    echo "LaunchDaemon not found" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 3: Remove user LaunchAgent for tray
echo "[3/6] Removing tray LaunchAgent..." | tee -a "$LOG_FILE"
if [[ -n "${SUDO_USER:-}" ]]; then
    USER_HOME=$(eval echo ~$SUDO_USER)
    USER_PLIST="$USER_HOME/Library/LaunchAgents/com.cybershield.tray.plist"
    
    if [[ -f "$USER_PLIST" ]]; then
        # Unload first
        sudo -u "$SUDO_USER" launchctl unload "$USER_PLIST" 2>&1 | tee -a "$LOG_FILE" || {
            echo -e "${YELLOW}Warning: Failed to unload LaunchAgent${NC}" | tee -a "$LOG_FILE"
        }
        # Remove plist
        rm -f "$USER_PLIST" 2>&1 | tee -a "$LOG_FILE"
        echo "Removed: $USER_PLIST" | tee -a "$LOG_FILE"
        echo -e "${GREEN}Tray LaunchAgent removed${NC}" | tee -a "$LOG_FILE"
    else
        echo "Tray LaunchAgent not found" | tee -a "$LOG_FILE"
    fi
else
    echo -e "${YELLOW}Warning: Running as root directly. User LaunchAgent not removed.${NC}" | tee -a "$LOG_FILE"
    echo "To remove manually: rm ~/Library/LaunchAgents/com.cybershield.tray.plist" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 4: Remove tray app from /Applications
echo "[4/6] Removing tray app..." | tee -a "$LOG_FILE"
if [[ -d "/Applications/CyberShieldTray.app" ]]; then
    rm -rf "/Applications/CyberShieldTray.app" 2>&1 | tee -a "$LOG_FILE"
    echo "Removed: /Applications/CyberShieldTray.app" | tee -a "$LOG_FILE"
    echo -e "${GREEN}Tray app removed${NC}" | tee -a "$LOG_FILE"
else
    echo "Tray app not found" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 5: Remove binaries
echo "[5/6] Removing binaries..." | tee -a "$LOG_FILE"
if [[ -d "$BIN_DIR" ]]; then
    rm -rf "$BIN_DIR" 2>&1 | tee -a "$LOG_FILE"
    echo "Removed: $BIN_DIR" | tee -a "$LOG_FILE"
    echo -e "${GREEN}Binaries removed${NC}" | tee -a "$LOG_FILE"
else
    echo "Binary directory not found" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

# Step 6: Ask about data directory (preserve database by default)
echo "[6/6] Data directory cleanup..." | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
echo "The data directory contains your database and logs:" | tee -a "$LOG_FILE"
echo "  $DATA_DIR" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
read -p "Delete data directory? (y/N): " DELETE_DATA
if [[ "${DELETE_DATA,,}" == "y" ]]; then
    if [[ -d "$DATA_DIR" ]]; then
        rm -rf "$DATA_DIR" 2>&1 | tee -a "$LOG_FILE"
        echo "Removed: $DATA_DIR" | tee -a "$LOG_FILE"
        echo -e "${GREEN}Data directory removed${NC}" | tee -a "$LOG_FILE"
    fi
else
    echo "Data directory preserved: $DATA_DIR" | tee -a "$LOG_FILE"
    echo -e "${YELLOW}Database and logs kept${NC}" | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

echo "" | tee -a "$LOG_FILE"
echo "=================================" | tee -a "$LOG_FILE"
echo -e "${GREEN}Uninstallation Complete!${NC}" | tee -a "$LOG_FILE"
echo "=================================" | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"
echo "Log file: $LOG_FILE" | tee -a "$LOG_FILE"
if [[ "${DELETE_DATA,,}" != "y" ]]; then
    echo "" | tee -a "$LOG_FILE"
    echo -e "${YELLOW}NOTE: Data directory preserved at $DATA_DIR${NC}" | tee -a "$LOG_FILE"
    echo "      To completely remove, delete this directory manually." | tee -a "$LOG_FILE"
fi
echo "" | tee -a "$LOG_FILE"

exit 0
