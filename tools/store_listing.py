"""Render the Microsoft Store listing images into store-listing/ from the real panel UI and the app's own icon.

    python tools/store_listing.py

Screenshots: the panel (app/ui/index.html) is opened in headless Edge/Chromium with the same stand-in for the
Python API as tools/screenshots.py, so they show the current UI with illustrative sample data: no personal settings,
real Bluetooth address or desktop. Each panel is placed on a plain branded background with a caption.

Promotional images: the bulb from trayicon.draw_bulb in the icon's amber (the same drawing as the exe, tray and
MSIX logos), on the panel's dark background. Super hero art carries no text, as the Store asks.

Needs Windows (Segoe UI fonts), Edge or Chromium, and Pillow. Nothing is uploaded or submitted.
"""
import copy
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "store-listing")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import msix_assets  # noqa: E402  (also puts app/ on sys.path)
import screenshots  # noqa: E402

W, H = screenshots.W, screenshots.H  # the panel's client area in CSS pixels
RENDER_SCALE = 3  # rendered at 3x, shown at 1.5x: downscaling keeps text sharp
PANEL_SCALE = 1.5
CANVAS = (1920, 1080)
BG = (17, 17, 19)
AMBER = msix_assets.ICON_COLOR
DOC_MAC = "00:00:5E:00:53:2A"  # from the range RFC 7042 reserves for documentation; never a real device
FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")

# name: (file, tab, headline, caption). The captions follow STORE_SUBMISSION.md but leave out "Hue": the Hue terms
# keep Philips, Hue and Signify names out of graphics, so third-party names stay in the listing's plain text
SHOTS = {
    "light": ("glowtray-screenshot-01-light-controls-1920x1080.png", "light",
              "Your light, one click away",
              "Brightness, white tone and color for your Bluetooth light, right from the system tray."),
    "auto": ("glowtray-screenshot-02-automation-1920x1080.png", "auto",
             "Automations that follow your PC",
             "Rules that react to your PC: lock, idle, sleep, programs, time of day and sunset."),
    "screen": ("glowtray-screenshot-03-match-screen-1920x1080.png", "light",
               "Match your screen",
               "Your light follows the dominant color of a display you choose."),
    "stats": ("glowtray-screenshot-04-statistics-1920x1080.png", "stats",
              "See how you use your light",
              "Usage statistics and an energy estimate, stored only on your PC."),
    "settings": ("glowtray-screenshot-05-settings-1920x1080.png", "settings",
                 "Set it up your way",
                 "Pick your bulb, choose how the Bluetooth connection is shared, set global hotkeys."),
}
ART = {
    "tile": "glowtray-app-tile-icon-300x300.png",
    "poster": "glowtray-poster-art-720x1080.png",
    "box": "glowtray-box-art-1080x1080.png",
    "hero": "glowtray-super-hero-art-1920x1080.png",
}
SCREEN_COLOR = "#ff5a3c"  # the dominant color of the illustrative display in the Match screen image
MONITORS = [{"id": "\\\\.\\DISPLAY1", "label": "Display 1 · 2560×1440 (primary)"},
            {"id": "\\\\.\\DISPLAY2", "label": "Display 2 · 1920×1080"}]


def shot_data(name):
    """screenshots.sample_data with the state each listing image shows."""
    d = copy.deepcopy(screenshots.sample_data())
    d["config"]["device"]["address"] = DOC_MAC
    d["config"]["screen"]["monitor"] = MONITORS[0]["id"]
    d["taskbarIcon"] = False  # Windows 11 shows this setting
    st = d["state"]
    if name == "light":
        st.update(mode="xy", rgb="#ff8a3d", bri=82)
    elif name == "screen":
        st.update(mode="xy", rgb=SCREEN_COLOR, bri=64, effect="screen")
        d["config"]["flux"]["enabled"] = False
    return d


# Like screenshots.MOCK, plus monitors and ?scroll=bottom for the effects card at the end of the Light tab
MOCK = """<style>html,body{width:%dpx!important;height:%dpx!important}</style>
<script>
(() => {
  const INIT = %s;
  const STATS = %s;
  const fixed = { init: INIT, monitors: %s, processes: [], stats: STATS, taskbar_icon_state: INIT.taskbarIcon };
  const api = new Proxy({}, { get: (_, k) => async () => k in fixed ? fixed[k] :
    k === "settings" ? { config: INIT.config, hotkeyErrors: [], autostart: false } :
    k === "sun" ? INIT.sun : k.startsWith("rule_") ? INIT.config.rules : { ok: true } });
  window.pywebview = { api };
  const q = new URLSearchParams(location.search);
  addEventListener("load", () => setTimeout(() => {
    if (q.get("tab")) setTab(q.get("tab"));
    if (q.get("scroll") === "bottom") setTimeout(() => { const m = document.getElementById("main"); m.scrollTop = m.scrollHeight; }, 400);
  }, 300));
})();
</script>
"""


