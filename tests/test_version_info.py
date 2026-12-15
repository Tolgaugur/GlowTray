"""The exe's Windows version resource must match the app's VERSION and name the product consistently."""
import importlib.util
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("glowtray_version_info", ROOT / "tools" / "version_info.py")
assert SPEC is not None and SPEC.loader is not None
vi = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(vi)


class VersionInfoTests(unittest.TestCase):
    def test_reads_the_version_the_app_reports(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertEqual(vi.read_version(), re.search(r'^VERSION = "([^"]+)"', main, re.M).group(1))

    def test_numeric_fields(self):
        self.assertEqual(vi.numeric("1.2.1"), (1, 2, 1, 0))
        self.assertEqual(vi.numeric("1.3.0-rc1"), (1, 3, 0, 0))
        for bad in ("1.2", "v1.2.1", "1.2.1 beta", ""):
            with self.assertRaises(ValueError):
                vi.numeric(bad)

    def test_strings_name_the_product_and_repeat_the_version(self):
        s = vi.strings("1.2.1")
        self.assertEqual(s["ProductName"], "Glowtray")
        self.assertEqual(s["FileVersion"], "1.2.1")
        self.assertEqual(s["ProductVersion"], "1.2.1")
        self.assertEqual(s["OriginalFilename"], "Glowtray.exe")

    def test_pyinstaller_resource(self):
        try:
            import PyInstaller  # noqa: F401
        except ImportError:
            self.skipTest("PyInstaller is not installed (pip install -r requirements-dev.txt)")
        info = vi.build("1.2.1")
        self.assertEqual(info.ffi.fileVersionMS, (1 << 16) | 2)
        self.assertEqual(info.ffi.fileVersionLS, 1 << 16)
        self.assertEqual(info.ffi.productVersionMS, info.ffi.fileVersionMS)
        text = str(info)
        for key, value in vi.strings("1.2.1").items():
            self.assertIn(f"StringStruct('{key}', '{value}')", text)

    def test_spec_uses_the_generated_resource(self):
        spec = (ROOT / "glowtray.spec").read_text(encoding="utf-8")
        self.assertIn("version=version_info.build()", spec)

    def test_spec_leaves_out_the_universal_c_runtime(self):
        # PyInstaller bundles ucrtbase.dll and api-ms-win-*.dll when it finds them outside System32 (on GitHub's
        # runners, in a JDK folder on PATH); Windows 10 and 11 have them, and they belong to no bundled package
        spec = (ROOT / "glowtray.spec").read_text(encoding="utf-8")
        pattern = re.compile(re.search(r'UCRT = re\.compile\(r"(.+?)", re\.I\)', spec).group(1), re.I)
        for name in ("ucrtbase.dll", "api-ms-win-crt-runtime-l1-1-0.dll", "API-MS-WIN-CORE-FILE-L1-1-0.DLL"):
            self.assertTrue(pattern.match(name), name)
        for name in ("python311.dll", "vcruntime140.dll", "libffi-8.dll", "Python.Runtime.dll"):
            self.assertFalse(pattern.match(name), name)
        self.assertIn("a.binaries = [entry for entry in a.binaries if not UCRT.match(", spec)


if __name__ == "__main__":
    unittest.main()
