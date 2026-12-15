"""Provenance of code from other projects: the replacements for code whose license could not be established, and the
notices that must reach every build (see docs/provenance.md)."""
import colorsys
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
sys.path.insert(0, str(ROOT / "tools"))

import light as L  # noqa: E402
import third_party_licenses as tpl  # noqa: E402


class ColorTemperatureTests(unittest.TestCase):
    def test_srgb_matrix_derived_from_the_primaries_matches_iec_61966_2_1(self):
        published = ((0.4124, 0.3576, 0.1805), (0.2126, 0.7152, 0.0722), (0.0193, 0.1192, 0.9505))
        for row, want in zip(L.SRGB_TO_XYZ, published):
            for value, expected in zip(row, want):
                self.assertAlmostEqual(value, expected, places=4)

    def test_planckian_locus_passes_through_cie_illuminant_a(self):
        # CIE standard illuminant A is a black body at about 2856 K, at x = 0.44757, y = 0.40745
        x, y = L.planckian_xy(2856)
        self.assertAlmostEqual(x, 0.44757, delta=5e-4)
        self.assertAlmostEqual(y, 0.40745, delta=5e-4)

    def test_warm_to_cool(self):
        colors = [L.kelvin_to_rgb(k) for k in range(1200, 6501, 100)]
        self.assertTrue(all(c[0] == 255 for c in colors[:-1]))
        self.assertEqual(colors[0][2], 0)
        blues = [c[2] for c in colors]
        self.assertEqual(blues, sorted(blues))
        self.assertGreaterEqual(min(colors[-1]), 245)  # 6500 K is close to white

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_flux_sync_reads_back_every_temperature_it_tabulates(self):
        import fluxsync
        for k, norm in fluxsync._TABLE:
            self.assertEqual(fluxsync.estimate(norm)[0], k)

    def test_code_whose_license_was_not_established_is_gone(self):
        # Tanner Helland's temperature fit (code on a page licensed CC BY-SA 4.0 for text, no license for code) and
        # an HSV conversion written like a CC BY-SA Stack Overflow answer were replaced
        fingerprints = ("329.698727446", "99.4708025861", "138.5177312231", "4 - k, 1")
        for path in list((ROOT / "app").rglob("*.py")) + list((ROOT / "app").rglob("*.html")) + \
                list((ROOT / "tools").rglob("*.py")):
            text = path.read_text(encoding="utf-8")
            for fp in fingerprints:
                self.assertNotIn(fp, text, f"{path.relative_to(ROOT)}")


@unittest.skipUnless(shutil.which("node"), "Node.js not installed")
class PanelColorTests(unittest.TestCase):
    """The panel's JavaScript color helpers give the same colors as the Python ones."""

    @classmethod
    def setUpClass(cls):
        html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        start = html.index("/* ---------- color helpers ---------- */")
        helpers = html[start:html.index("function throttle(", start)]
        script = helpers + """
const ks = []; for (let k = 1000; k <= 7000; k += 50) ks.push(k);
const hues = []; for (let h = 0; h < 360; h += 7.5) hues.push(h);
console.log(JSON.stringify({
  kelvin: ks.map(k => [k, kelvinToRgb(k)]),
  hsv: hues.flatMap(h => [[h, 1, 1], [h, 0.4, 0.8], [h, 0, 0.5]].map(a => [a, hsvToRgb(...a)])),
}));"""
        out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
        cls.js = json.loads(out)

    def test_kelvin_matches_python(self):
        for k, hex_color in self.js["kelvin"]:
            ours = L.hex_to_rgb(hex_color)
            for a, b in zip(ours, L.kelvin_to_rgb(k)):
                self.assertLessEqual(abs(a - b), 1, k)

    def test_hsv_matches_python_colorsys(self):
        for (h, s, v), rgb in self.js["hsv"]:
            want = [c * 255 for c in colorsys.hsv_to_rgb(h / 360, s, v)]
            for a, b in zip(rgb, want):
                self.assertAlmostEqual(a, b, places=6, msg=(h, s, v))


class NoticeTests(unittest.TestCase):
    def test_source_notices_keep_the_mit_notices(self):
        notices = tpl.source_notices()
        self.assertIn("Copyright (c) 2014 Benjamin Knight", notices)
        self.assertIn("Copyright (c) 2016 Benjamin Knight", notices)
        self.assertIn("Copyright (c) 2020 Jörg Thalheim", notices)
        self.assertEqual(notices.count("The above copyright notice and this permission notice shall be included"), 2)

    def test_every_generated_file_contains_the_source_notices(self):
        text = tpl.render({})
        self.assertTrue(text.startswith(tpl.HEADER))
        self.assertTrue(tpl.source_notices() in text)

    def test_committed_file_was_regenerated_after_the_notices_changed(self):
        committed = (ROOT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        hint = "run pyinstaller glowtray.spec, then python tools/third_party_licenses.py"
        self.assertTrue(tpl.source_notices() in committed, hint)
        self.assertTrue(committed.startswith(tpl.HEADER), hint)

    def test_code_names_its_source(self):
        light = (ROOT / "app" / "light.py").read_text(encoding="utf-8")
        self.assertIn("https://github.com/benknight/hue-python-rgb-converter", light)
        self.assertIn("THIRD_PARTY_LICENSES.md", light)
        self.assertIn("Krystek", light)
        self.assertIn("Almanac for Computers", (ROOT / "app" / "sun.py").read_text(encoding="utf-8"))

    def test_exe_and_msix_carry_the_notices(self):
        spec = (ROOT / "glowtray.spec").read_text(encoding="utf-8")
        generate = '"third_party_licenses.py"), "--paths", bundled'
        self.assertIn(generate, spec)
        self.assertIn("a.datas.append((third_party_licenses.EMBEDDED_NAME, notices, \"DATA\"))", spec)
        # generated after the C runtime DLLs are dropped, so it lists what the exe really contains
        self.assertLess(spec.index("a.binaries = [entry"), spec.index(generate))
        self.assertLess(spec.index(generate), spec.index("PYZ("))
        for workflow in ("ci.yml", "release.yml"):
            text = (ROOT / ".github" / "workflows" / workflow).read_text(encoding="utf-8")
            self.assertIn("python tools/third_party_licenses.py --check-exe dist/Glowtray.exe", text, workflow)
        msix = (ROOT / "tools" / "msix.py").read_text(encoding="utf-8")
        self.assertIn('"--check-exe", os.path.join(LAYOUT, "Glowtray.exe")', msix)
        self.assertIn('"_internal/THIRD_PARTY_LICENSES.md"', msix)

    def test_settings_opens_the_bundled_notices(self):
        html = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="licBtn"', html)
        self.assertIn("api().open_licenses()", html)
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertTrue(re.search(r"def open_licenses\(self\):", main))
        self.assertIn('resource("THIRD_PARTY_LICENSES.md")', main)


if __name__ == "__main__":
    unittest.main()
