"""
Generate crisp PNG icons for the browser extension matching the luxury brand emblem.
Creates icon16.png, icon48.png, and icon128.png inside browser-extension/icons/.
"""

import os
import sys

try:
    from PIL import Image
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    from PIL import Image

from generate_ico import draw_luxury_emblem


def generate_extension_icons():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    icon_dir = os.path.join(base_dir, "browser-extension", "icons")
    os.makedirs(icon_dir, exist_ok=True)

    for size in (16, 48, 128):
        img = draw_luxury_emblem(size)
        filepath = os.path.join(icon_dir, f"icon{size}.png")
        img.save(filepath, format="PNG")
        print(f"  Created {filepath}")

    print("  All luxury extension icons generated!")


if __name__ == "__main__":
    generate_extension_icons()
