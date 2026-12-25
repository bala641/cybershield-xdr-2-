# CyberShield XDR - Quick Start Guide

**Choose your path:**

---

## 🎯 INSTALL (Easiest - Recommended!)

```batch
# Right-click and select "Run as administrator":
install.bat
```

**What it does:**
- ✅ Automatically builds (if Python available)
- ✅ Installs to Program Files
- ✅ Creates shortcuts
- ✅ Registers in Windows
- ✅ No separate build step needed!

**Time:** 2-3 minutes (first time), 30 seconds (if already built)

---

## 🚀 Installation Modes

The single `install.bat` supports three modes:

**Interactive (default):**
```batch
install.bat
```
- Asks questions
- Auto-builds if needed
- Best for most users

**Automated:**
```batch
install.bat /auto
```
- No prompts
- Creates all shortcuts
- Auto-builds if needed

**Silent:**
```batch
install.bat /silent
```
- No prompts
- Minimal shortcuts
- For enterprise deployment

```batch
# Step 1: BUILD FIRST (required)
.\build.bat
# Wait 2-3 minutes for "BUILD SUCCESSFUL"

# Step 2: Install (run as administrator)
.\install.bat

# Step 3: Launch
# Use Desktop shortcut or Start Menu
# Or: "C:\Program Files\CyberShield\CyberShield.exe" --demo
```

**⚠️ IMPORTANT:** You must run `build.bat` before `install.bat`!

**📖 Full Guide:** `docs/desktop/DESKTOP_APP_GUIDE.md`

---

## 🏃 Quick Test Without Installing

```batch
# Step 1: Build
.\build.bat

# Step 2: Run directly
.\RUN_ME.bat

# No installation needed!
```

---

## 🔧 I Want To Build From Source

```batch
# Step 1: Setup
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt

# Step 2: Test
python cybershield_app.py --demo

# Step 3: Build
.\build.bat

# Step 4: Run built EXE
cd dist\CyberShield
.\CyberShield.exe --demo
```

**📖 Full Guide:** `docs/desktop/DESKTOP_APP_GUIDE.md#building-from-source`

---

## ❌ I Want To Uninstall

```batch
# Method 1: Windows Settings
Settings > Apps > Installed apps > CyberShield XDR > Uninstall

# Method 2: Uninstall script
# Navigate to: C:\Program Files\CyberShield\
# Right-click: uninstall.bat
# Run as administrator
```

**📖 Full Guide:** `docs/desktop/DESKTOP_APP_GUIDE.md#uninstallation`

---

## 🛠️ I Have A Problem

### App not in Add/Remove Programs
```batch
# Run as administrator:
.\register_installed_app.bat
```
**📖 Details:** `docs/desktop/REGISTRY_FIX.md`

### Dashboard not opening
```batch
# Check if Flask server started
# Verify port 5000 is available
# Run from source to see errors:
python cybershield_app.py --demo
```
**📖 Details:** `docs/desktop/DESKTOP_APP_GUIDE.md#troubleshooting`

### Icon not showing
```batch
# Copy icons manually:
python copy_icons.py

# Or rebuild:
.\build.bat
```
**📖 Details:** `docs/desktop/LOGO.md`

---

## 📚 I Want To Read Documentation

**Start here:** `docs/desktop/README.md`

| Topic | Document |
|-------|----------|
| Complete Guide | `docs/desktop/DESKTOP_APP_GUIDE.md` |
| Auto-Login | `docs/desktop/AUTH_FIX.md` |
| Windows Registry | `docs/desktop/REGISTRY_FIX.md` |
| Icon/Logo | `docs/desktop/LOGO.md` |

---

## 🎯 Key Files Reference

| File | Purpose | Admin? |
|------|---------|--------|
| `install.bat` | Install app | ✅ Yes |
| `uninstall.bat` | Remove app | ✅ Yes |
| `register_installed_app.bat` | Fix registry | ✅ Yes |
| `RUN_ME.bat` | Quick launch | No |
| `build.bat` | Build EXE | No |
| `cybershield_app.py` | Main source | No |

---

## 📂 Project Structure

```
cybershield-xdr/
├── docs/desktop/          # ← All documentation here
│   ├── README.md
│   ├── DESKTOP_APP_GUIDE.md
│   ├── AUTH_FIX.md
│   ├── REGISTRY_FIX.md
│   └── LOGO.md
├── cybershield_app.py     # Main entry point
├── build.bat              # Build EXE
├── install.bat            # Installer
├── uninstall.bat          # Uninstaller
├── RUN_ME.bat             # Quick launcher
└── dist/CyberShield/      # Built application
    └── CyberShield.exe
```

---

## 💡 Tips

**Demo Mode (Safe):**
- No admin rights needed
- Simulated events
- Good for testing

**Live Mode (Real):**
- Requires admin rights
- Needs Npcap installed
- Monitors actual network

---

**More Help:** See `DOCUMENTATION_ORGANIZED.md` or `docs/desktop/README.md`
