"""Third-party names are used only to describe compatible hardware and software, with a disclaimer wherever the app is
presented: the panel, the README and the Store listing text."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


def text(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


class TrademarkTests(unittest.TestCase):
    def test_panel_says_it_is_independent(self):
        ui = text("app/ui/index.html")
        legal = re.search(r'<p[^>]*id="legal"[^>]*>(.*?)</p>', ui, re.S).group(1)
        self.assertIn("not affiliated with or endorsed by Signify, Philips or f.lux", legal)
        self.assertIn("Philips, Hue and f.lux are trademarks of their respective owners", legal)

    def test_readme_and_store_listing_carry_the_disclaimer(self):
        readme = text("README.md")
        self.assertIn("not affiliated with, endorsed by, or sponsored by Signify, Philips", readme)
        store = text("STORE_SUBMISSION.md")
        self.assertIn("not affiliated with or endorsed by Signify, Philips or the makers of f.lux", store)
        self.assertIn("Glowtray is not affiliated with Signify, Philips or f.lux", store)

    def test_product_name_and_identity_avoid_third_party_marks(self):
        manifest = text("packaging/msix/AppxManifest.xml")
        for tag in ("DisplayName", "PublisherDisplayName"):
            for value in re.findall(rf"<{tag}>([^<]*)</{tag}>", manifest) + re.findall(rf'{tag}="([^"]*)"', manifest):
                self.assertNotRegex(value, r"(?i)philips|\bhue\b|signify", tag)
        self.assertIn('APP_NAME = "Glowtray"', text("app/main.py"))

    def test_store_search_terms_name_no_other_product(self):
        store = text("STORE_SUBMISSION.md")
        terms = store.split("### Search terms", 1)[1].split("\n\n", 2)[1]
        self.assertNotRegex(terms, r"(?i)philips|\bhue\b|signify|f\.lux")


if __name__ == "__main__":
    unittest.main()
