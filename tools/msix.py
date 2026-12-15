"""Build, check and test-sign the Microsoft Store (MSIX) package of Glowtray.

    python tools/msix.py build                 build dist/msix/Glowtray_<version>_x64.msix for Partner Center
    python tools/msix.py check <package.msix>  check identity, version and contents of a package
    python tools/msix.py sign-test --pfx <pfx> sign a copy for local installation, in dist/msix-test/

Run it on 64-bit Windows in the environment the release uses (pip install --require-hashes --no-deps -r
requirements-lock.txt). It builds from the current checkout:

1. PyInstaller runs glowtray.spec with --onedir: the same Analysis as the portable exe, as a folder.
2. The package layout gets that folder, AppxManifest.xml from packaging/msix with the version derived from VERSION
   in app/main.py, the logos (tools/msix_assets.py), LICENSE.txt and a THIRD_PARTY_LICENSES.md for this build.
3. MakePri indexes the logos into resources.pri, MakeAppx packs and validates the layout.
4. The package is checked (see check) and its SHA-256 is written next to it.

The package is not signed: the Microsoft Store signs it when the submission passes certification. MakeAppx, MakePri and
SignTool come from Microsoft's Microsoft.Windows.SDK.BuildTools NuGet package at a fixed version, checked against its
SHA-256, so no Windows SDK installation is needed and every build uses the same tools. --sdk-bin uses another folder
with these tools instead, such as an installed Windows SDK. docs/msix.md has the details.
"""
import argparse
import ast
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import msix_assets  # noqa: E402
import third_party_licenses  # noqa: E402
import version_info  # noqa: E402

# Product identity from Partner Center (Product management → Product identity). The manifest must match exactly.
IDENTITY_NAME = "TolgaUur.Glowtray"
PUBLISHER = "CN=B48091D6-053E-41A9-8454-0FD6B17AFA54"
PUBLISHER_DISPLAY_NAME = "Tolga Uğur"
PACKAGE_FAMILY_NAME = "TolgaUur.Glowtray_h1bnwm8xgyqb8"
STORE_ID = "9PC5QW0LPS6M"
ARCH = "x64"

MANIFEST_TEMPLATE = os.path.join(ROOT, "packaging", "msix", "AppxManifest.xml")
BUILD = os.path.join(ROOT, "build", "msix")
PYI_WORK = os.path.join(BUILD, "pyinstaller", "work")
PYI_DIST = os.path.join(BUILD, "pyinstaller", "dist")
LAYOUT = os.path.join(BUILD, "layout")
PRI_ROOT = os.path.join(BUILD, "pri")
OUT = os.path.join(ROOT, "dist", "msix")
TEST_OUT = os.path.join(ROOT, "dist", "msix-test")

SDK_PACKAGE = "Microsoft.Windows.SDK.BuildTools"
SDK_VERSION = "10.0.28000.3231"
SDK_SHA256 = "8a4264ae5b6294fbe74718f954fe276a5ee88c0df2b2483a6e5f53ce2be963d0"
SDK_URL = (f"https://api.nuget.org/v3-flatcontainer/{SDK_PACKAGE.lower()}/{SDK_VERSION}/"
           f"{SDK_PACKAGE.lower()}.{SDK_VERSION}.nupkg")
SDK_BIN = "bin/10.0.28000.0/x64"
SDK_TOOLS = ("makeappx.exe", "makepri.exe", "signtool.exe")

NS = {
    "m": "http://schemas.microsoft.com/appx/manifest/foundation/windows10",
    "uap": "http://schemas.microsoft.com/appx/manifest/uap/windows10",
    "uap5": "http://schemas.microsoft.com/appx/manifest/uap/windows10/5",
    "rescap": "http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities",
}
CAPABILITIES = {"runFullTrust", "bluetooth", "radios"}
# Files a package must never contain: signing material, and leftovers of a source checkout
FORBIDDEN = re.compile(r"\.(pfx|p12|pvk|snk|key)$|(^|/)(\.git|\.env)(/|$)", re.I)


def log(msg):
    print(f"[msix] {msg}", flush=True)


