"""Windows version resource for Glowtray.exe, built from the single VERSION constant in app/main.py.

glowtray.spec passes the result to PyInstaller, so the exe's ProductName, FileVersion and ProductVersion always match
the version the app reports in Settings and the release tag (v<VERSION>). Windows shows them under Properties →
Details, and store packaging and signing tools read them, so they must not drift.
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


def msix_version(version, allow_prerelease=False):
    """The MSIX package version for VERSION: 1.3.1 -> 1.3.1.0.

    The Microsoft Store reserves the fourth part for itself ("must be left as 0"), each part must fit in 16 bits and
    the first part can't be 0. A pre-release such as 1.4.0-rc1 has no four-part form that sorts below 1.4.0, so it is
    refused unless allow_prerelease is set, which is meant for local test packages that never go to the Store."""
    m = VERSION_RE.match(version)
    if not m:
        raise ValueError(f"not a version: {version!r}")
    if "-" in version and not allow_prerelease:
        raise ValueError(f"{version} is a pre-release; the Store package needs a stable version like 1.4.0")
    parts = [int(x) for x in m.groups()]
    if parts[0] == 0:
        raise ValueError("the Microsoft Store does not accept a package version that starts with 0")
    if any(p > 65535 for p in parts):
        raise ValueError(f"every part of {version} must be 65535 or less for MSIX")
    return ".".join(map(str, parts + [0]))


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


def check_exe(path, version=None):
    """Problems with the version resource of a built exe, compared with build(version); empty if it matches."""
    import pefile  # installed with PyInstaller

    version = version or read_version()
    pe = pefile.PE(path, fast_load=True)
    try:
        pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]])
        if not getattr(pe, "VS_FIXEDFILEINFO", None):
            return [f"{path} has no version resource"]
        found = {}
        for info in (pe.FileInfo or [[]])[0]:
            if info.Key == b"StringFileInfo":
                for table in info.StringTable:
                    found.update({k.decode(): v.decode() for k, v in table.entries.items()})
        ffi = pe.VS_FIXEDFILEINFO[0]
    finally:
        pe.close()  # releases the file, so a temporary copy can be deleted on Windows
    problems = [f"{key} is {found.get(key)!r}, expected {want!r}"
                for key, want in strings(version).items() if found.get(key) != want]
    nums = numeric(version)
    want_ms, want_ls = (nums[0] << 16) | nums[1], (nums[2] << 16) | nums[3]
    if (ffi.FileVersionMS, ffi.FileVersionLS) != (want_ms, want_ls):
        problems.append("the numeric FileVersion does not match " + ".".join(map(str, nums)))
    if (ffi.ProductVersionMS, ffi.ProductVersionLS) != (want_ms, want_ls):
        problems.append("the numeric ProductVersion does not match " + ".".join(map(str, nums)))
    return problems


if __name__ == "__main__":
    import sys

    # No argument: print the version. --msix: print the MSIX package version.
    # --check <exe>: compare the exe's metadata with it (exit code 1 on mismatch).
    if sys.argv[1:] == ["--msix"]:
        print(msix_version(read_version()))
        sys.exit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--check":
        problems = check_exe(sys.argv[2])
        for p in problems:
            print(f"::error::{sys.argv[2]}: {p}")
        if not problems:
            print(f"{sys.argv[2]}: {PRODUCT_NAME} {read_version()} metadata OK")
        sys.exit(1 if problems else 0)
    print(read_version())
