"""The MSIX package for the Microsoft Store: identity, version, capabilities and the parts that must stay in step with
the app. None of these tests needs the Windows SDK; tools/msix.py build checks the built package itself."""
from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "app"))

import msix  # noqa: E402
import version_info  # noqa: E402

TEMPLATE = (ROOT / "packaging" / "msix" / "AppxManifest.xml").read_text(encoding="utf-8")

# The values Partner Center assigned to Glowtray. If one of these changes, the Store rejects the package.
PARTNER_CENTER = {
    "Name": "TolgaUur.Glowtray",
    "Publisher": "CN=B48091D6-053E-41A9-8454-0FD6B17AFA54",
    "PublisherDisplayName": "Tolga Uğur",
    "PackageFamilyName": "TolgaUur.Glowtray_h1bnwm8xgyqb8",
    "StoreId": "9PC5QW0LPS6M",
}


def manifest(version="1.3.1.0"):
    return ET.fromstring(msix.render_manifest(version).encode("utf-8"))


class IdentityTests(unittest.TestCase):
    def test_manifest_uses_the_partner_center_identity(self):
        m = manifest()
        ident = m.find("m:Identity", msix.NS)
        self.assertEqual(ident.get("Name"), PARTNER_CENTER["Name"])
        self.assertEqual(ident.get("Publisher"), PARTNER_CENTER["Publisher"])
        self.assertEqual(ident.get("ProcessorArchitecture"), "x64")
        self.assertEqual(m.findtext("m:Properties/m:PublisherDisplayName", namespaces=msix.NS),
                         PARTNER_CENTER["PublisherDisplayName"])
        self.assertEqual(m.findtext("m:Properties/m:DisplayName", namespaces=msix.NS), "Glowtray")

    def test_tool_constants_match_partner_center(self):
        self.assertEqual(msix.IDENTITY_NAME, PARTNER_CENTER["Name"])
        self.assertEqual(msix.PUBLISHER, PARTNER_CENTER["Publisher"])
        self.assertEqual(msix.PUBLISHER_DISPLAY_NAME, PARTNER_CENTER["PublisherDisplayName"])
        self.assertEqual(msix.PACKAGE_FAMILY_NAME, PARTNER_CENTER["PackageFamilyName"])
        self.assertEqual(msix.STORE_ID, PARTNER_CENTER["StoreId"])

    def test_publisher_gives_the_package_family_name(self):
        # Windows derives the family name's suffix from the Publisher; a typo in it would change the family name
        self.assertEqual(f"{PARTNER_CENTER['Name']}_{msix.publisher_id(PARTNER_CENTER['Publisher'])}",
                         PARTNER_CENTER["PackageFamilyName"])
        self.assertNotEqual(msix.publisher_id("CN=b48091d6-053e-41a9-8454-0fd6b17afa54"), "h1bnwm8xgyqb8")

    def test_manifest_is_utf8_with_the_display_name_intact(self):
        self.assertTrue(TEMPLATE.startswith('<?xml version="1.0" encoding="utf-8"?>'))
        self.assertIn("Tolga Uğur", TEMPLATE)


class VersionTests(unittest.TestCase):
    def test_four_part_version_from_the_single_source(self):
        self.assertEqual(version_info.msix_version("1.3.1"), "1.3.1.0")
        self.assertEqual(version_info.msix_version("2.10.65535"), "2.10.65535.0")
        app = version_info.read_version()
        if "-" not in app:
            self.assertEqual(version_info.msix_version(app), app + ".0")

    def test_store_rules(self):
        for bad in ("0.9.0", "1.2.65536", "1.2", "v1.2.3"):
            with self.assertRaises(ValueError, msg=bad):
                version_info.msix_version(bad)
        with self.assertRaises(ValueError):
            version_info.msix_version("1.4.0-rc1")
        self.assertEqual(version_info.msix_version("1.4.0-rc1", allow_prerelease=True), "1.4.0.0")

    def test_template_has_no_version_of_its_own(self):
        self.assertEqual(TEMPLATE.count("@VERSION@"), 1)
        self.assertIn('Version="@VERSION@"', TEMPLATE)
        self.assertEqual(manifest("1.3.1.0").find("m:Identity", msix.NS).get("Version"), "1.3.1.0")


