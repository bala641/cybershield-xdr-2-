import shutil
from pathlib import Path

src_dir = Path(__file__).parent
dist_dir = src_dir / 'dist' / 'CyberShield'

# Copy icon files
for icon_file in ['icon.png', 'icon.ico']:
    src = src_dir / icon_file
    dst = dist_dir / icon_file
    if src.exists():
        shutil.copy2(src, dst)
        print(f"✓ Copied {icon_file} to {dst}")
    else:
        print(f"✗ Source file not found: {src}")

# Verify
print("\nFiles in dist/CyberShield:")
for f in dist_dir.iterdir():
    if 'icon' in f.name:
        print(f"  - {f.name} ({f.stat().st_size} bytes)")
