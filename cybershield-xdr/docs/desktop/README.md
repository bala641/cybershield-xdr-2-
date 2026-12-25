# CyberShield XDR - Desktop Application Documentation

This folder contains comprehensive documentation for the CyberShield XDR Windows desktop application.

## Documents Overview

| Document | Purpose | For |
|----------|---------|-----|
| **DESKTOP_APP_GUIDE.md** | Complete user and developer guide | Everyone |
| **AUTH_FIX.md** | Auto-login implementation details | Developers |
| **REGISTRY_FIX.md** | Windows registration fix | Users & IT |
| **LOGO.md** | Icon integration guide | Designers & Developers |
| **AUTOMATED_INSTALL.md** | Silent/automated deployment | IT & DevOps |
| **INSTALL_MODES.txt** | Quick reference for install modes | Everyone |

## Quick Links

### For End Users

**Getting Started:**
- [Installation Guide](DESKTOP_APP_GUIDE.md#installation)
- [Running the App](DESKTOP_APP_GUIDE.md#running-the-application)
- [Uninstallation](DESKTOP_APP_GUIDE.md#uninstallation)

**Troubleshooting:**
- [App Not in Add/Remove Programs](REGISTRY_FIX.md#fixing-already-installed-apps) → Run `register_installed_app.bat`
- [Dashboard Not Opening](DESKTOP_APP_GUIDE.md#dashboard-window-not-opening)
- [Icon Not Showing](LOGO.md#troubleshooting)
- [Automated Install Issues](AUTOMATED_INSTALL.md#troubleshooting-automated-installs)

### For Developers

**Development:**
- [Build from Source](DESKTOP_APP_GUIDE.md#building-from-source)
- [Architecture Overview](DESKTOP_APP_GUIDE.md#architecture)
- [Technology Stack](DESKTOP_APP_GUIDE.md#technology-stack)

**Technical Details:**
- [Auto-Login Flow](AUTH_FIX.md#auto-login-flow)
- [Registry Integration](REGISTRY_FIX.md#registry-entries-created)
- [Icon Integration](LOGO.md#implementation)
- [Silent Installation](AUTOMATED_INSTALL.md)

## File Organization

```
docs/desktop/
├── README.md                   # This file
├── DESKTOP_APP_GUIDE.md       # Master guide (start here)
├── AUTH_FIX.md                # Authentication implementation
├── REGISTRY_FIX.md            # Windows registry integration
├── LOGO.md                    # Icon and branding guide
├── AUTOMATED_INSTALL.md       # Silent/automated deployment
└── INSTALL_MODES.txt          # Quick reference card
```

## Document Details

### DESKTOP_APP_GUIDE.md
**350+ lines | Comprehensive Reference**

Complete guide covering:
- Installation and uninstallation procedures
- Running in demo and live modes
- Troubleshooting common issues
- Building from source
- Architecture and technical details
- File structure and database schema

**Who should read:** Everyone

---

### AUTH_FIX.md
**250+ lines | Technical Deep-Dive**

Documents the auto-login fix:
- Problem description and root cause
- Secure authentication flow
- Implementation details with code examples
- Testing procedures
- Security considerations

**Who should read:** Developers working on authentication

---

### REGISTRY_FIX.md
**350+ lines | Windows Integration**

Explains Windows registry integration:
- Registry key structure
- Installation registration
- Uninstallation cleanup
- Quick fix for existing installations
- Verification procedures

**Who should read:** 
- Users experiencing uninstall issues
- IT administrators
- Developers creating installers

---

### LOGO.md
**300+ lines | Branding & Design**

Covers icon integration:
- Design specifications
- Icon generation process
- PyInstaller integration
- Deployment locations
- Customization guide
- Troubleshooting icon issues

**Who should read:**
- Designers
- Developers customizing branding
- Anyone experiencing icon problems

---

### AUTOMATED_INSTALL.md
**400+ lines | Enterprise Deployment**

Complete automation guide:
- Silent and automated installation modes
- Group Policy deployment examples
- PowerShell remote execution
- Chocolatey packaging
- Pre/post validation scripts
- Logging and troubleshooting

**Who should read:**
- IT administrators
- DevOps engineers
- System deployers
- Anyone automating installations

---

### INSTALL_MODES.txt
**Quick Reference Card**

One-page summary:
- Three installation modes explained
- Command examples
- When to use each mode

**Who should read:** Everyone needing quick install reference

---

## Common Tasks

### I want to...

**Install the application**
→ See: [DESKTOP_APP_GUIDE.md#installation](DESKTOP_APP_GUIDE.md#installation)

**Fix "not in Add/Remove Programs"**
→ See: [REGISTRY_FIX.md#quick-fix-script](REGISTRY_FIX.md#quick-fix-script-register_installed_appbat)  
→ Run: `register_installed_app.bat` as administrator

**Build from source**
→ See: [DESKTOP_APP_GUIDE.md#building-from-source](DESKTOP_APP_GUIDE.md#building-from-source)

**Understand the auto-login**
→ See: [AUTH_FIX.md#auto-login-flow](AUTH_FIX.md#auto-login-flow)

**Change the application icon**
→ See: [LOGO.md#customization](LOGO.md#customization)

**Install silently/automated**
→ See: [AUTOMATED_INSTALL.md](AUTOMATED_INSTALL.md)  
→ Quick ref: [INSTALL_MODES.txt](INSTALL_MODES.txt)

**Troubleshoot issues**
→ See: [DESKTOP_APP_GUIDE.md#troubleshooting](DESKTOP_APP_GUIDE.md#troubleshooting)

---

## Project Files Reference

### Root Directory Files

| File | Purpose |
|------|---------|
| `cybershield_app.py` | Main application entry point |
| `build.bat` | Build EXE from source |
| `install.bat` | Install to Program Files |
| `uninstall.bat` | Remove installation |
| `register_installed_app.bat` | Fix missing registry entries |
| `RUN_ME.bat` | Quick launcher for dist EXE |
| `icon.png` / `icon.ico` | Application icons |
| `create_icon.py` | Icon generation script |
| `copy_icons.py` | Icon deployment script |
| `requirements.txt` | Python dependencies |

### Key Directories

| Directory | Contents |
|-----------|----------|
| `cybershield/` | Core application code |
| `cybershield/dashboard/` | Web dashboard (Flask) |
| `tests/` | Test suite (pytest) |
| `dist/CyberShield/` | Built application |
| `docs/desktop/` | This documentation |

---

## Support & Help

### Documentation Hierarchy

1. **Quick Questions** → Check [DESKTOP_APP_GUIDE.md#troubleshooting](DESKTOP_APP_GUIDE.md#troubleshooting)
2. **Installation Issues** → Check [REGISTRY_FIX.md](REGISTRY_FIX.md)
3. **Login Problems** → Check [AUTH_FIX.md](AUTH_FIX.md)
4. **Icon Issues** → Check [LOGO.md](LOGO.md)
5. **Deep Technical** → Read all documents

### Additional Resources

- **Main README:** `../../README.md` (project overview)
- **Test Results:** `../../tests/` (test suite)
- **Source Code:** `../../cybershield/` (implementation)

---

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | Dec 2026 | Initial desktop app release |
| | | - pywebview integration |
| | | - Auto-login implementation |
| | | - Windows registry registration |
| | | - Custom icon integration |

---

## Contributing

When updating documentation:
1. Keep guides under 400 lines when possible
2. Use clear headings and table of contents
3. Include code examples for technical topics
4. Add verification steps for fixes
5. Update this README if adding new documents

---

## Document Standards

### Format
- **Markdown** (.md) for all documentation
- **80-100 characters** per line (when feasible)
- **Code blocks** with language hints
- **Tables** for structured data
- **Bullet points** for lists

### Structure
- Table of contents for documents >100 lines
- Clear section headings (H2 for main, H3 for sub)
- Summary section at end
- Last updated date

### Content
- Write for the target audience (users vs developers)
- Provide examples and verification steps
- Link to related documents
- Include troubleshooting sections
- Add "Quick Start" for long documents

---

**Desktop Documentation | CyberShield XDR | December 2026**
