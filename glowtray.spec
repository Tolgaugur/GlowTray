# -*- mode: python ; coding: utf-8 -*-
# Build with:  pyinstaller glowtray.spec
# Paths are relative to this file, so the build works from any checkout location.
import os
import re
import sys

ROOT = os.path.abspath(SPECPATH)
APP = os.path.join(ROOT, "app")

# ProductName, FileVersion and ProductVersion come from VERSION in app/main.py
sys.path.insert(0, os.path.join(ROOT, "tools"))
import version_info  # noqa: E402

a = Analysis(
    [os.path.join(APP, "main.py")],
    pathex=[APP],
    binaries=[],
    datas=[(os.path.join(APP, "ui"), "ui")],
    hiddenimports=["pystray._win32"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

# Windows 10 and 11 include the Universal C Runtime, so Glowtray never needs its own copy. PyInstaller still bundles
# one when it finds the DLLs in a folder on PATH; on GitHub's runners that is a JDK's bin folder. Leaving them out keeps
# someone else's binaries out of Glowtray.exe and makes the build independent of what else is installed.
UCRT = re.compile(r"^(api-ms-win-.+|ucrtbase)\.dll$", re.I)
dropped = sorted(name for name, *_ in a.binaries if UCRT.match(os.path.basename(name)))
if dropped:
    print(f"Leaving out {len(dropped)} Universal C Runtime DLLs found on PATH: {', '.join(dropped)}")
a.binaries = [entry for entry in a.binaries if not UCRT.match(os.path.basename(entry[0]))]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Glowtray",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[os.path.join(APP, "icon.ico")],
    version=version_info.build(),
)