def render_panels(names):
    """{name: RGBA panel image at PANEL_SCALE}, from the real index.html."""
    browser = screenshots.find_browser()
    with open(os.path.join(ROOT, "app", "ui", "index.html"), encoding="utf-8") as f:
        html = f.read()
    i = html.index("<script>")
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name in names:
            _, tab, _, _ = SHOTS[name]
            page = os.path.join(tmp, f"{name}.html")
            mock = MOCK % (W, H, json.dumps(shot_data(name)), json.dumps(screenshots.sample_stats()),
                           json.dumps(MONITORS))
            with open(page, "w", encoding="utf-8") as f:
                f.write(html[:i] + mock + html[i:])
            raw = os.path.join(tmp, name + ".png")
            query = f"?tab={tab}" + ("&scroll=bottom" if name == "screen" else "")
            # Headless Edge has a minimum window width above 380px, so render wider and crop
            subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            f"--force-device-scale-factor={RENDER_SCALE}", f"--window-size={W + 220},{H}",
                            "--virtual-time-budget=5000", f"--user-data-dir={os.path.join(tmp, 'profile')}",
                            f"--screenshot={raw}", Path(page).as_uri() + query],
                           check=True, capture_output=True, timeout=120)
            with Image.open(raw) as im:
                panel = im.convert("RGBA").crop((0, 0, W * RENDER_SCALE, H * RENDER_SCALE))
            out[name] = panel.resize((round(W * PANEL_SCALE), round(H * PANEL_SCALE)), Image.LANCZOS)
    return out


# ---------- drawing helpers ----------

def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def glow(size, spots, blur):
    """A dark canvas with soft colored light: spots are (x, y, radius, (r, g, b), alpha)."""
    small = (size[0] // 4, size[1] // 4)
    layer = Image.new("RGB", small, BG)
    for x, y, r, color, alpha in spots:
        spot = Image.new("RGB", small, (0, 0, 0))
        ImageDraw.Draw(spot).ellipse((x / 4 - r / 4, y / 4 - r / 4, x / 4 + r / 4, y / 4 + r / 4),
                                     fill=tuple(round(c * alpha) for c in color))
        layer = ImageChops.add(layer, spot.filter(ImageFilter.GaussianBlur(blur / 4)))
    img = layer.resize(size, Image.BICUBIC)
    # A little noise keeps the dark gradients from banding
    noise = Image.effect_noise(size, 6).convert("RGB")
    img = Image.blend(img, ImageChops.add(img, noise, offset=-128), 0.5)
    return img.convert("RGBA")


def vignette(img, strength=0.6):
    """Darken the edges towards the background color, so the glow reads as light in a dark room."""
    w, h = img.size
    mask = Image.new("L", (w // 8, h // 8), 0)
    ImageDraw.Draw(mask).ellipse((-w / 16, -h / 16, w / 8 + w / 16, h / 8 + h / 16), fill=255)
    mask = mask.filter(ImageFilter.GaussianBlur(min(w, h) / 40)).resize((w, h), Image.BICUBIC)
    mask = mask.point(lambda v: round(255 - (255 - v) * strength))
    dark = Image.new("RGBA", (w, h), BG + (255,))
    return Image.composite(img, dark, mask)


def rounded_mask(size, radius):
    mask = Image.new("L", (size[0] * 4, size[1] * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] * 4 - 1, size[1] * 4 - 1), radius=radius * 4, fill=255)
    return mask.resize(size, Image.LANCZOS)


def place_window(canvas, img, xy, radius=12):
    """Paste img as a Windows 11 window: rounded corners, a hairline border and a soft shadow."""
    w, h = img.size
    x, y = xy
    shadow = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((x, y + 18, x + w, y + h + 18), radius=radius, fill=(0, 0, 0, 170))
    canvas.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(36)))
    mask = rounded_mask((w, h), radius)
    framed = img.copy()
    framed.putalpha(mask)
    canvas.alpha_composite(framed, (x, y))
    border = Image.new("RGBA", (w * 4, h * 4), (0, 0, 0, 0))
    ImageDraw.Draw(border).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), radius=radius * 4,
                                             outline=(255, 255, 255, 34), width=6)
    canvas.alpha_composite(border.resize((w, h), Image.LANCZOS), (x, y))


