"""Windows version resource for Glowtray.exe, built from the single VERSION constant in app/main.py.

glowtray.spec passes the result to PyInstaller, so the exe's ProductName, FileVersion and ProductVersion always match
the version the app reports in Settings and the release tag (v<VERSION>). SignPath's artifact configuration checks
ProductName and ProductVersion, so they must not drift.
"""
import ast
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN = os.path.join(ROOT, "app", "main.py")

PRODUCT_NAME = "Glowtray"
FILE_DESCRIPTION = "Glowtray"
COMPANY_NAME = "Tolgaugur"  # the copyright holder in LICENSE
COPYRIGHT = "Copyright (c) 2026 Tolgaugur. MIT License."
ORIGINAL_FILENAME = "Glowtray.exe"
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)(?:-[0-9A-Za-z.]+)?$")


def read_version(path=MAIN):
    """The VERSION string assigned in app/main.py, read without importing the app."""
    with open(path, encoding="utf-8") as f:
        tree = ast.parse(f.read(), path)
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "VERSION" for t in node.targets):
            value = ast.literal_eval(node.value)
            if not isinstance(value, str) or not VERSION_RE.match(value):
                raise ValueError(f"VERSION in {path} must look like 1.2.3 or 1.2.3-rc1, not {value!r}")
            return value
    raise ValueError(f"no VERSION constant in {path}")


def numeric(version):
    """(major, minor, patch, 0) for the fixed-size FileVersion/ProductVersion fields."""
    m = VERSION_RE.match(version)
    if not m:
        raise ValueError(f"not a version: {version!r}")
    return tuple(int(x) for x in m.groups()) + (0,)


def strings(version):
    """The StringFileInfo entries, as Windows shows them under Properties → Details."""
    return {
        "CompanyName": COMPANY_NAME,
        "FileDescription": FILE_DESCRIPTION,
        "FileVersion": version,
        "InternalName": PRODUCT_NAME,
        "LegalCopyright": COPYRIGHT,
        "OriginalFilename": ORIGINAL_FILENAME,
        "ProductName": PRODUCT_NAME,
        "ProductVersion": version,
    }


def build(version=None):
    """A PyInstaller VSVersionInfo for the given version (default: the one in app/main.py)."""
    from PyInstaller.utils.win32.versioninfo import (FixedFileInfo, StringFileInfo, StringStruct, StringTable,
                                                     VarFileInfo, VarStruct, VSVersionInfo)

    version = version or read_version()
    nums = numeric(version)
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=nums, prodvers=nums, mask=0x3F, flags=0x0, OS=0x40004, fileType=0x1,
                          subtype=0x0, date=(0, 0)),
        kids=[
            StringFileInfo([StringTable("040904B0", [StringStruct(k, v) for k, v in strings(version).items()])]),
            VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
        ],
    )


if __name__ == "__main__":
    print(read_version())
