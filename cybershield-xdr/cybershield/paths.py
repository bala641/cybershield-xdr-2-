"""Platform-safe application-data paths.

Program binaries: C:\\Program Files\\CyberShield  (Windows)
                  /Library/CyberShield             (macOS)
Shared data:      %PROGRAMDATA%\\CyberShield       (Windows)
                  /Library/Application Support/CyberShield  (macOS)

Paths are resolved at import time from environment variables, never from
the current working directory, so they work identically when packaged with
PyInstaller and when run from source.
"""
from __future__ import annotations
import os
import sys
from pathlib import Path


class AppPaths:
    @staticmethod
    def data_dir() -> Path:
        """Root for the database, config, software inventory and CVE data."""
        if sys.platform == "win32":
            base = os.environ.get("PROGRAMDATA", r"C:\ProgramData")
            return Path(base) / "CyberShield"
        if sys.platform == "darwin":
            return Path("/Library/Application Support/CyberShield")
        # Linux / other
        return Path("/var/lib/cybershield")

    @staticmethod
    def bin_dir() -> Path:
        """Root for packaged engine and tray binaries."""
        if sys.platform == "win32":
            base = os.environ.get("PROGRAMFILES", r"C:\Program Files")
            return Path(base) / "CyberShield"
        if sys.platform == "darwin":
            return Path("/Library/CyberShield")
        return Path("/usr/local/lib/cybershield")

    @staticmethod
    def db_path(name: str = "cybershield.db") -> Path:
        return AppPaths.data_dir() / name

    @staticmethod
    def log_dir() -> Path:
        return AppPaths.data_dir() / "logs"

    @staticmethod
    def token_path() -> Path:
        return AppPaths.data_dir() / ".token"

    @staticmethod
    def ensure_dirs() -> None:
        """Create data_dir() and log_dir() if they do not exist.
        Does not create bin_dir() — the installer handles that."""
        AppPaths.data_dir().mkdir(parents=True, exist_ok=True)
        AppPaths.log_dir().mkdir(parents=True, exist_ok=True)