def run(cmd, **kw):
    log(" ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd))
    subprocess.run([str(c) for c in cmd], check=True, **kw)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def publisher_id(publisher):
    """The 13-character publisher ID in a package family name, computed from the Publisher the way Windows does:
    the first 8 bytes of SHA-256 over the UTF-16LE publisher, as 13 groups of 5 bits in Crockford's base32."""
    digest = hashlib.sha256(publisher.encode("utf-16-le")).digest()[:8]
    bits = int.from_bytes(digest, "big") << 1  # 64 bits padded to 65
    alphabet = "0123456789abcdefghjkmnpqrstvwxyz"
    return "".join(alphabet[(bits >> (5 * i)) & 31] for i in range(12, -1, -1))


def startup_task_id():
    """STARTUP_TASK_ID in app/appmodel.py, read without importing the app."""
    path = os.path.join(ROOT, "app", "appmodel.py")
    with open(path, encoding="utf-8") as f:
        for node in ast.parse(f.read(), path).body:
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "STARTUP_TASK_ID" for t in node.targets):
                return ast.literal_eval(node.value)
    raise ValueError("no STARTUP_TASK_ID in app/appmodel.py")


# ---------- SDK tools ----------

def sdk_tools(sdk_bin=None):
    """Paths of makeappx, makepri and signtool: from sdk_bin, or from the pinned NuGet package (downloaded once to
    build/msix/sdk and checked against SDK_SHA256)."""
    if not sdk_bin:
        sdk_bin = os.path.join(BUILD, "sdk", SDK_VERSION, *SDK_BIN.split("/"))
        if not all(os.path.isfile(os.path.join(sdk_bin, t)) for t in SDK_TOOLS):
            fetch_sdk(os.path.join(BUILD, "sdk", SDK_VERSION))
    tools = {t.split(".")[0]: os.path.join(sdk_bin, t) for t in SDK_TOOLS}
    missing = [p for p in tools.values() if not os.path.isfile(p)]
    if missing:
        sys.exit("Windows SDK tools not found: " + ", ".join(missing))
    return tools


def fetch_sdk(dest):
    os.makedirs(dest, exist_ok=True)
    nupkg = os.path.join(dest, "buildtools.nupkg")
    if not os.path.isfile(nupkg) or sha256(nupkg) != SDK_SHA256:
        log(f"downloading {SDK_PACKAGE} {SDK_VERSION} from nuget.org")
        with urllib.request.urlopen(SDK_URL, timeout=120) as r, open(nupkg + ".part", "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(nupkg + ".part", nupkg)
    got = sha256(nupkg)
    if got != SDK_SHA256:
        os.remove(nupkg)
        sys.exit(f"{SDK_PACKAGE} {SDK_VERSION} has SHA-256 {got}, expected {SDK_SHA256}")
    with zipfile.ZipFile(nupkg) as z:
        for name in z.namelist():
            if name.startswith(SDK_BIN + "/"):
                z.extract(name, dest)
    log(f"{SDK_PACKAGE} {SDK_VERSION} ready (SHA-256 verified)")


# ---------- build ----------

def render_manifest(version):
    with open(MANIFEST_TEMPLATE, encoding="utf-8") as f:
        text = f.read()
    if text.count("@VERSION@") != 1:
        raise ValueError(f"{MANIFEST_TEMPLATE} must contain @VERSION@ once")
    return text.replace("@VERSION@", version)


def single_pri(priconfig):
    """Drop the <packaging> section MakePri's default configuration has: it splits the scales into separate
    resources.scale-*.pri files meant for resource packages in a bundle. A single .msix needs them all in one file."""
    tree = ET.parse(priconfig)
    root = tree.getroot()
    for el in root.findall("packaging"):
        root.remove(el)
    tree.write(priconfig, encoding="utf-8", xml_declaration=True)


def build(args):
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        sys.exit("Build the MSIX package on 64-bit Windows")
    app_version = version_info.read_version()
    version = version_info.msix_version(app_version, allow_prerelease=args.allow_prerelease)
    log(f"Glowtray {app_version} -> package version {version}")
    tools = sdk_tools(args.sdk_bin)

    if not args.skip_pyinstaller:
        run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--workpath", PYI_WORK,
             "--distpath", PYI_DIST, os.path.join(ROOT, "glowtray.spec"), "--", "--onedir"], cwd=ROOT)
    app_dir = os.path.join(PYI_DIST, "Glowtray")
    exe = os.path.join(app_dir, "Glowtray.exe")
    if not os.path.isfile(exe):
        sys.exit(f"{exe} not found; run without --skip-pyinstaller")
    problems = version_info.check_exe(exe, app_version)
    if problems:
        sys.exit(f"{exe}: " + "; ".join(problems))

    log(f"assembling {LAYOUT}")
    shutil.rmtree(LAYOUT, ignore_errors=True)
    shutil.copytree(app_dir, LAYOUT)
    with open(os.path.join(LAYOUT, "AppxManifest.xml"), "w", encoding="utf-8", newline="\r\n") as f:
        f.write(render_manifest(version))
    shutil.copyfile(os.path.join(ROOT, "LICENSE"), os.path.join(LAYOUT, "LICENSE.txt"))
    # Written from this build's own PyInstaller output, and checked against the copy the spec put in _internal
    run([sys.executable, os.path.join(ROOT, "tools", "third_party_licenses.py"),
         "--build", os.path.join(PYI_WORK, "glowtray"), "--out", os.path.join(LAYOUT, "THIRD_PARTY_LICENSES.md"),
         "--check-exe", os.path.join(LAYOUT, "Glowtray.exe")])

    # MakePri indexes only the logos: a project root with the whole app in it would turn every DLL into a resource
    shutil.rmtree(PRI_ROOT, ignore_errors=True)
    names = msix_assets.package_assets(os.path.join(PRI_ROOT, "Assets"))
    shutil.copytree(os.path.join(PRI_ROOT, "Assets"), os.path.join(LAYOUT, "Assets"))
    log(f"{len(names)} logos generated")
    priconfig = os.path.join(BUILD, "priconfig.xml")
    run([tools["makepri"], "createconfig", "/cf", priconfig, "/dq", "en-US", "/pv", "10.0.0", "/o"])
    single_pri(priconfig)
    run([tools["makepri"], "new", "/pr", PRI_ROOT, "/cf", priconfig, "/mn", os.path.join(LAYOUT, "AppxManifest.xml"),
         "/of", os.path.join(LAYOUT, "resources.pri"), "/o"])

    os.makedirs(OUT, exist_ok=True)
    package = os.path.join(OUT, f"Glowtray_{version}_{ARCH}.msix")
    # /h SHA256 is the block map hash the Store requires; without /nv MakeAppx validates the manifest and layout
    run([tools["makeappx"], "pack", "/h", "SHA256", "/d", LAYOUT, "/p", package, "/o"])

    problems = check_package(package, version, signed=False)
    if problems:
        sys.exit("\n".join(f"::error::{package}: {p}" for p in problems))
    digest = sha256(package)
    with open(package + ".sha256", "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{digest}  {os.path.basename(package)}\n")
    listing = msix_assets.listing_images(os.path.join(OUT, "store-listing"))
    log(f"{package}\n  SHA-256 {digest}\n  unsigned, for Partner Center; Microsoft signs it after certification\n"
        f"  Store listing images: {', '.join(listing)} in {os.path.join(OUT, 'store-listing')}")


