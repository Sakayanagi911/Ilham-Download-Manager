"""
Generate PNG icons for the Linux app (app_icon.png) and browser extension.
Creates icon16.png, icon48.png, icon128.png in browser-extension/icons/
and a crisp 256x256 app_icon.png in the project root.
"""

import os
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    from PIL import Image, ImageDraw


def _draw_rounded_icon(size: int) -> Image.Image:
    """Draw the modern rounded-square Ilham Download Manager icon."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    margin = max(1, size // 16)
    r = max(2, size // 6)
    draw.rounded_rectangle(
        [margin, margin, size - margin - 1, size - margin - 1],
        radius=r,
        fill=(37, 99, 235, 255),
    )

    cx, cy = size // 2, size // 2
    s = size // 4

    shaft_w = max(1, size // 7)
    draw.rectangle(
        [cx - shaft_w, cy - s - max(1, size // 12), cx + shaft_w, cy + s // 3],
        fill=(255, 255, 255, 255),
    )

    head_w = int(s * 1.3)
    draw.polygon(
        [
            (cx - head_w, cy - max(1, size // 12)),
            (cx + head_w, cy - max(1, size // 12)),
            (cx, cy + s),
        ],
        fill=(255, 255, 255, 255),
    )

    bar_h = max(2, size // 10)
    tray_y = cy + s + max(2, size // 10)
    draw.rounded_rectangle(
        [cx - s - max(1, size // 10), tray_y, cx + s + max(1, size // 10), tray_y + bar_h],
        radius=max(1, bar_h // 3),
        fill=(255, 255, 255, 255),
    )
    return img


def generate_all():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    icon_dir = os.path.join(base_dir, "browser-extension", "icons")
    os.makedirs(icon_dir, exist_ok=True)

    for size in (16, 48, 128):
        img = _draw_rounded_icon(size)
        fp = os.path.join(icon_dir, f"icon{size}.png")
        img.save(fp, format="PNG")
        print(f"  Created {fp}")

    app_icon = os.path.join(base_dir, "app_icon.png")
    _draw_rounded_icon(256).save(app_icon, format="PNG")
    print(f"  Created {app_icon}")


if __name__ == "__main__":
    generate_all()
