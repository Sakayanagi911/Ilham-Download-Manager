"""
Generate simple PNG icons for the browser extension.
Creates colored download arrow icons at 16x16, 48x48, and 128x128.
"""

try:
    from PIL import Image, ImageDraw
except ImportError:
    import subprocess, sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    from PIL import Image, ImageDraw

import os

ICON_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser-extension", "icons")
os.makedirs(ICON_DIR, exist_ok=True)

SIZES = [16, 48, 128]

for size in SIZES:
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Background circle
    margin = max(1, size // 16)
    draw.ellipse(
        [margin, margin, size - margin - 1, size - margin - 1],
        fill=(33, 150, 243, 255)  # Blue
    )

    # Down arrow
    cx, cy = size // 2, size // 2
    s = size // 4  # half-size of arrow

    # Arrow shaft
    shaft_w = max(1, size // 8)
    draw.rectangle(
        [cx - shaft_w, cy - s, cx + shaft_w, cy + s // 2],
        fill=(255, 255, 255, 255)
    )

    # Arrow head (triangle)
    draw.polygon([
        (cx - s, cy),
        (cx + s, cy),
        (cx, cy + s)
    ], fill=(255, 255, 255, 255))

    # Bottom bar
    bar_h = max(1, size // 10)
    draw.rectangle(
        [cx - s, cy + s + max(1, size // 16),
         cx + s, cy + s + max(1, size // 16) + bar_h],
        fill=(255, 255, 255, 255)
    )

    filepath = os.path.join(ICON_DIR, f"icon{size}.png")
    img.save(filepath)
    print(f"  Created {filepath}")

print("  All icons generated!")
