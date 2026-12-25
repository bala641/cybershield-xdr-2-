"""Create icon from base64 image data."""
import base64
from pathlib import Path
from PIL import Image
import io

# Base64 encoded PNG image (the logo you provided)
# Note: This would be the actual base64 data from your image
# For now, I'll create a simple icon programmatically

def create_cybershield_icon():
    """Create CyberShield XDR icon."""
    from PIL import Image, ImageDraw, ImageFont
    
    # Create 512x512 icon (will be resized to ICO)
    size = 512
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    
    # Draw rounded rectangle background (dark green/black)
    margin = 20
    draw.rounded_rectangle(
        [(margin, margin), (size-margin, size-margin)],
        radius=80,
        fill=(0, 20, 0, 255)
    )
    
    # Draw shield shape (bright green)
    shield_color = (0, 255, 100, 255)
    shield_width = 240
    shield_height = 280
    shield_x = (size - shield_width) // 2
    shield_y = (size - shield_height) // 2 - 20
    
    # Shield outline
    shield_points = [
        (shield_x + shield_width // 2, shield_y),  # Top center
        (shield_x + shield_width, shield_y + shield_height // 3),  # Right
        (shield_x + shield_width, shield_y + shield_height * 2 // 3),  # Right lower
        (shield_x + shield_width // 2, shield_y + shield_height),  # Bottom point
        (shield_x, shield_y + shield_height * 2 // 3),  # Left lower
        (shield_x, shield_y + shield_height // 3),  # Left
    ]
    draw.polygon(shield_points, fill=shield_color)
    
    # Draw lock (black)
    lock_color = (0, 0, 0, 255)
    lock_width = 100
    lock_height = 120
    lock_x = (size - lock_width) // 2
    lock_y = shield_y + shield_height // 3
    
    # Lock body (rectangle)
    draw.rounded_rectangle(
        [(lock_x, lock_y + 40), (lock_x + lock_width, lock_y + lock_height)],
        radius=15,
        fill=lock_color
    )
    
    # Lock shackle (arc)
    shackle_thickness = 15
    draw.arc(
        [(lock_x + 15, lock_y), (lock_x + lock_width - 15, lock_y + 60)],
        start=180,
        end=0,
        fill=lock_color,
        width=shackle_thickness
    )
    
    # Keyhole (ellipse)
    keyhole_size = 25
    keyhole_x = size // 2 - keyhole_size // 2
    keyhole_y = lock_y + 65
    draw.ellipse(
        [(keyhole_x, keyhole_y), (keyhole_x + keyhole_size, keyhole_y + keyhole_size)],
        fill=shield_color
    )
    # Keyhole slot
    draw.rectangle(
        [(keyhole_x + 8, keyhole_y + 20), (keyhole_x + 17, keyhole_y + 45)],
        fill=shield_color
    )
    
    return img


if __name__ == "__main__":
    print("Creating CyberShield XDR icon...")
    
    # Create icon
    img = create_cybershield_icon()
    
    # Save as PNG
    png_path = Path(__file__).parent / "icon.png"
    img.save(png_path, "PNG")
    print(f"✓ Saved: {png_path}")
    
    # Save as ICO (multiple sizes for Windows)
    ico_path = Path(__file__).parent / "icon.ico"
    img.save(ico_path, format='ICO', sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
    print(f"✓ Saved: {ico_path}")
    
    print("Done!")
