"""requirements-lock.txt must pin, with a hash, every package the requirements files ask for, at the same version."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r"^([A-Za-z0-9_.\-]+)==(\S+)")


def norm(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def pins(path):
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line or line.startswith("-r"):
            continue
        m = PIN.match(line)
        assert m, f"{path.name}: {line!r} is not pinned with =="
        out[norm(m.group(1))] = m.group(2)
    return out


def lock():
    text = (ROOT / "requirements-lock.txt").read_text(encoding="utf-8").replace("\\\n", " ")
    out = {}
    for line in text.splitlines():
        if line.strip() and not line.startswith("#"):
            m = PIN.match(line)
            assert m, f"requirements-lock.txt: {line!r} is not pinned with =="
            assert "--hash=sha256:" in line, f"requirements-lock.txt: {m.group(1)} has no hash"
            out[norm(m.group(1))] = m.group(2)
    return out


class LockFileTests(unittest.TestCase):
    def test_direct_requirements_are_locked_at_the_same_version(self):
        locked = lock()
        for name in ("requirements.txt", "requirements-dev.txt"):
            for pkg, version in pins(ROOT / name).items():
                self.assertEqual(locked.get(pkg), version,
                                 f"{pkg} is {version} in {name} but {locked.get(pkg)} in requirements-lock.txt; "
                                 "run python tools/lock_requirements.py")

    def test_build_tools_are_pinned(self):
        locked = lock()
        for pkg in ("pyinstaller", "setuptools", "pyinstaller-hooks-contrib", "altgraph", "pefile"):
            self.assertIn(pkg, locked)


class WorkflowPinTests(unittest.TestCase):
    def test_actions_are_pinned_to_commit_shas(self):
        for wf in (ROOT / ".github" / "workflows").glob("*.yml"):
            for ref in re.findall(r"uses:\s*(\S+)", wf.read_text(encoding="utf-8")):
                if ref.startswith("./"):
                    continue  # a workflow in this repository
                self.assertRegex(ref, r"@[0-9a-f]{40}$", f"{wf.name}: {ref} is not pinned to a commit SHA")

    def test_release_and_ci_install_from_the_lock_file(self):
        for name in ("release.yml", "ci.yml", "msix.yml"):
            text = (ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8")
            self.assertIn("pip install --require-hashes --no-deps -r requirements-lock.txt", text)
            self.assertNotIn("pip install -r requirements", text)


if __name__ == "__main__":
    unittest.main()
