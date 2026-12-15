"""Portable exe and Microsoft Store (MSIX) version: data folder, settings migration, Start with Windows and the taskbar
switch. The packaged case is simulated by patching appmodel; nothing here touches the real registry or AppData."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import appmodel  # noqa: E402

FAMILY = "TolgaUur.Glowtray_h1bnwm8xgyqb8"
ENV = {"APPDATA": r"C:\Users\u\AppData\Roaming", "LOCALAPPDATA": r"C:\Users\u\AppData\Local"}


def load(name):
    spec = importlib.util.spec_from_file_location(f"glowtray_{name}", ROOT / "app" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DataDirTests(unittest.TestCase):
    def test_portable_keeps_the_folder_it_always_used(self):
        self.assertEqual(appmodel.data_dir(ENV, family=None), r"C:\Users\u\AppData\Roaming\Glowtray")
        self.assertEqual(appmodel.portable_data_dir(ENV), r"C:\Users\u\AppData\Roaming\Glowtray")

    def test_packaged_uses_its_own_local_state(self):
        self.assertEqual(appmodel.data_dir(ENV, family=FAMILY),
                         rf"C:\Users\u\AppData\Local\Packages\{FAMILY}\LocalState")

    @unittest.skipUnless(sys.platform == "win32", "Windows only")
    def test_this_process_is_not_packaged(self):
        # The tests run from source, so every packaged code path must stay off here
        self.assertIsNone(appmodel.package_family_name())
        self.assertFalse(appmodel.is_packaged())
        self.assertIsNone(appmodel.startup_task_state())
        self.assertIsNone(appmodel.set_startup_task(True))
        self.assertFalse(appmodel.launched_by_startup_task())


class MigrationTests(unittest.TestCase):
    def setUp(self):
        self.config = load("config")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.store, self.portable, self.legacy = (self.tmp / n for n in ("LocalState", "Glowtray", "HueKontrol"))

    def write(self, folder, name, data):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(json.dumps(data), encoding="utf-8")

    def migrate(self):
        return self.config._migrate_legacy(str(self.store), [str(self.portable), str(self.legacy)])

    def test_store_version_starts_from_the_portable_settings_and_leaves_them_alone(self):
        self.write(self.portable, "config.json", {"theme": "dark"})
        self.write(self.portable, "stats.json", {"days": {}})
        self.write(self.legacy, "config.json", {"theme": "light"})
        self.assertEqual(self.migrate(), str(self.portable))
        self.assertEqual(json.loads((self.store / "config.json").read_text(encoding="utf-8")), {"theme": "dark"})
        self.assertTrue((self.store / "stats.json").is_file())
        self.assertTrue((self.portable / "config.json").is_file(), "the portable settings must not be moved")

    def test_never_overwrites_existing_settings(self):
        self.write(self.store, "config.json", {"theme": "light"})
        self.write(self.portable, "config.json", {"theme": "dark"})
        self.assertIsNone(self.migrate())
        self.assertEqual(json.loads((self.store / "config.json").read_text(encoding="utf-8")), {"theme": "light"})

    def test_a_log_file_alone_does_not_block_the_copy(self):
        self.write(self.store, "glowtray.log", "")
        self.write(self.portable, "config.json", {"theme": "dark"})
        self.assertEqual(self.migrate(), str(self.portable))

    def test_falls_back_to_the_pre_rename_folder_and_copies_stats_alone(self):
        self.write(self.legacy, "stats.json", {"days": {}})
        self.assertEqual(self.migrate(), str(self.legacy))
        self.assertTrue((self.store / "stats.json").is_file())
        self.assertFalse((self.store / "config.json").exists())

    def test_nothing_to_copy(self):
        self.assertIsNone(self.migrate())
        self.assertFalse(self.store.exists())

    def test_portable_exe_only_looks_at_the_pre_rename_folder(self):
        sources = self.config.migration_sources(str(self.portable), str(self.portable), str(self.legacy))
        self.assertEqual(sources, [str(self.legacy)])
        sources = self.config.migration_sources(str(self.store), str(self.portable), str(self.legacy))
        self.assertEqual(sources, [str(self.portable), str(self.legacy)])


class FakeRunKey:
    """Just enough of winreg for the Run key."""
    HKEY_CURRENT_USER = "HKCU"
    KEY_SET_VALUE = 0x2
    REG_SZ = 1

    def __init__(self):
        self.values = {}
        self.writes = 0

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def OpenKey(self, root, path, reserved=0, access=0):
        return self.Key()

    def QueryValueEx(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        return self.values[name], self.REG_SZ

    def SetValueEx(self, key, name, reserved, kind, value):
        self.writes += 1
        self.values[name] = value

    def DeleteValue(self, key, name):
        self.writes += 1
        if name not in self.values:
            raise FileNotFoundError(name)
        del self.values[name]


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class StartWithWindowsTests(unittest.TestCase):
    def setUp(self):
        self.winutil = load("winutil")
        self.reg = FakeRunKey()
        self.task_calls = []
        self.task_state = "disabled"

        def set_task(enabled):
            self.task_calls.append(enabled)
            if self.task_state != "disabled_by_user":
                self.task_state = "enabled" if enabled else "disabled"
            return self.task_state

        for p in (patch.object(self.winutil, "winreg", self.reg), patch.object(sys, "frozen", True, create=True),
                  patch.object(sys, "executable", r"C:\Tools\Glowtray.exe"),
                  patch.object(appmodel, "set_startup_task", set_task),
                  patch.object(appmodel, "startup_task_state", lambda: self.task_state)):
            p.start()
            self.addCleanup(p.stop)

    def packaged(self, on=True):
        p = patch.object(appmodel, "package_family_name", lambda: FAMILY if on else None)
        p.start()
        self.addCleanup(p.stop)

    def test_portable_uses_the_run_key(self):
        self.packaged(False)
        self.assertTrue(self.winutil.set_autostart(True))
        self.assertEqual(self.reg.values["Glowtray"], r'"C:\Tools\Glowtray.exe" --tray')
        self.assertTrue(self.winutil.get_autostart())
        self.winutil.sync_autostart(False)
        self.assertNotIn("Glowtray", self.reg.values)
        self.assertEqual(self.task_calls, [])

    def test_store_version_uses_the_startup_task_and_never_the_registry(self):
        self.packaged()
        self.assertTrue(self.winutil.set_autostart(True))
        self.assertTrue(self.winutil.get_autostart())
        self.assertTrue(self.winutil.set_autostart(False))
        self.assertFalse(self.winutil.get_autostart())
        self.assertEqual(self.task_calls, [True, False])
        self.assertEqual(self.reg.writes, 0)

    def test_store_version_does_not_resync_at_start_up(self):
        # The user may have changed the startup task in Windows Settings; the app's own copy must not override it
        self.packaged()
        self.winutil.sync_autostart(True)
        self.assertEqual(self.task_calls, [])
        self.assertEqual(self.reg.writes, 0)

    def test_store_version_respects_a_startup_turned_off_in_windows(self):
        self.packaged()
        self.task_state = "disabled_by_user"
        self.assertFalse(self.winutil.set_autostart(True))
        self.assertFalse(self.winutil.get_autostart())
        self.assertIn("Windows Settings → Apps → Startup", self.winutil.autostart_blocked())

    def test_no_note_when_nothing_blocks_it(self):
        self.packaged()
        self.assertIsNone(self.winutil.autostart_blocked())
        self.packaged(False)
        self.assertIsNone(self.winutil.autostart_blocked())

    def test_taskbar_switch_is_hidden_in_the_store_version(self):
        self.packaged()
        self.assertIsNone(self.winutil.get_tray_icon_promoted())
        self.assertFalse(self.winutil.set_tray_icon_promoted(True))


class MainTests(unittest.TestCase):
    def test_startup_task_launch_starts_in_the_tray(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('start_hidden = "--tray" in sys.argv or appmodel.launched_by_startup_task()', main)
        self.assertIn("winutil.sync_autostart(cfg[\"autostart\"])", main)
        self.assertNotIn("winutil.set_autostart(cfg[", main)

    def test_webview2_data_stays_out_of_the_install_folder(self):
        main = (ROOT / "app" / "main.py").read_text(encoding="utf-8")
        self.assertIn('storage = os.path.join(APP_DIR, "WebView2") if appmodel.is_packaged() else None', main)
        self.assertIn("private_mode=True, storage_path=storage", main)


if __name__ == "__main__":
    unittest.main()