class ManifestTests(unittest.TestCase):
    def test_capabilities_are_only_what_glowtray_needs(self):
        caps = manifest().find("m:Capabilities", msix.NS)
        found = {(el.tag.split("}")[0][1:], el.tag.split("}")[1], el.get("Name")) for el in caps}
        self.assertEqual(found, {
            (msix.NS["rescap"], "Capability", "runFullTrust"),
            (msix.NS["m"], "DeviceCapability", "bluetooth"),
            (msix.NS["m"], "DeviceCapability", "radios"),
        })
        self.assertEqual({name for *_, name in found}, msix.CAPABILITIES)

    def test_runs_as_a_full_trust_desktop_app(self):
        app = manifest().find("m:Applications/m:Application", msix.NS)
        self.assertEqual(app.get("Executable"), "Glowtray.exe")
        self.assertEqual(app.get("EntryPoint"), "Windows.FullTrustApplication")

    def test_startup_task_is_off_until_the_user_turns_it_on(self):
        import appmodel
        task = manifest().find(".//uap5:StartupTask", msix.NS)
        self.assertEqual(task.get("TaskId"), appmodel.STARTUP_TASK_ID)
        self.assertEqual(task.get("TaskId"), msix.startup_task_id())
        self.assertEqual(task.get("Enabled"), "false")
        ext = manifest().find(".//uap5:Extension", msix.NS)
        self.assertEqual(ext.get("Category"), "windows.startupTask")
        self.assertEqual(ext.get("Executable"), "Glowtray.exe")

    def test_supports_windows_10_and_11_desktop(self):
        tdf = manifest().find("m:Dependencies/m:TargetDeviceFamily", msix.NS)
        self.assertEqual(tdf.get("Name"), "Windows.Desktop")
        self.assertEqual(tdf.get("MinVersion"), "10.0.19041.0")

    def test_every_logo_in_the_manifest_is_generated(self):
        text = msix.render_manifest("1.3.1.0")
        referenced = set(re.findall(r'Assets\\(\w+)\.png', text))
        self.assertEqual(referenced, set(__import__("msix_assets").LOGOS))


class BuildToolTests(unittest.TestCase):
    def test_sdk_tools_are_pinned_with_a_hash(self):
        self.assertRegex(msix.SDK_SHA256, r"^[0-9a-f]{64}$")
        self.assertRegex(msix.SDK_VERSION, r"^\d+\.\d+\.\d+\.\d+$")
        self.assertTrue(msix.SDK_URL.startswith("https://api.nuget.org/"))
        self.assertIn(msix.SDK_VERSION, msix.SDK_URL)

    def test_store_package_is_built_unsigned_and_test_copies_go_elsewhere(self):
        self.assertNotEqual(Path(msix.OUT).resolve(), Path(msix.TEST_OUT).resolve())
        source = (ROOT / "tools" / "msix.py").read_text(encoding="utf-8")
        build = source[source.index("def build("):source.index("# ---------- check")]
        self.assertNotIn("signtool", build)

    def test_signing_material_is_refused_in_a_package(self):
        for name in ("GlowtrayTest.pfx", "signing.key", "x/.git/config", "build.snk"):
            self.assertTrue(msix.FORBIDDEN.search(name), name)
        for name in ("Glowtray.exe", "_internal/certifi/cacert.pem", "Assets/StoreLogo.scale-100.png"):
            self.assertFalse(msix.FORBIDDEN.search(name), name)

    def test_signing_material_is_ignored_by_git(self):
        ignore = (ROOT / ".gitignore").read_text(encoding="utf-8").split()
        for pattern in ("*.pfx", "*.p12", "*.pvk", "*.cer"):
            self.assertIn(pattern, ignore)

    def test_spec_builds_both_layouts_from_one_analysis_without_upx(self):
        spec = (ROOT / "glowtray.spec").read_text(encoding="utf-8")
        self.assertEqual(spec.count("Analysis("), 1)
        self.assertIn("if options.onedir:", spec)
        self.assertIn("COLLECT(", spec)
        self.assertNotIn("upx=True", spec)


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class AssetTests(unittest.TestCase):
    def test_logos_have_the_sizes_their_names_promise(self):
        import tempfile
        from PIL import Image

        import msix_assets
        with tempfile.TemporaryDirectory() as tmp:
            names = msix_assets.package_assets(tmp)
            self.assertEqual(len(names), len(msix_assets.LOGOS) * len(msix_assets.SCALES)
                             + len(msix_assets.TARGET_SIZES) * 3)
            for name in names:
                with Image.open(Path(tmp) / name) as img:
                    w, h = img.size
                    self.assertEqual(img.mode, "RGBA")
                m = re.match(r"(\w+)\.(?:scale-(\d+)|targetsize-(\d+))", name)
                base, scale, target = m.groups()
                if target:
                    self.assertEqual((w, h), (int(target), int(target)), name)
                else:
                    bw, bh, *_ = msix_assets.LOGOS[base]
                    self.assertEqual((w, h), (round(bw * int(scale) / 100), round(bh * int(scale) / 100)), name)


if __name__ == "__main__":
    unittest.main()
