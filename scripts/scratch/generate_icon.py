"""Generates high-res multi-layer .ico icon for MCU BSP Validation Platform."""

import os
from PIL import Image, ImageDraw

def create_app_icon(output_path):
    size = 256
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # 1. Outer rounded dark tech background
    draw.rounded_rectangle([8, 8, 248, 248], radius=48, fill=(15, 23, 42, 255), outline=(59, 130, 246, 255), width=6)

    # 2. Cyan circuit grid accents
    draw.line([20, 128, 60, 128], fill=(6, 182, 212, 255), width=5)
    draw.line([196, 128, 236, 128], fill=(6, 182, 212, 255), width=5)
    draw.line([128, 20, 128, 60], fill=(6, 182, 212, 255), width=5)
    draw.line([128, 196, 128, 236], fill=(6, 182, 212, 255), width=5)

    # Corner Pins
    for offset in [40, 70, 100]:
        # Top/Bottom pins
        draw.line([offset, 8, offset, 24], fill=(96, 165, 250, 255), width=4)
        draw.line([size - offset, 8, size - offset, 24], fill=(96, 165, 250, 255), width=4)
        draw.line([offset, 232, offset, 248], fill=(96, 165, 250, 255), width=4)
        draw.line([size - offset, 232, size - offset, 248], fill=(96, 165, 250, 255), width=4)

        # Left/Right pins
        draw.line([8, offset, 24, offset], fill=(96, 165, 250, 255), width=4)
        draw.line([8, size - offset, 24, size - offset], fill=(96, 165, 250, 255), width=4)
        draw.line([232, offset, 248, offset], fill=(96, 165, 250, 255), width=4)
        draw.line([232, size - offset, 248, size - offset], fill=(96, 165, 250, 255), width=4)

    # 3. Inner Silicon Die (Glowing Gradient effect)
    draw.rounded_rectangle([52, 52, 204, 204], radius=24, fill=(30, 41, 59, 255), outline=(14, 165, 233, 255), width=5)

    # 4. Central AI Brain / CPU Core
    draw.rounded_rectangle([76, 76, 180, 180], radius=16, fill=(14, 116, 144, 255), outline=(56, 189, 248, 255), width=4)

    # 5. Glowing Central Spark / Diamond
    draw.polygon([(128, 92), (156, 128), (128, 164), (100, 128)], fill=(255, 255, 255, 255))
    draw.ellipse([118, 118, 138, 138], fill=(59, 130, 246, 255))

    # Save multi-resolution .ico
    icon_sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    img.save(output_path, format="ICO", sizes=icon_sizes)
    print(f"[OK] Generated high-res icon: {output_path}")

if __name__ == "__main__":
    out = r"f:\office\main_project\app_icon.ico"
    create_app_icon(out)
