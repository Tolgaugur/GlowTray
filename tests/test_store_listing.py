"""Store listing images: the right sizes and names, sample data only, and an English-only panel."""
import importlib.util
import json
import os
from pathlib import Path
import re
import sys
import unittest

from PIL import Image, ImageChops, ImageStat

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
SPEC = importlib.util.spec_from_file_location("glowtray_store_listing", ROOT / "tools" / "store_listing.py")
listing = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(listing)

# Letters only Turkish uses; "ö" and "ü" are left out because German, Swedish and others share them
TURKISH = re.compile("[çÇğĞıİşŞ]")
EXPECTED = {
    "glowtray-screenshot-01-light-controls-1920x1080.png": (1920, 1080),
    "glowtray-screenshot-02-automation-1920x1080.png": (1920, 1080),
    "glowtray-screenshot-03-match-screen-1920x1080.png": (1920, 1080),
    "glowtray-screenshot-04-statistics-1920x1080.png": (1920, 1080),
    "glowtray-screenshot-05-settings-1920x1080.png": (1920, 1080),
    "glowtray-app-tile-icon-300x300.png": (300, 300),
    "glowtray-poster-art-720x1080.png": (720, 1080),
    "glowtray-box-art-1080x1080.png": (1080, 1080),
    "glowtray-super-hero-art-1920x1080.png": (1920, 1080),
}


class StoreListingTests(unittest.TestCase):
    def test_five_screenshots_and_four_promotional_images(self):
        names = [file for file, *_ in listing.SHOTS.values()] + list(listing.ART.values())
        self.assertEqual(sorted(names), sorted(EXPECTED))
        for name, (_, _, headline, caption) in listing.SHOTS.items():
            self.assertTrue(headline and caption, name)
            self.assertLessEqual(len(caption), 200)  # Partner Center's caption limit

    def test_committed_images_have_store_sizes(self):
        folder = ROOT / "store-listing"
        self.assertEqual(sorted(p.name for p in folder.glob("*.png")), sorted(EXPECTED))
        for name, size in EXPECTED.items():
            with Image.open(folder / name) as im:
                self.assertEqual(im.size, size, name)
                self.assertEqual(im.format, "PNG")

    def test_images_carry_no_third_party_names(self):
        # Philips, Hue and Signify are named only in the listing's plain text, never drawn into the images
        src = (ROOT / "tools" / "store_listing.py").read_text(encoding="utf-8")
        drawn = [t for _, _, h, c in listing.SHOTS.values() for t in (h, c)] + re.findall(r'd\.text\([^"]*"([^"]+)"', src)
        drawn += re.findall(r'for line in \(([^)]*)\)', src)
        for t in drawn:
            self.assertNotRegex(t, r"(?i)philips|\bhue\b|signify", t)

    def test_tile_icon_matches_the_msix_artifact(self):
        import msix_assets
        self.assertEqual(listing.tile_icon().tobytes(), msix_assets.compose(300, 300, 0.8, plate=True).tobytes())

    def test_sample_data_holds_no_real_bluetooth_address(self):
        mac = re.compile(r"\b[0-9A-F]{2}(?::[0-9A-F]{2}){5}\b", re.I)
        for name in listing.SHOTS:
            found = set(mac.findall(json.dumps(listing.shot_data(name))))
            self.assertEqual(found, {listing.DOC_MAC}, name)
        # RFC 7042: 00-00-5E-00-53-00 to 00-00-5E-00-53-FF are for documentation
        self.assertTrue(listing.DOC_MAC.upper().startswith("00:00:5E:00:53:"))

    def test_match_screen_shot_shows_the_effect_and_a_display(self):
        d = listing.shot_data("screen")
        self.assertEqual(d["state"]["effect"], "screen")
        self.assertIn('monitors: %s', listing.MOCK)
        self.assertTrue(listing.MONITORS and all(m["label"].startswith("Display ") for m in listing.MONITORS))

    def test_version_shown_is_the_app_version(self):
        main_py = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        version = re.search(r'^VERSION = "([^"]+)"', main_py, re.M).group(1)
        self.assertEqual(listing.shot_data("settings")["version"], version)

    def test_promotional_images_render_at_store_sizes(self):
        if not os.path.isfile(os.path.join(listing.FONTS, "seguisb.ttf")):
            self.skipTest("Segoe UI is not installed")
        self.assertEqual(listing.poster_art().size, (720, 1080))
        self.assertEqual(listing.box_art().size, (1080, 1080))
        self.assertEqual(listing.super_hero_art().size, (1920, 1080))


class LargeBulbTests(unittest.TestCase):
    def test_large_bulb_is_drawn_not_scaled_up(self):
        import trayicon
        big = trayicon.draw_bulb((255, 196, 90), True, True, 768)
        self.assertEqual(big.size, (768, 768))
        small = trayicon.draw_bulb((255, 196, 90), True, True, 256)
        diff = ImageStat.Stat(ImageChops.difference(big.resize((256, 256), Image.LANCZOS), small)).mean
        self.assertLess(max(diff), 6)  # the same shapes, only finer


class EnglishTextTests(unittest.TestCase):
    def test_app_sources_contain_no_turkish_text(self):
        files = list((ROOT / "app").glob("*.py")) + [ROOT / "app" / "ui" / "index.html"]
        for path in files:
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                self.assertIsNone(TURKISH.search(line), f"{path.name}:{n}: {line.strip()}")

    def test_default_scenes_and_automations_are_english(self):
        import config
        names = [s["name"] for s in config.DEFAULTS["scenes"]] + [r["name"] for r in config.DEFAULTS["rules"]]
        self.assertEqual(names, ["Read", "Relax", "Focus", "Night", "Movie", "Sunset",
                                 "Turn on at sunset", "Wake-up light", "Turn off when PC locks"])

    def test_localized_windows_errors_are_shown_in_english(self):
        import light

        class WinError(OSError):
            def __init__(self, code, text):
                super().__init__(text)
                self.winerror = code

        # What a Turkish Windows says for ERROR_NOT_FOUND and E_INVALIDARG
        self.assertEqual(light.friendly_error(WinError(-2147023728, "Öğe bulunamadı.")), light.ERR_NOT_FOUND)
        msg = light.friendly_error(WinError(-2147024809, "Parametre hatalı."))
        self.assertEqual(msg, "Bluetooth error 0x80070057. Try Reconnect, or turn the bulb off and on again.")
        self.assertEqual(light.friendly_error(RuntimeError("Device was not found")), light.ERR_NOT_FOUND)

    def test_activity_log_uses_the_panel_wording(self):
        import main
        ui = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('on: "Turn light on", off: "Turn light off"', ui)
        self.assertEqual(main.describe_action({"type": "on"}, []), "Turn light on")
        self.assertEqual(main.describe_action({"type": "off"}, []), "Turn light off")
        self.assertIn("return `Fade to ${a.to}% over ${a.minutes} min`", ui)
        self.assertEqual(main.describe_action({"type": "fade", "to": 100, "minutes": 15}, []), "Fade to 100% over 15 min")
        self.assertIn("return `Blink ${a.times}×`", ui)
        self.assertEqual(main.describe_action({"type": "blink", "times": 3}, []), "Blink 3×")


if __name__ == "__main__":
    unittest.main()
