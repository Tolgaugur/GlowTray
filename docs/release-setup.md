# Release setup

How Glowtray releases are built and published, and what has to be configured by hand outside this repository.
The exe is not code-signed; the Microsoft Store package is signed by Microsoft ([CODE_SIGNING.md](../CODE_SIGNING.md)).

## How the workflows fit together

| Workflow | Runs on | Publishes |
|---|---|---|
| [`ci.yml`](../.github/workflows/ci.yml) | every pull request and push to `main` | nothing: installs the locked dependencies, runs the tests, builds the exe and checks its version metadata and bundled licenses |
| [`release.yml`](../.github/workflows/release.yml) | a pushed `v*` tag (or a manual run, which publishes nothing) | the GitHub release, then WinGet |
| [`winget.yml`](../.github/workflows/winget.yml) | called by `release.yml` after a stable release, or by hand for an existing release | a pull request at `microsoft/winget-pkgs` |
| [`msix.yml`](../.github/workflows/msix.yml) | every pull request, push to `main` and `v*` tag, or by hand | nothing: builds and checks the unsigned MSIX package and keeps it as an artifact (90 days for tags), which is submitted to the Store by hand ([STORE_SUBMISSION.md](../STORE_SUBMISSION.md)) |

`release.yml` and `msix.yml` both start from the same tag and do not depend on each other, so a failed MSIX build
never blocks the GitHub release or WinGet, and a Store submission can happen later or not at all. Both check that the
tag is on `main` and matches `VERSION`.

`release.yml` runs three jobs:

1. **build**: checks that the tag points at a commit on `main` and equals `v` + `VERSION` in `app/main.py`, installs
   `requirements-lock.txt` with `--require-hashes`, runs the tests, builds `Glowtray.exe`, checks its version
   metadata and the licenses of everything bundled into it, and uploads it as the `Glowtray-exe` artifact.
2. **release**: computes the SHA-256, writes `Glowtray.exe.sha256` and the release notes, and publishes. It is the
   only job with write access to the repository.
3. **winget**: stable releases only.

All third-party actions are pinned to full commit SHAs. To update one, look up the commit of the new release tag
(`gh api repos/<owner>/<repo>/git/ref/tags/<tag>`, and for an annotated tag, its `object.sha`), replace the SHA and
the version comment, and let `ci.yml` run on the pull request. `tests/test_requirements.py` fails if any `uses:` line is
not pinned to a SHA.

## Reproducible dependencies

`requirements.txt` and `requirements-dev.txt` pin what Glowtray asks for, including `setuptools`. Their own
dependencies (winrt-\*, clr_loader, cffi, pycparser, bottle, proxy_tools, typing_extensions, six, and PyInstaller's
altgraph, pefile, pywin32-ctypes, packaging and pyinstaller-hooks-contrib) are pinned with SHA-256 hashes in
`requirements-lock.txt`. Without the lock they float: the committed `THIRD_PARTY_LICENSES.md` lists bottle 0.13.4,
packaging 26.3 and winrt 4.1.0, while a fresh install on 2026-12-15 resolved bottle 0.13.5, packaging 26.4 and winrt
4.2.1.

After changing either requirements file, regenerate the lock on 64-bit Windows with Python 3.11 and commit it:

```powershell
python tools/lock_requirements.py
```

Known limits:

- The lock holds the hash of the file pip picks for 64-bit Windows and Python 3.11, the only platform the release is
  built on. CI uses Python 3.11.9, the newest 3.11 that `actions/setup-python` provides for Windows.
- `proxy_tools` 0.1.0 is published only as a source archive. Its hash is checked, but pip builds it in an isolated
  environment whose build tools (setuptools, wheel) are not hash-checked.
- pip itself is the version that ships with Python 3.11.9 (24.0), and the runner image (`windows-latest`) changes
  over time.
- PyInstaller output is not bit-for-bit reproducible (it embeds timestamps), so two builds of the same tag have
  different hashes. The lock makes them contain the same code.

## GitHub: one-time settings

**Account**

- [ ] Two-factor authentication is on for every account that can push to the repository
      (*Settings → Password and authentication*).

**Repository rulesets** (*Settings → Rules → Rulesets*)

- [x] `main`: require a pull request before merging (0 required approvals while there is one maintainer), require
      the `build` status check from `CI`, block force pushes, restrict deletions, no bypass actors.
- [x] `release tags` (`refs/tags/v*`): restrict updates and deletions, block force pushes, so a release tag can't be
      moved to other code. A tag that was pushed but never released (like `v1.3.0`) can't be reused either; release
      the next version instead.

**Actions** (*Settings → Actions → General*)

- [x] *Workflow permissions*: **Read repository contents and packages permissions**. The workflows ask for write
      access only where they need it (the release job).
- [x] Turn off *Allow GitHub Actions to create and approve pull requests*.
- [x] *Actions permissions*: allow GitHub's own actions and `softprops/action-gh-release` only, and require actions
      to be pinned to a full-length commit SHA. `msix.yml` uses only GitHub's own actions, so nothing has to be added. Remove `signpath/github-action-submit-signing-request` from the
      allowed list; no workflow uses it any more.