# ---------- check ----------

def check_package(package, version=None, signed=False):
    """Problems with a built package; empty if it is what Partner Center expects."""
    version = version or version_info.msix_version(version_info.read_version(), allow_prerelease=True)
    problems = []
    with zipfile.ZipFile(package) as z:
        names = set(z.namelist())
        manifest = ET.fromstring(z.read("AppxManifest.xml"))
        with tempfile.TemporaryDirectory() as tmp:
            z.extract("Glowtray.exe", tmp)
            problems += [f"Glowtray.exe: {p}" for p in
                         version_info.check_exe(os.path.join(tmp, "Glowtray.exe"), version_info.read_version())]

    ident = manifest.find("m:Identity", NS)
    want = {"Name": IDENTITY_NAME, "Publisher": PUBLISHER, "Version": version, "ProcessorArchitecture": ARCH}
    for key, value in want.items():
        if ident is None or ident.get(key) != value:
            problems.append(f"Identity {key} is {None if ident is None else ident.get(key)!r}, expected {value!r}")
    if f"{IDENTITY_NAME}_{publisher_id(PUBLISHER)}" != PACKAGE_FAMILY_NAME:
        problems.append(f"the Publisher does not give the package family name {PACKAGE_FAMILY_NAME}")
    pdn = manifest.findtext("m:Properties/m:PublisherDisplayName", namespaces=NS)
    if pdn != PUBLISHER_DISPLAY_NAME:
        problems.append(f"PublisherDisplayName is {pdn!r}, expected {PUBLISHER_DISPLAY_NAME!r}")

    app = manifest.find("m:Applications/m:Application", NS)
    if app is None or app.get("Executable") != "Glowtray.exe" or app.get("EntryPoint") != "Windows.FullTrustApplication":
        problems.append("the Application must run Glowtray.exe as Windows.FullTrustApplication")
    task = manifest.find(".//uap5:StartupTask", NS)
    if task is None or task.get("TaskId") != startup_task_id() or task.get("Enabled") != "false":
        problems.append(f"the StartupTask must have TaskId {startup_task_id()!r} and be disabled until the user turns "
                        "it on")
    caps = {c.get("Name") for c in manifest.find("m:Capabilities", NS)}
    if caps != CAPABILITIES:
        problems.append(f"capabilities are {sorted(caps)}, expected exactly {sorted(CAPABILITIES)}")

    required = {"Glowtray.exe", "_internal/ui/index.html", "resources.pri", "LICENSE.txt", "THIRD_PARTY_LICENSES.md",
                "_internal/THIRD_PARTY_LICENSES.md", "AppxBlockMap.xml", "[Content_Types].xml"}
    problems += [f"{n} is missing" for n in sorted(required - names)]
    if "THIRD_PARTY_LICENSES.md" in names:
        with zipfile.ZipFile(package) as z:
            notices = z.read("THIRD_PARTY_LICENSES.md").decode("utf-8")
        if third_party_licenses.source_notices() not in notices:
            problems.append("THIRD_PARTY_LICENSES.md lacks the notices from tools/licenses/source-notices.md")
    for logo in msix_assets.LOGOS:
        if not any(n.startswith(f"Assets/{logo}.") for n in names):
            problems.append(f"no Assets/{logo}.* image")
    problems += [f"{n} must not be in the package" for n in sorted(names) if FORBIDDEN.search(n)]
    if ("AppxSignature.p7x" in names) != signed:
        problems.append("the package is signed; the Store package must be unsigned" if not signed
                        else "the package is not signed")
    return problems


