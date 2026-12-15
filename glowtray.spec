# -*- mode: python ; coding: utf-8 -*-
# Portable exe (GitHub Releases, WinGet):   pyinstaller glowtray.spec
#   -> dist/Glowtray.exe, one self-extracting file
# Folder for the MSIX package (Store):      pyinstaller glowtray.spec -- --onedir
#   -> dist/Glowtray/Glowtray.exe plus its _internal folder; tools/msix.py runs this with its own work and dist paths
# Both are built from the same Analysis, so they contain the same code and the same third-party files.
# Paths are relative to this file, so the build works from any checkout location.
import argparse
import os
import re
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--onedir", action="store_true",
                    help="build a folder instead of one file: the layout the MSIX package needs")
options = parser.parse_args()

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

# The licenses of everything bundled, plus the notices for third-party code in Glowtray's own source, go into the exe
# itself: WinGet installs the portable exe alone, and Settings → Licenses opens this copy. The script runs in its own
# process, which sees the installed packages the way the check after the build does (here setuptools has put its
# vendored packages on sys.path). tools/third_party_licenses.py --check-exe confirms that this copy matches the
# THIRD_PARTY_LICENSES.md published next to the exe and in the MSIX package.
import json  # noqa: E402
import subprocess  # noqa: E402

import third_party_licenses  # noqa: E402

notices = os.path.join(workpath, third_party_licenses.EMBEDDED_NAME)
bundled = os.path.join(workpath, "bundled-files.json")
with open(bundled, "w", encoding="utf-8") as f:
    json.dump([entry[1] for entry in a.pure + a.scripts + a.binaries + a.datas], f)
subprocess.run([sys.executable, os.path.join(ROOT, "tools", "third_party_licenses.py"), "--paths", bundled,
                "--build", workpath, "--out", notices], check=True)
a.datas.append((third_party_licenses.EMBEDDED_NAME, notices, "DATA"))

pyz = PYZ(a.pure)

# UPX stays off. PyInstaller only uses it when upx.exe is on PATH, which GitHub's runners don't have, so releases
# never were compressed; turning it off makes that explicit and keeps a build machine with UPX from producing a
# different, packed exe, which antivirus engines flag more often.
EXE_OPTIONS = dict(
    name="Glowtray",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=[os.path.join(APP, "icon.ico")],
    version=version_info.build(),
)

if options.onedir:
    # The MSIX package installs to a read-only folder; the app runs from there without extracting itself to %TEMP%
    # on every start
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, **EXE_OPTIONS)
    coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, upx_exclude=[], name="Glowtray")
else:
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], upx_exclude=[], runtime_tmpdir=None, **EXE_OPTIONS)
