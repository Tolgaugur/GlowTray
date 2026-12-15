"""The tray icon's taskbar setting is only read, except when the user switches it in Settings."""
import importlib.util
import os
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
EXE = r"C:\Tools\Glowtray\Glowtray.exe"


def load_winutil():
    if str(ROOT / "app") not in sys.path:
        sys.path.insert(0, str(ROOT / "app"))  # winutil imports appmodel
    spec = importlib.util.spec_from_file_location("glowtray_winutil", ROOT / "app" / "winutil.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeRegistry:
    """Just enough of winreg for the NotifyIconSettings code, with HKCU kept in a dict."""
    HKEY_CURRENT_USER = "HKCU"
    KEY_SET_VALUE = 0x2
    REG_DWORD = 4

    def __init__(self, keys):
        self.keys = keys  # path -> {value name: value}

    class Key:
        def __init__(self, path):
            self.path = path

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def OpenKey(self, root, path, reserved=0, access=0):
        if isinstance(root, self.Key):
            path = root.path + "\\" + path
        if path not in self.keys:
            raise FileNotFoundError(path)
        return self.Key(path)

    def EnumKey(self, key, i):
        prefix = key.path + "\\"
        children = sorted({p[len(prefix):].split("\\")[0] for p in self.keys if p.startswith(prefix)})
        if i >= len(children):
            raise OSError("no more keys")
        return children[i]

    def QueryValueEx(self, key, name):
        if name not in self.keys[key.path]:
            raise FileNotFoundError(name)
        return self.keys[key.path][name], self.REG_DWORD

    def SetValueEx(self, key, name, reserved, kind, value):
        self.keys[key.path][name] = value


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TaskbarIconTests(unittest.TestCase):
    def setUp(self):
        self.winutil = load_winutil()
        base = self.winutil.NOTIFY_ICON_SETTINGS
        self.ours, self.other = base + "\\111", base + "\\222"
        self.reg = FakeRegistry({
            base: {},
            self.ours: {"ExecutablePath": EXE},
            self.other: {"ExecutablePath": r"C:\Other\app.exe", "IsPromoted": 0},
        })
        patches = [patch.object(self.winutil, "winreg", self.reg), patch.object(sys, "frozen", True, create=True),
                   patch.object(sys, "executable", EXE)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_reading_does_not_write(self):
        before = {k: dict(v) for k, v in self.reg.keys.items()}
        self.assertFalse(self.winutil.get_tray_icon_promoted())
        self.assertEqual(self.reg.keys, before)

    def test_switch_on_and_off_changes_only_our_entry(self):
        self.assertTrue(self.winutil.set_tray_icon_promoted(True))
        self.assertEqual(self.reg.keys[self.ours]["IsPromoted"], 1)
        self.assertTrue(self.winutil.get_tray_icon_promoted())
        self.assertTrue(self.winutil.set_tray_icon_promoted(False))
        self.assertEqual(self.reg.keys[self.ours]["IsPromoted"], 0)
        self.assertEqual(self.reg.keys[self.other], {"ExecutablePath": r"C:\Other\app.exe", "IsPromoted": 0})

    def test_unavailable_without_an_entry_for_this_exe(self):
        with patch.object(sys, "executable", r"C:\Elsewhere\Glowtray.exe"):
            self.assertIsNone(self.winutil.get_tray_icon_promoted())
            self.assertFalse(self.winutil.set_tray_icon_promoted(True))
        self.assertNotIn("IsPromoted", self.reg.keys[self.ours])

    def test_unavailable_when_running_from_source(self):
        with patch.object(sys, "frozen", False):
            self.assertIsNone(self.winutil.get_tray_icon_promoted())
            self.assertFalse(self.winutil.set_tray_icon_promoted(True))
        self.assertNotIn("IsPromoted", self.reg.keys[self.ours])


class NoAutomaticChangeTests(unittest.TestCase):
    def test_only_the_settings_switch_changes_the_taskbar_setting(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertNotIn("promote_tray_icon", main)
        calls = [m.start() for m in re.finditer(r"set_tray_icon_promoted\(", main)]
        self.assertEqual(len(calls), 1)
        enclosing = re.findall(r"\n    def (\w+)\(", main[:calls[0]])[-1]
        self.assertEqual(enclosing, "set_taskbar_icon")

    def test_settings_has_the_switch(self):
        ui = (ROOT / "app" / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn('id="taskbarIcon"', ui)
        self.assertIn("api().taskbar_icon(e.target.checked)", ui)


if __name__ == "__main__":
    unittest.main()
