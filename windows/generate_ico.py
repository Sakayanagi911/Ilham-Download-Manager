"""
Generate luxury, supersampled vector-crisp branding assets for Ilham Download Manager:
- app_icon.ico  (16, 32, 48, 64, 128, 256 px)
- app_logo.png  (256x256 PNG for HiDPI CTkImage UI headers)
"""

import os
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow"])
    from PIL import Image, ImageDraw


def draw_luxury_emblem(size: int) -> Image.Image:
    """
    Render a 4x supersampled Midnight Sapphire squircle emblem with luminous
    silver-white download chevron and subtle champagne-gold dock accent.
    """
    ss = max(256, size * 4)
    img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))

    # Build vertical sapphire gradient plate
    grad = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(grad)
    top_rgb = (15, 29, 64)      # Deep obsidian navy
    mid_rgb = (29, 78, 216)     # Royal sapphire
    bot_rgb = (37, 99, 235)     # Luminous sapphire blue
    for y in range(ss):
        t = y / max(1, ss - 1)
        if t < 0.45:
            k = t / 0.45
            c = tuple(int(top_rgb[i] + (mid_rgb[i] - top_rgb[i]) * k) for i in range(3))
        else:
            k = (t - 0.45) / 0.55
            c = tuple(int(mid_rgb[i] + (bot_rgb[i] - mid_rgb[i]) * k) for i in range(3))
        g_draw.line([(0, y), (ss, y)], fill=(*c, 255))

    # Rounded squircle mask
    margin = int(ss * 0.05)
    radius = int(ss * 0.22)
    mask = Image.new("L", (ss, ss), 0)
    m_draw = ImageDraw.Draw(mask)
    m_draw.rounded_rectangle(
        [margin, margin, ss - margin - 1, ss - margin - 1],
        radius=radius,
        fill=255,
    )
    img.paste(grad, (0, 0), mask)
    draw = ImageDraw.Draw(img)

    # Top subtle glass sheen arc
    sheen = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    s_draw = ImageDraw.Draw(sheen)
    s_draw.ellipse(
        [-int(ss * 0.12), -int(ss * 0.26), int(ss * 1.12), int(ss * 0.52)],
        fill=(255, 255, 255, 36),
    )
    sheen_masked = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    sheen_masked.paste(sheen, (0, 0), mask)
    img = Image.alpha_composite(img, sheen_masked)
    draw = ImageDraw.Draw(img)

    # Subtle outer metallic-gold hairline ring
    ring_w = max(2, int(ss * 0.022))
    draw.rounded_rectangle(
        [margin, margin, ss - margin - 1, ss - margin - 1],
        radius=radius,
        outline=(251, 191, 36, 175),
        width=ring_w,
    )

    cx, cy = ss // 2, int(ss * 0.48)
    s = int(ss * 0.24)

    # Subtle dark drop shadow behind download arrow
    sh_off = int(ss * 0.022)
    shaft_w = int(ss * 0.088)
    head_w = int(s * 1.18)
    shaft_top = cy - int(s * 1.05)
    shaft_bot = cy + int(s * 0.22)
    head_y = cy - int(s * 0.05)
    tip_y = cy + int(s * 0.92)

    draw.rounded_rectangle(
        [cx - shaft_w + sh_off, shaft_top + sh_off, cx + shaft_w + sh_off, shaft_bot + sh_off],
        radius=max(2, shaft_w // 2),
        fill=(10, 18, 42, 95),
    )
    draw.polygon(
        [
            (cx - head_w + sh_off, head_y + sh_off),
            (cx + head_w + sh_off, head_y + sh_off),
            (cx + sh_off, tip_y + sh_off),
        ],
        fill=(10, 18, 42, 95),
    )

    # Crisp white download shaft + chevron head
    draw.rounded_rectangle(
        [cx - shaft_w, shaft_top, cx + shaft_w, shaft_bot],
        radius=max(2, shaft_w // 2),
        fill=(255, 255, 255, 255),
    )
    draw.polygon(
        [
            (cx - head_w, head_y),
            (cx + head_w, head_y),
            (cx, tip_y),
        ],
        fill=(255, 255, 255, 255),
    )

    # Luminous champagne-gold dock bar
    bar_h = max(4, int(ss * 0.085))
    bar_y = tip_y + int(ss * 0.09)
    bar_w = int(s * 1.18)
    draw.rounded_rectangle(
        [cx - bar_w, bar_y, cx + bar_w, bar_y + bar_h],
        radius=max(2, bar_h // 2),
        fill=(251, 191, 36, 255),
    )

    if ss != size:
        img = img.resize((size, size), Image.Resampling.LANCZOS)
    return img


def generate_ico(output_path: str):
    """Generate multi-resolution .ico (16..256 px) and sibling app_logo.png."""
    sizes = [(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master = draw_luxury_emblem(256)
    master.save(output_path, format="ICO", sizes=sizes)
    logo_png = os.path.join(os.path.dirname(output_path), "app_logo.png")
    master.save(logo_png, format="PNG")
    print(f"  Generated {output_path} ({os.path.getsize(output_path)} bytes)")
    print(f"  Generated {logo_png} ({os.path.getsize(logo_png)} bytes)")


if __name__ == "__main__":
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_icon.ico")
    generate_ico(out)