def bulb(size, color=AMBER):
    import trayicon
    old = trayicon.LIGHT_TASKBAR
    trayicon.LIGHT_TASKBAR = False  # the light outline, as on the dark plate of the Store tile
    try:
        return trayicon.draw_bulb(color, True, True, size)
    finally:
        trayicon.LIGHT_TASKBAR = old


def bulb_glow(canvas, center, size, color=AMBER, strength=0.75):
    x, y = center
    halo = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    r = size * 0.62
    ImageDraw.Draw(halo).ellipse((x - r, y - r * 1.05, x + r, y + r * 0.95), fill=color + (round(255 * strength),))
    canvas.alpha_composite(halo.filter(ImageFilter.GaussianBlur(size * 0.32)))
    b = bulb(size, color)
    canvas.alpha_composite(b, (round(x - size / 2), round(y - size / 2)))


def wrap(draw, text, fnt, width):
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if draw.textlength(test, font=fnt) <= width or not line:
            line = test
        else:
            lines.append(line)
            line = word
    return lines + [line]


def wordmark(canvas, xy, size, color=(242, 242, 242)):
    """The bulb and "Glowtray" side by side, as in the app's header."""
    x, y = xy
    canvas.alpha_composite(bulb(round(size * 1.35)), (x, y - round(size * 0.2)))
    ImageDraw.Draw(canvas).text((x + round(size * 1.55), y + size * 0.62), "Glowtray", font=font("seguisb.ttf", size),
                                fill=color, anchor="lm")


# ---------- screenshots ----------

def display_art(size, color):
    """An illustrative display for the Match screen image: an abstract sunset, no real screen content."""
    w, h = size[0] * 2, size[1] * 2  # drawn at 2x and scaled down for smooth edges
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    top, mid, low = (38, 24, 74), hex_rgb(color), (255, 184, 92)
    for yy in range(h):
        t = yy / h
        a, b, u = (top, mid, t / 0.62) if t < 0.62 else (mid, low, (t - 0.62) / 0.38)
        d.line([(0, yy), (w, yy)], fill=tuple(round(a[i] + (b[i] - a[i]) * u) for i in range(3)))
    sun_r = h * 0.15
    d.ellipse((w * 0.5 - sun_r, h * 0.56, w * 0.5 + sun_r, h * 0.56 + 2 * sun_r), fill=(255, 214, 150))
    d.polygon([(0, h), (0, h * 0.74), (w * 0.22, h * 0.69), (w * 0.45, h * 0.77), (w * 0.72, h * 0.67),
               (w, h * 0.73), (w, h)], fill=(26, 16, 40))
    return img.resize(size, Image.LANCZOS).convert("RGBA")


def screenshot(name, panel):
    _, _, headline, caption = SHOTS[name]
    data = shot_data(name)
    st = data["state"]
    light = hex_rgb(st["rgb"]) if st.get("mode") == "xy" else hex_rgb("#ffb44c")
    pw, ph = panel.size
    px, py = CANVAS[0] - 170 - pw, (CANVAS[1] - ph) // 2
    canvas = glow(CANVAS, [(px + pw / 2, py + 200, 520, light, 0.34), (240, 130, 360, AMBER, 0.08)], 190)
    draw = ImageDraw.Draw(canvas)

    left = 150
    wordmark(canvas, (left, 112), 40)
    h_font, c_font = font("seguisb.ttf", 74), font("segoeui.ttf", 32)
    text_w = px - left - 120
    h_lines = wrap(draw, headline, h_font, text_w)
    c_lines = wrap(draw, caption, c_font, text_w)
    block = len(h_lines) * 92 + 28 + len(c_lines) * 46
    y = (CANVAS[1] - block) // 2 - (150 if name == "screen" else 10)
    for line in h_lines:
        draw.text((left, y), line, font=h_font, fill=(245, 245, 247))
        y += 92
    y += 28
    for line in c_lines:
        draw.text((left, y), line, font=c_font, fill=(176, 176, 184))
        y += 46

    if name == "screen":
        # A display on the left whose color the light (and the panel's glow) picks up
        dw, dh = 560, 315
        dx, dy = left, y + 64
        halo = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
        ImageDraw.Draw(halo).rounded_rectangle((dx - 20, dy - 20, dx + dw + 20, dy + dh + 20), radius=30,
                                               fill=light + (120,))
        canvas.alpha_composite(halo.filter(ImageFilter.GaussianBlur(50)))
        bezel = Image.new("RGBA", (dw + 20, dh + 20), (8, 8, 10, 255))
        place_window(canvas, bezel, (dx - 10, dy - 10), radius=16)
        art = display_art((dw, dh), st["rgb"])
        art.putalpha(rounded_mask((dw, dh), 8))
        canvas.alpha_composite(art, (dx, dy))
        stand = ImageDraw.Draw(canvas)
        stand.rounded_rectangle((dx + dw / 2 - 16, dy + dh + 10, dx + dw / 2 + 16, dy + dh + 56), radius=4,
                                fill=(36, 36, 40))
        stand.rounded_rectangle((dx + dw / 2 - 90, dy + dh + 54, dx + dw / 2 + 90, dy + dh + 64), radius=5,
                                fill=(44, 44, 48))
        # dotted arrow from display to panel
        ay = dy + dh / 2
        for ax in range(dx + dw + 44, px - 40, 22):
            stand.ellipse((ax - 4, ay - 4, ax + 4, ay + 4), fill=light + (255,))

    place_window(canvas, panel, (px, py))
    return canvas.convert("RGB")


