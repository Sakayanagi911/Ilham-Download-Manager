"""
Generate app_icon.ico for the Ilham Download Manager executable.
Creates a multi-resolution .ico file (16, 32, 48, 64, 128, 256 px).
"""

import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    from PIL import Image, ImageDraw, ImageFont


def _draw_icon(size: int) -> Image.Image:
    """Draw a modern download-manager icon at the given size."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Rounded-corner blue background
    margin = max(1, size // 16)
    r = max(2, size // 6)
    draw.rounded_rectangle(
        [margin, margin, size - margin - 1, size - margin - 1],
        radius=r,
        fill=(37, 99, 235, 255),
    )

    cx, cy = size // 2, size // 2
    s = size // 4

    # Arrow shaft
    shaft_w = max(1, size // 7)
    draw.rectangle(
        [cx - shaft_w, cy - s - max(1, size // 12), cx + shaft_w, cy + s // 3],
        fill=(255, 255, 255, 255),
    )

    # Arrow head (triangle)
    head_w = int(s * 1.3)
    draw.polygon(
        [
            (cx - head_w, cy - max(1, size // 12)),
            (cx + head_w, cy - max(1, size // 12)),
            (cx, cy + s),
        ],
        fill=(255, 255, 255, 255),
    )

    # Bottom tray
    bar_h = max(2, size // 10)
    tray_y = cy + s + max(2, size // 10)
    draw.rounded_rectangle(
        [cx - s - max(1, size // 10), tray_y, cx + s + max(1, size // 10), tray_y + bar_h],
        radius=max(1, bar_h // 3),
        fill=(255, 255, 255, 255),
    )

    return img


def generate_ico(output_path: str):
    """Generate a crisp multi-resolution .ico file (16..256 px)."""
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    # Draw high-res 256x256 master so Pillow embeds all requested sizes cleanly
    master = _draw_icon(256)
    master.save(output_path, format="ICO", sizes=sizes)
    print(f"  Generated {output_path} ({os.path.getsize(output_path)} bytes)")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_icon.ico")
    generate_ico(out)