- [x] *Fork pull request workflows*: require approval for all external contributors.

**Billing**

- [x] Actions billing works again. The v1.2.1 tag build on 2026-11-17 never started ("account is locked due to a
      billing issue"), which is why the 1.2.1 exe was uploaded by hand. Keep an eye on *Settings → Billing and
      licensing* so that no payment problem or budget limit blocks a release build.
- As of 2026-12-15 no restriction is visible: every CI and release run that day started and ran, including the
  v1.3.1 release. The repository is public, so GitHub-hosted Windows runners cost nothing; `msix.yml` adds one Windows
  job (a few minutes) per pull request, push and tag. The billing API needs the `user` token scope, so the account's
  billing settings themselves were not read; check them in the browser if a run does not start.

**Secrets and variables** (*Settings → Secrets and variables → Actions*)

| Name | Kind | Value |
|---|---|---|
| `WINGET_TOKEN` | secret | A **classic** token with the `public_repo` scope (see below) |

## WinGet

[`winget.yml`](../.github/workflows/winget.yml) submits each stable release with Microsoft's `wingetcreate`, pinned
to v1.28.1.0 and checked against its SHA-256 before it runs. `wingetcreate update` takes the latest
`Tolgaugur.Glowtray` manifest from winget-pkgs, changes the version, installer URL, hash and release notes URL, and
opens the pull request from the `Tolgaugur/winget-pkgs` fork. `WINGET_TOKEN` must be a **classic** token with the
`public_repo` scope.

**What happened with v1.2.1.** The workflow first used the `winget-releaser` action (komac), which failed twice on
2026-12-15: once with `Ref cannot be created` while creating the pull request branch (run 49512948795), and once with
a 502 from GitHub while committing the manifests (run 49522685373). Neither was a problem with the release or the
manifests. After the switch to `wingetcreate` (commit `eec7869`), run 49523394744 opened
[microsoft/winget-pkgs#507023](https://github.com/microsoft/winget-pkgs/pull/507023). WinGet users get 1.2.0 until it
is merged.

**To do**

- [ ] The manifests' `PrivacyUrl` still points at the README's *Where data is stored* section. `wingetcreate update`
      keeps it from the previous manifest, so change it once to
      `https://github.com/Tolgaugur/GlowTray/blob/main/PRIVACY.md` in #507023, or in the next submission's pull
      request; later versions inherit it.
- [ ] Give `WINGET_TOKEN` an expiry date you will notice; an expired token makes the `winget` job fail after the
      GitHub release is already published (rerun `winget.yml` by hand with the tag).

## System changes audit

Software should not change the user's system configuration without asking; certification programs and the Microsoft
Store check for this. Everything Glowtray writes outside its own `%APPDATA%\Glowtray` folder is under
`HKEY_CURRENT_USER`:

| Change | When | Assessment |
|---|---|---|
| `Software\Microsoft\Windows\CurrentVersion\Run\Glowtray` | Only when the user turns on *Settings → Start with Windows* (off by default); removed when it is turned off. At start-up Glowtray rewrites it with the current exe path if the setting is on. | Opt-in, visible in Settings and in Task Manager's startup list: compliant. |
| Deletes `...\Run\HueKontrol` | Every start-up | Removes the autostart entry of Glowtray's own earlier name. Cleanup of its own value; disclosed in PRIVACY.md. Low risk. |
| `Control Panel\NotifyIconSettings\<id>\IsPromoted` | Only when the user switches *Settings → Show icon on the taskbar* (Windows 11, built exe); otherwise only read | Opt-in, labelled as a Windows taskbar setting, and reversible from the same switch or from Windows Settings: compliant. Up to 1.2.1 Glowtray set it to 1 automatically on first start without asking; that is what the switch replaces. |

Uninstalling: the portable exe has no installer. PRIVACY.md and the README's install section tell users to
turn off *Start with Windows* before deleting the exe or running `winget uninstall`, which otherwise leaves a `Run`
entry pointing at a missing file.

The Microsoft Store version writes none of these: inside an MSIX package, HKCU writes go to a private per-package
copy, so it uses the package's StartupTask for *Start with Windows* (disabled until the user turns it on, and never
re-enabled over the user's choice in Windows), and hides the taskbar switch. Its data lives in the package's
LocalState folder, which Windows removes on uninstall ([docs/msix.md](msix.md)).

## Microsoft Store

- [x] The name *Glowtray* is reserved in Partner Center (Store ID `9PC5QW0LPS6M`, identity `TolgaUur.Glowtray`).
- [x] MSIX packaging: [docs/msix.md](msix.md). The Store signs the package; no certificate is needed.
- [x] Privacy policy URL: PRIVACY.md, which covers both versions.
- [x] First submission, age rating and listing: [STORE_SUBMISSION.md](../STORE_SUBMISSION.md). The app is live in the
      [Microsoft Store](https://apps.microsoft.com/detail/9PC5QW0LPS6M); new versions are still submitted by hand.
