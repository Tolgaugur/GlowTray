# Code signing

*Last updated: 2026-12-22.* What is signed, by whom, and how to check what you downloaded.

| Channel | File | Signed? |
|---|---|---|
| [GitHub Releases](https://github.com/Tolgaugur/GlowTray/releases) | `Glowtray.exe` | **No** |
| WinGet (`Tolgaugur.Glowtray`) | the same `Glowtray.exe` from GitHub Releases | **No** |
| [Microsoft Store](https://apps.microsoft.com/detail/9PC5QW0LPS6M) | MSIX package | **Yes, by Microsoft**, after the package passes Store certification |

## Portable exe: unsigned

`Glowtray.exe` has no Authenticode signature, so Windows SmartScreen may warn before it runs (*More info → Run
anyway*). Instead:

- Every release is built by GitHub Actions ([`release.yml`](.github/workflows/release.yml)) from a tag that must point
  at a commit on `main`, with every dependency pinned by version and hash, and the release notes give the exe's
  SHA-256 with a command to check it. WinGet checks the same hash before it installs.
- Release tags are protected and cannot be moved. A published file is never replaced: a fix is always a new version.
- You can [build the exe yourself](README.md#building-the-exe) from the source.

**SignPath Foundation.** Glowtray applied to the SignPath Foundation's free code signing program for open-source
projects. The application was declined because the project does not yet have enough public visibility and community
adoption. The signing preparation that depended on it was removed again (see the [changelog](CHANGELOG.md)). Glowtray
may apply again later; until then the exe stays unsigned. No commercial code signing certificate is used or planned.

## Microsoft Store package: signed by Microsoft

The MSIX package is built by [`msix.yml`](.github/workflows/msix.yml) from the same tagged commit and `VERSION` as the
exe, and uploaded to Partner Center **unsigned**. When it passes certification, Microsoft signs it with Microsoft's
certificate, and Windows checks that signature when it installs or updates the app. This signature covers only the
Store package; it does not sign the exe on GitHub Releases or WinGet. Details: [STORE_SUBMISSION.md](STORE_SUBMISSION.md).

## Test signatures

For local testing, a developer can sign a copy of the MSIX package with a self-signed test certificate
([docs/msix.md](docs/msix.md#local-testing)). Such packages are only for the developer's own test PCs and are never
uploaded or published. Private keys, certificates and passwords are never committed to this repository.
