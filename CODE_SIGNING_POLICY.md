# Code signing policy

## Status

| | |
|---|---|
| Code signing | **Not signed.** Glowtray 1.2.1 and all earlier releases are unsigned executables, so Windows SmartScreen may warn when you run them. |
| SignPath Foundation | **Application in preparation, not approved.** Glowtray intends to apply to the [SignPath Foundation](https://signpath.org/) open-source code signing program. Until SignPath Foundation accepts the project, no Glowtray release is signed by or on behalf of SignPath Foundation. |
| Last updated | 2026-12-15 |

The 1.2.1 executable was built outside the release workflow because GitHub Actions was unavailable at the time, so it
does not meet the [release integrity rules](#release-integrity-rules) below and will not be signed. Signing can start
only with a later release built by the workflow.

This page will say when that changes, and from which version releases are signed. A release is signed only if its
release notes say so, and you can check this yourself: right-click `Glowtray.exe`, choose *Properties → Digital
Signatures*, or run `Get-AuthenticodeSignature .\Glowtray.exe` in PowerShell.

### Attribution

If the project is accepted, signed releases will be covered by this attribution:

> Free code signing provided by [SignPath.io](https://about.signpath.io/), certificate by
> [SignPath Foundation](https://signpath.org/)

It does not apply to any release made before this page lists a signed version.

## Team roles

Glowtray is maintained by a single person. Everyone with a role below must use multi-factor authentication for their
GitHub account and, once the project uses it, for their SignPath account.

| Role | Responsibility | Members |
|---|---|---|
| Authors (committers) | Trusted to commit to the repository without further review | [Tolgaugur](https://github.com/Tolgaugur) |
| Reviewers | Review every change from someone who is not a committer (pull requests from forks, dependency updates) before it is merged | [Tolgaugur](https://github.com/Tolgaugur) |
| Approvers | Approve or reject each signing request | [Tolgaugur](https://github.com/Tolgaugur) |

New members are added to this table before they get any of these permissions.

## What is signed

- Only `Glowtray.exe`, built from this repository's source code. Its file metadata names the product `Glowtray`, and
  its *FileVersion* and *ProductVersion* equal the `VERSION` in [`app/main.py`](app/main.py) and the release tag.
- The exe bundles the Python runtime and the open-source libraries listed in
  [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md). They are included as published by their maintainers and are
  never signed separately under this project's certificate.
- Nothing else: no third-party programs, no builds of forks, and no builds made from modified or unpublished source.

## Release integrity rules

1. **Built in CI only.** A release is built by the [release workflow](.github/workflows/release.yml) on a
   GitHub-hosted runner, from a `v<VERSION>` tag pushed to this public repository. Executables built on a personal
   computer are never signed, uploaded to a release, or submitted to WinGet.
2. **From `main` only.** The tagged commit must be on `main`, and the tag must match `VERSION` in `app/main.py`. The
   workflow stops if either check fails, runs the tests, and checks the version stored in the exe.
3. **Pinned dependencies.** Every package the build installs, including indirect dependencies and the build tools,
   is pinned to an exact version and SHA-256 hash in `requirements-lock.txt`, and the workflows' actions are pinned
   to commit SHAs. Changes to them go through a pull request that the `CI` workflow checks.
4. **Published checksums.** Every release lists the SHA-256 hash of `Glowtray.exe` and attaches
   `Glowtray.exe.sha256`. The hash is computed after signing, from the file that is published. WinGet checks the
   same hash.
5. **Stable releases only.** Pre-releases (tags with a hyphen, such as `v1.3.0-rc1`) are not submitted for signing
   or to WinGet.
6. **No silent changes.** A release must not add network communication, data collection or changes to Windows
   settings without describing them in [PRIVACY.md](PRIVACY.md) and the changelog, and without the user's consent.

## Manual signing approval

Once signing is set up, every signing request needs a manual approval from an Approver in SignPath. Nothing is signed
automatically. Before approving, the Approver checks that:

- the request comes from the release workflow run for the release tag, in this repository;
- the tagged commit is on `main` and the changes since the previous release (including dependency updates) have been
  reviewed;
- the workflow run succeeded, including the version and metadata checks;
- the `CHANGELOG.md` entry and [PRIVACY.md](PRIVACY.md) describe the release accurately.

If any of these fail, the request is rejected and the release is not published. The setup steps for SignPath and
GitHub are in [docs/release-setup.md](docs/release-setup.md).

## Privacy

Glowtray does not transfer any information to other networked systems unless specifically requested by the user or
the person installing or operating it. See the [privacy policy](PRIVACY.md) for what it stores and accesses on your PC,
and for the privacy policies of the third-party services involved in downloading and running it.

## Reporting a problem

If you believe a Glowtray release was signed or published against this policy, or contains malicious code, open an
issue at <https://github.com/Tolgaugur/GlowTray/issues>. For signed releases you can also report it to SignPath at
support@signpath.io. The maintainers will help investigate and will revoke or withdraw affected releases.