# ---------- promotional art ----------

def tile_icon():
    return msix_assets.compose(300, 300, 0.8, plate=True)


def poster_art():
    size = (720, 1080)
    img = glow(size, [(360, 400, 210, AMBER, 0.60), (360, 1140, 360, (110, 70, 255), 0.22)], 150)
    img = vignette(img)
    bulb_glow(img, (360, 400), 320)
    d = ImageDraw.Draw(img)
    d.text((360, 760), "Glowtray", font=font("seguisb.ttf", 96), fill=(245, 245, 247), anchor="mm")
    y = 852
    for line in ("Your light, right from", "the system tray"):
        d.text((360, y), line, font=font("segoeui.ttf", 34), fill=(176, 176, 184), anchor="mm")
        y += 46
    return img.convert("RGB")


def box_art():
    size = (1080, 1080)
    img = glow(size, [(540, 390, 270, AMBER, 0.60), (540, 1180, 460, (110, 70, 255), 0.20)], 180)
    img = vignette(img)
    bulb_glow(img, (540, 390), 400)
    d = ImageDraw.Draw(img)
    d.text((540, 760), "Glowtray", font=font("seguisb.ttf", 120), fill=(245, 245, 247), anchor="mm")
    d.text((540, 862), "Your light, right from the system tray", font=font("segoeui.ttf", 36),
           fill=(176, 176, 184), anchor="mm")
    return img.convert("RGB")


def super_hero_art():
    """No text: the Store puts the title and buttons over this image. The bulb sits right of center, above the
    lower part the Store may cover."""
    img = glow(CANVAS, [(1290, 410, 340, AMBER, 0.62), (360, 1000, 460, (90, 60, 220), 0.30),
                        (1880, 1040, 320, (255, 90, 60), 0.22)], 200)
    img = vignette(img, 0.5)
    # soft orbs in the panel's swatch colors, as light the bulb can take on
    orbs = Image.new("RGBA", CANVAS, (0, 0, 0, 0))
    od = ImageDraw.Draw(orbs)
    for (x, y, r, c) in ((930, 250, 46, "#ff3d8b"), (1660, 250, 38, "#1e7bff"), (1720, 560, 54, "#16d6c2"),
                         (880, 600, 34, "#ffc21a"), (1500, 120, 26, "#b24cff"), (1080, 120, 22, "#43d64a")):
        od.ellipse((x - r, y - r, x + r, y + r), fill=hex_rgb(c) + (190,))
    img.alpha_composite(orbs.filter(ImageFilter.GaussianBlur(10)))
    bulb_glow(img, (1290, 410), 470)
    return img.convert("RGB")


def main():
    os.makedirs(OUT, exist_ok=True)
    panels = render_panels(SHOTS)
    for name, (file, *_rest) in SHOTS.items():
        screenshot(name, panels[name]).save(os.path.join(OUT, file), optimize=True)
        print("Wrote", os.path.join("store-listing", file))
    for key, make in (("tile", tile_icon), ("poster", poster_art), ("box", box_art), ("hero", super_hero_art)):
        make().save(os.path.join(OUT, ART[key]), optimize=True)
        print("Wrote", os.path.join("store-listing", ART[key]))


if __name__ == "__main__":
    main()
