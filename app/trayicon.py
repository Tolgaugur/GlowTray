"""Tray icon: a bulb drawn on the fly in the light's current color."""
from PIL import Image, ImageDraw

import light as L
import winutil

LIGHT_TASKBAR = winutil.taskbar_light()


def draw_bulb(color=None, on=False, connected=True, size=64):
    # Drawn on a 256-pixel grid and scaled down. Larger sizes (Store artwork) draw the same shapes on a finer grid
    # instead of scaling the 256-pixel image up; up to 256 pixels the result is unchanged.
    k = max(1, size / 256)
    S = round(256 * k)

    def g(*v):
        return [round(x * k) for x in v]

    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    line = ((30, 30, 30, 255) if LIGHT_TASKBAR else (240, 240, 240, 255)) if connected else (150, 150, 150, 255)
    fill = tuple(color) + (255,) if on and color else (0, 0, 0, 0)
    w = round(20 * k)
    # glass + neck in one piece
    d.ellipse(g(34, 6, 222, 194), fill=fill)
    d.polygon([tuple(g(78, 160)), tuple(g(178, 160)), tuple(g(166, 200)), tuple(g(90, 200))], fill=fill)
    d.arc(g(34, 6, 222, 194), start=128, end=412, fill=line, width=w)
    d.line([tuple(g(76, 172)), tuple(g(92, 202))], fill=line, width=w)
    d.line([tuple(g(180, 172)), tuple(g(164, 202))], fill=line, width=w)
    # base
    d.rounded_rectangle(g(86, 204, 170, 228), radius=round(10 * k), fill=line)
    d.rounded_rectangle(g(100, 234, 156, 254), radius=round(10 * k), fill=line)
    if on:
        # highlight
        d.arc(g(70, 42, 150, 122), start=180, end=260, fill=(255, 255, 255, 200), width=round(14 * k))
    return img if S == size else img.resize((size, size), Image.LANCZOS)


def icon_for_state(st):
    color = None
    if st.get("on"):
        if st.get("mode") == "xy" and st.get("rgb"):
            color = L.hex_to_rgb(st["rgb"])
        elif st.get("ct"):
            color = L.kelvin_to_rgb(st["ct"])
        else:
            color = (255, 214, 140)
    return draw_bulb(color, bool(st.get("on")), True)


def save_ico(path):
    img = draw_bulb((255, 196, 90), True, True, 256)
    img.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
