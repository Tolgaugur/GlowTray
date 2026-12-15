"""The screen color temperature sync was removed: nothing of it is left in the app, and settings saved by an older
version are cleaned up when they are loaded."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import config  # noqa: E402

NAME = re.compile(r"(?i)f\.lux|fluxsync|gamma ramp")


class RemovedFeatureTests(unittest.TestCase):
    def test_no_trace_in_app_or_docs(self):
        self.assertFalse((ROOT / "app" / "fluxsync.py").exists())
        files = list((ROOT / "app").glob("*.py")) + [ROOT / "app" / "ui" / "index.html", ROOT / "tools" / "screenshots.py",
                                                    ROOT / "tools" / "store_listing.py"]
        files += [ROOT / n for n in ("README.md", "PRIVACY.md", "STORE_SUBMISSION.md", "docs/msix.md")]
        for path in files:
            self.assertIsNone(NAME.search(path.read_text(encoding="utf-8")), path.name)
        self.assertNotIn("flux", config.DEFAULTS)

    def test_no_trace_in_store_or_readme_images(self):
        for path in list((ROOT / "store-listing").glob("*.png")) + list((ROOT / "docs").glob("*.png")):
            self.assertNotIn(b"flux", path.read_bytes().lower(), path.name)

    def test_old_settings_and_rules_are_dropped(self):
        old = {"flux": {"enabled": True, "dim": True},
               "rules": [{"id": "a", "action": {"type": "flux", "on": True}},
                         {"id": "b", "action": {"type": "off"}}]}
        new = config.drop_removed(old)
        self.assertNotIn("flux", new)
        self.assertEqual([r["id"] for r in new["rules"]], ["b"])
        self.assertIn("flux", old)  # the input is not changed

    def test_settings_without_old_keys_are_unchanged(self):
        data = {"theme": "dark", "rules": [{"id": "b", "action": {"type": "off"}}]}
        self.assertEqual(config.drop_removed(data), data)
        self.assertEqual(config.drop_removed({}), {})


if __name__ == "__main__":
    unittest.main()