def check(args):
    problems = check_package(args.package, signed=args.signed)
    for p in problems:
        print(f"::error::{args.package}: {p}")
    if problems:
        sys.exit(1)
    log(f"{args.package}: OK")


# ---------- test signing ----------

def sign_test(args):
    """Sign a copy of the Store package with a local test certificate (packaging/msix/New-TestCertificate.ps1).

    The Store package itself stays unsigned and untouched: the signed copy goes to dist/msix-test with
    _test-signed in its name, and must never be uploaded to Partner Center or published anywhere."""
    version = version_info.msix_version(version_info.read_version(), allow_prerelease=True)
    source = args.package or os.path.join(OUT, f"Glowtray_{version}_{ARCH}.msix")
    if not os.path.isfile(source):
        sys.exit(f"{source} not found; run python tools/msix.py build first")
    if not os.path.isfile(args.pfx):
        sys.exit(f"{args.pfx} not found; create it with packaging/msix/New-TestCertificate.ps1")
    if os.path.normcase(os.path.abspath(args.pfx)).startswith(os.path.normcase(ROOT) + os.sep):
        sys.exit("Keep the test certificate outside the repository")
    tools = sdk_tools(args.sdk_bin)
    os.makedirs(TEST_OUT, exist_ok=True)
    target = os.path.join(TEST_OUT, os.path.basename(source).replace(".msix", "_test-signed.msix"))
    shutil.copyfile(source, target)
    cmd = [tools["signtool"], "sign", "/fd", "SHA256", "/f", args.pfx]
    password = os.environ.get("GLOWTRAY_TEST_CERT_PASSWORD")
    if password:
        cmd += ["/p", password]
    print(f"[msix] signtool sign /fd SHA256 /f {args.pfx} {target}", flush=True)  # without the password
    subprocess.run(cmd + [target], check=True)
    problems = check_package(target, version, signed=True)
    if problems:
        sys.exit("\n".join(problems))
    log(f"{target}: test-signed. Install it only on a test PC that trusts the test certificate (docs/msix.md).")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("build", help="build the Store package")
    p.add_argument("--skip-pyinstaller", action="store_true", help="reuse the last --onedir build")
    p.add_argument("--allow-prerelease", action="store_true",
                   help="build a pre-release VERSION as x.y.z.0 (local tests only, never for the Store)")
    p.add_argument("--sdk-bin", help="folder with makeappx.exe, makepri.exe and signtool.exe")
    p.set_defaults(func=build)
    p = sub.add_parser("check", help="check a built package")
    p.add_argument("package")
    p.add_argument("--signed", action="store_true", help="expect a signed (test) package")
    p.set_defaults(func=check)
    p = sub.add_parser("sign-test", help="sign a copy with a local test certificate")
    p.add_argument("--pfx", required=True, help="test certificate (password in GLOWTRAY_TEST_CERT_PASSWORD)")
    p.add_argument("--package", help="package to copy and sign (default: the one build made)")
    p.add_argument("--sdk-bin", help="folder with signtool.exe")
    p.set_defaults(func=sign_test)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
