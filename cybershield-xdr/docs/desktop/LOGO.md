# CyberShield XDR - Logo Integration

## Overview

Custom logo with green shield and lock design on matrix-style binary code background. Integrated into application window, executable icon, and Windows interface.

## Logo Files

| File | Format | Size | Purpose |
|------|--------|------|---------|
| `icon.png` | PNG | 4,440 bytes | pywebview window icon |
| `icon.ico` | ICO | 17,737 bytes | Windows executable icon |

**Location:** Project root and `dist/CyberShield/`

## Design Specifications

**Visual Elements:**
- **Background:** Dark green/black with matrix-style binary code (0s and 1s)
- **Shield:** Bright green (#00FF64) security shield
- **Lock:** Black padlock centered on shield
- **Style:** Rounded rectangle container (80px radius)
- **Size:** 512x512px source (scales to multiple ICO sizes)

**Color Palette:**
- Background: RGB(0, 20, 0)
- Shield: RGB(0, 255, 100)
- Lock: RGB(0, 0, 0)
- Code Matrix: Various shades of green

## Implementation

### 1. Icon Generation

**Script:** `create_icon.py`

```python
from PIL import Image, ImageDraw

def create_cybershield_icon():
    """Create CyberShield XDR icon."""
    size = 512
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Rounded rectangle background
    draw.rounded_rectangle(
        [(20, 20), (size-20, size-20)],
        radius=80,
        fill=(0, 20, 0, 255)
    )
    
    # Shield shape (bright green)
    # ... (shield polygon drawing)
    
    # Lock (black padlock)
    # ... (lock body and shackle)
    
    return img
```

**Generate icons:**
```bash
python create_icon.py
```

**Output:**
```
✓ Saved: icon.png
✓ Saved: icon.ico (256x256, 128x128, 64x64, 48x48, 32x32, 16x16)
```

### 2. Application Window Integration

**File:** `cybershield_app.py`  
**Function:** `open_dashboard_window()`

```python
def open_dashboard_window(port=5000):
    """Open dashboard in pywebview window with auto-login."""
    import webview
    
    # ... (login flow)
    
    # Determine icon path (works for both script and frozen exe)
    if getattr(sys, 'frozen', False):
        icon_path = os.path.join(sys._MEIPASS, 'icon.png')
    else:
        icon_path = os.path.join(application_path, 'icon.png')
    
    # Create window
    webview.create_window(
        "CyberShield XDR",
        login_url,
        width=1200,
        height=800,
        resizable=True,
        text_select=True
    )
    
    # Start webview with icon if available
    if os.path.exists(icon_path):
        webview.start(icon=icon_path)
    else:
        webview.start()
```

### 3. PyInstaller Integration

**File:** `build.bat`

```batch
python -m PyInstaller ^
    --name=CyberShield ^
    --onedir ^
    --windowed ^
    --noupx ^
    --icon=icon.ico ^
    --add-data="icon.png;." ^
    --add-data="icon.ico;." ^
    ...
```

**Build process:**
1. `--icon=icon.ico` - Sets executable file icon
2. `--add-data="icon.png;."` - Bundles PNG for window
3. `--add-data="icon.ico;."` - Bundles ICO for future use

**Post-build copy:**
```batch
REM Copy icon files to dist folder
echo.
echo Copying icon files...
copy /Y icon.png dist\CyberShield\icon.png >nul
copy /Y icon.ico dist\CyberShield\icon.ico >nul
```

### 4. Registry Integration

**File:** `install.bat`

```batch
reg add "%UNINSTALL_KEY%" /v "DisplayIcon" /t REG_SZ /d "%INSTALL_DIR%\CyberShield.exe,0" /f >nul
```

This tells Windows to use the EXE's icon in Add/Remove Programs.

## Icon Locations

### During Development

| Context | Icon Location |
|---------|---------------|
| Running from source | `icon.png` (project root) |
| Testing window | Loads from `application_path` |
| Build process | `icon.ico` for PyInstaller |

### After Build

| Context | Icon Location |
|---------|---------------|
| EXE file icon | Embedded in `CyberShield.exe` |
| Window icon | `dist/CyberShield/icon.png` |
| Fallback | `dist/CyberShield/_internal/icon.png` (if bundled) |

### After Installation

| Context | Icon Location |
|---------|---------------|
| EXE file | `C:\Program Files\CyberShield\CyberShield.exe` |
| Window icon | `C:\Program Files\CyberShield\icon.png` |
| Registry reference | Points to EXE icon |

## Usage

### Build with Icon

```batch
# Full build with icons
.\build.bat

# Icons are automatically:
# 1. Embedded in EXE (ico)
# 2. Copied to dist folder (png, ico)
# 3. Bundled in _internal (if specified)
```

### Manual Icon Copy

If icons missing after build:

```batch
# Using batch script
.\copy_icons.bat

# Or using Python script
python copy_icons.py
```

**Output:**
```
✓ Copied icon.png to dist\CyberShield\icon.png
✓ Copied icon.ico to dist\CyberShield\icon.ico
Files in dist/CyberShield:
  - icon.ico (17737 bytes)
  - icon.png (4440 bytes)
```

## Verification

### Check Window Icon

1. Run application: `.\CyberShield.exe --demo`
2. Check window title bar for shield icon
3. Check taskbar for shield icon (when window active)

### Check EXE Icon

1. Navigate to `dist\CyberShield\` in Explorer
2. View `CyberShield.exe` in Details or Large Icons view
3. Should show green shield with lock

### Check Installation Icon

1. After installation, open Settings → Apps
2. Find "CyberShield XDR"
3. Should display the icon next to app name

## Troubleshooting

### Window Icon Not Showing

**Problem:** pywebview window has default icon

**Check:**
```python
# Verify icon file exists
import os
icon_path = "icon.png"
print(f"Icon exists: {os.path.exists(icon_path)}")
print(f"Icon path: {os.path.abspath(icon_path)}")
```

**Solution:**
```bash
# Ensure icon.png is in dist folder
python copy_icons.py

# Rebuild if necessary
.\build.bat
```

### EXE Icon Not Showing

**Problem:** CyberShield.exe shows default Python icon

**Check:** Build log for icon-related errors

**Solution:**
1. Verify `icon.ico` exists in project root
2. Rebuild with `.\build.bat`
3. Check `CyberShield.spec` has `icon='icon.ico'`

**Manual spec edit:**
```python
# CyberShield.spec
a = Analysis(
    ['cybershield_app.py'],
    # ...
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    # ...
    icon='icon.ico',  # Ensure this line exists
    # ...
)
```

### Icon Blurry or Low Quality

**Problem:** Icon appears pixelated

**Cause:** ICO file missing multiple sizes

**Solution:** Regenerate icon with all sizes:
```python
# create_icon.py ensures multiple sizes
img.save(ico_path, format='ICO', 
         sizes=[(256,256), (128,128), (64,64), (48,48), (32,32), (16,16)])
```

## Customization

### Create New Icon

1. **Design** your icon (512x512 PNG recommended)
2. **Convert** to ICO with multiple sizes:

```python
from PIL import Image

img = Image.open('your_icon.png')
img.save('icon.ico', format='ICO', 
         sizes=[(256,256), (128,128), (64,64), (48,48), (32,32), (16,16)])
```

3. **Replace** existing `icon.png` and `icon.ico`
4. **Rebuild:** `.\build.bat`

### Use Existing Image

```bash
# If you have an existing PNG image
python -c "from PIL import Image; img = Image.open('yourlogo.png'); img.save('icon.png'); img.save('icon.ico', format='ICO', sizes=[(256,256), (128,128), (64,64), (48,48), (32,32), (16,16)])"

# Then rebuild
.\build.bat
```

## Icon Best Practices

### Design Guidelines

✅ **DO:**
- Use simple, recognizable shapes
- Ensure icon works at 16x16 and 32x32 sizes
- Use high contrast for visibility
- Test on light and dark backgrounds
- Include all ICO sizes (16, 32, 48, 64, 128, 256)

❌ **DON'T:**
- Use fine details that disappear when scaled
- Rely on text (hard to read when small)
- Use only one size in ICO file
- Forget to test in taskbar

### Technical Requirements

| Aspect | Specification |
|--------|---------------|
| PNG Format | RGBA, 24-bit color + 8-bit alpha |
| ICO Format | Multiple sizes embedded |
| Recommended sizes | 16, 32, 48, 64, 128, 256 |
| Maximum size | 256x256 (Windows standard) |
| File size | Keep under 100KB for performance |

## Related Files

| File | Purpose |
|------|---------|
| `icon.png` | Source PNG image (4.4 KB) |
| `icon.ico` | Windows ICO format (17.7 KB) |
| `create_icon.py` | Icon generation script |
| `copy_icons.py` | Icon deployment script |
| `copy_icons.bat` | Batch version of copy script |
| `build.bat` | Build script with icon integration |
| `cybershield_app.py` | Application with window icon |

## Summary

✅ Custom logo created with cybersecurity theme  
✅ PNG format for pywebview window  
✅ ICO format for Windows executable  
✅ Integrated into build process  
✅ Automatically deployed to dist folder  
✅ Registered in Windows Add/Remove Programs  
✅ Visible in window, taskbar, and Explorer  

The application now has professional branding throughout the user experience.

---

**Last Updated:** December 2026
