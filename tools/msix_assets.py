"""Logos for the MSIX package and the Store listing, drawn with the same code as Glowtray's icon.

app/icon.ico (the exe icon) is made by trayicon.save_ico: the bulb from trayicon.draw_bulb, amber, with a light
outline. These images use the same drawing, so they always match the exe and the tray. The light outline needs a
dark background, so the variants Windows shows on a light taskbar or Start menu (altform-lightunplated) get a dark
outline, which is what the tray icon itself does on a light taskbar.

draw_bulb draws at 256 x 256 pixels, so no image here scales it up beyond that.
"""
import os
import sys

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))

ICON_COLOR = (255, 196, 90)  # trayicon.save_ico
PLATE = (32, 32, 32, 255)  # the panel's dark background (#202020)
SCALES = (100, 125, 150, 200)
TARGET_SIZES = (16, 24, 32, 48, 256)

# name in the manifest: (width, height, share of the shorter side the bulb fills, on a dark plate)
# The plate keeps the light outline visible where Windows shows the image on a light background without a plate
# of its own (App Installer, Settings → Apps, the Store).
LOGOS = {
    "Square44x44Logo": (44, 44, 1.0, False),      # app list, taskbar, title bars
    "Square150x150Logo": (150, 150, 0.6, False),  # medium tile (Windows 10 Start, on the accent color)
    "Wide310x150Logo": (310, 150, 0.6, False),    # wide tile (Windows 10 Start)
    "SmallTile": (71, 71, 0.6, False),            # small tile (Windows 10 Start)
    "StoreLogo": (50, 50, 0.8, True),             # package logo: App Installer, Settings → Apps
}


def bulb(size, dark_outline=False):
    import trayicon  # imported late: it reads the taskbar theme, which these images must not depend on

    old = trayicon.LIGHT_TASKBAR
    trayicon.LIGHT_TASKBAR = dark_outline
    try:
        return trayicon.draw_bulb(ICON_COLOR, True, True, size)
    finally:
        trayicon.LIGHT_TASKBAR = old


def compose(width, height, fill, dark_outline=False, plate=False):
    side = round(min(width, height) * fill)
    if side > 256:
        raise ValueError(f"{width}x{height} would scale the 256-pixel icon up")
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    if plate:
        ImageDraw.Draw(canvas).rounded_rectangle((0, 0, width - 1, height - 1), radius=round(min(width, height) * 0.2),
                                                 fill=PLATE)
    canvas.alpha_composite(bulb(side, dark_outline), ((width - side) // 2, (height - side) // 2))
    return canvas


def save(img, path):
    img.save(path, optimize=True)  # PNG metadata carries no timestamp, so the same input gives the same file


def package_assets(dest):
    """Write the scaled and target-size logos into dest (the package's Assets folder); returns the file names.

    Windows picks a file by its qualifiers (scale-150, targetsize-32_altform-unplated, ...) through resources.pri,
    which tools/msix.py builds with MakePri."""
    os.makedirs(dest, exist_ok=True)
    names = []
    for name, (w, h, fill, plate) in LOGOS.items():
        for scale in SCALES:
            file = f"{name}.scale-{scale}.png"
            save(compose(round(w * scale / 100), round(h * scale / 100), fill, plate=plate), os.path.join(dest, file))
            names.append(file)
    # Taskbar, Start and Alt+Tab use these. "unplated" means without a tile-colored plate behind the icon;
    # "lightunplated" is the variant for a light taskbar.
    for size in TARGET_SIZES:
        for suffix, dark in (("", False), ("_altform-unplated", False), ("_altform-lightunplated", True)):
            file = f"Square44x44Logo.targetsize-{size}{suffix}.png"
            save(compose(size, size, 1.0, dark), os.path.join(dest, file))
            names.append(file)
    return names


def listing_images(dest):
    """Images to upload in Partner Center (they are not part of the package)."""
    os.makedirs(dest, exist_ok=True)
    out = {
        # Store listing → Store logos → 1:1 App tile icon, 300 x 300 ("strongly recommended")
        "StoreTileIcon-300x300.png": compose(300, 300, 0.8, plate=True),
    }
    for file, img in out.items():
        save(img, os.path.join(dest, file))
    return list(out)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "build", "msix", "assets-preview")
    print(f"{len(package_assets(target))} package logos in {target}")
