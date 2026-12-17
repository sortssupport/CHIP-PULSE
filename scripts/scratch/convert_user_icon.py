import os
from PIL import Image, ImageDraw

def convert_app_icon_png():
    source_img = r"f:\office\main_project\app_icon.png"
    if not os.path.exists(source_img):
        print(f"File not found: {source_img}")
        return

    print(f"Loading exact user icon from: {source_img}")
    im = Image.open(source_img).convert("RGBA")

    # Crop to square if needed
    w, h = im.size
    min_dim = min(w, h)
    left = (w - min_dim) // 2
    top = (h - min_dim) // 2
    im_cropped = im.crop((left, top, left + min_dim, top + min_dim))

    # Resize to 512x512
    im_512 = im_cropped.resize((512, 512), Image.Resampling.LANCZOS)

    # Save to app_icon.ico with multi-resolution scaling (256, 128, 64, 48, 32, 16)
    ico_path = r"f:\office\main_project\app_icon.ico"
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    im_512.save(ico_path, format="ICO", sizes=sizes)
    print(f"[SUCCESS] Converted app_icon.png into: {ico_path}")

if __name__ == "__main__":
    convert_app_icon_png()
