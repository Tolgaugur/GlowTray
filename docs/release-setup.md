# Release and code signing setup

What has to be configured by hand (outside this repository) before Glowtray releases can be signed through the
SignPath Foundation, and how a release then works. The rules themselves are in
[CODE_SIGNING_POLICY.md](../CODE_SIGNING_POLICY.md). Glowtray is **not** signed and the SignPath application has **not**
been approved; nothing here changes that.

## How the workflows fit together

| Workflow | Runs on | Publishes |
|---|---|---|
| [`ci.yml`](../.github/workflows/ci.yml) | every pull request and push to `main` | nothing: installs the locked dependencies, runs the tests, builds the exe and checks its version metadata |
| [`release.yml`](../.github/workflows/release.yml) | a pushed `v*` tag (or a manual run, which publishes nothing) | the GitHub release, then WinGet |
| [`winget.yml`](../.github/workflows/winget.yml) | called by `release.yml` after a stable release, or by hand for an existing release | a pull request at `microsoft/winget-pkgs` |

`release.yml` runs four jobs:

1. **build**: checks that the tag points at a commit on `main` and equals `v` + `VERSION` in `app/main.py`, installs
   `requirements-lock.txt` with `--require-hashes`, runs the tests, builds `Glowtray.exe`, checks its version
   metadata and uploads it as the `Glowtray-unsigned` artifact.
2. **sign**: only for stable tags (no hyphen) and only once the `SIGNPATH_ORGANIZATION_ID` variable is set. It
   submits the artifact to SignPath and waits up to about 5 h 50 min for an approver; then it checks the Authenticode
   signature. Until SignPath is set up this job is skipped and releases stay unsigned, as they are today.
3. **release**: takes the signed exe if signing ran, otherwise the unsigned one, and only then computes the SHA-256,
   writes `Glowtray.exe.sha256` and the release notes, and publishes. Signing changes the file, so the published hash
   is always that of the published file. A rejected or failed signing request stops the release.
4. **winget**: stable releases only.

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

- [ ] Two-factor authentication is on for every account that can push to the repository or approve signing requests
      (*Settings → Password and authentication*). SignPath requires MFA for the whole team.

**Repository rulesets** (*Settings → Rules → Rulesets*)

- [ ] Ruleset for the default branch (`main`): require a pull request before merging (0 required approvals is fine
      while there is one maintainer), require the `build` status check from `CI`, block force pushes, restrict
      deletions. Avoid bypass actors if possible: SignPath's source-control policies can check that the ruleset
      applied, and whether it could be bypassed.
- [ ] Tag ruleset for `refs/tags/v*`: restrict updates and deletions, block force pushes, so a published release tag
      can't be moved to other code. Optionally restrict creation to the maintainers.

**Actions** (*Settings → Actions → General*)

- [ ] *Workflow permissions*: **Read repository contents and packages permissions**. The workflows ask for write
      access only where they need it (the release job).
- [ ] Turn off *Allow GitHub Actions to create and approve pull requests*.
- [ ] *Actions permissions*: allow only the actions the workflows use (`actions/*`, `softprops/action-gh-release`,
      `signpath/github-action-submit-signing-request`, `vedantmgoyal9/winget-releaser`) and, if offered, require
      actions to be pinned to a full-length commit SHA.
- [ ] *Fork pull request workflows*: require approval for first-time contributors.

**Billing**

- [ ] Actions billing works again. The v1.2.1 tag build on 2026-11-17 never started ("account is locked due to a
      billing issue"), which is why the 1.2.1 exe was uploaded by hand and will not be signed. Check under
      *Settings → Billing and licensing* that no payment problem or budget limit can block jobs again, and that the
      `CI` workflow runs on the open pull request. SignPath only signs files built by a workflow run.

**Secrets and variables** (*Settings → Secrets and variables → Actions*)

| Name | Kind | Value |
|---|---|---|
| `WINGET_TOKEN` | secret | A **classic** token with the `public_repo` and `workflow` scopes (see below) |
| `SIGNPATH_API_TOKEN` | secret | API token of the SignPath CI user (after approval) |
| `SIGNPATH_ORGANIZATION_ID` | variable | SignPath organization ID. Setting it turns the sign job on. |
| `SIGNPATH_PROJECT_SLUG` | variable | e.g. `Glowtray` |
| `SIGNPATH_SIGNING_POLICY_SLUG` | variable | e.g. `release-signing` |

## SignPath: after the application is accepted

1. Apply at <https://signpath.org/apply> once this preparation is on `main` and CI is green. The project has to be
   released in the form that will be signed, so `Glowtray.exe` from GitHub Releases is what they will look at.
2. In SignPath, turn on MFA for every team member.
3. Add the predefined trusted build system **GitHub.com** to the organization and link it to the Glowtray project.
   Installing the SignPath GitHub App is only needed if you want SignPath to evaluate the repository's rulesets.
4. Artifact configuration: the workflow uploads a ZIP artifact with `Glowtray.exe` at its root. SignPath's terms
   require the product name and product version attributes to be set and enforced with file metadata restrictions.
   Starting point (check the attribute syntax against the
   [artifact configuration reference](https://docs.signpath.io/artifact-configuration/reference) before saving it):

   ```xml
   <artifact-configuration xmlns="http://signpath.io/artifact-configuration/v1">
     <zip-file>
       <pe-file path="Glowtray.exe" product-name="Glowtray">
         <authenticode-sign />
       </pe-file>
     </zip-file>
   </artifact-configuration>
   ```

   Add a `product-version` restriction as SignPath recommends for your setup: the exe's ProductVersion is the release
   version (e.g. `1.2.2`), so a fixed value would have to be updated for every release.
5. Signing policy (e.g. `release-signing`): approvers = the people listed as Approvers in the code signing policy;
   every request needs manual approval. Pipeline policies: require GitHub-hosted runners, and consider disallowing
   reruns.
6. Create a CI user with submitter rights for the policy, create its API token, and store the secret and variables
   listed above.
7. Release a stable version. When the `sign` job starts waiting, open the signing request in SignPath, go through
   the checklist in the code signing policy, and approve or reject it. Approve within the job's time limit (360 minutes)
   or the release fails and you have to run it again.
8. Only after the first signed release: update the status table in `CODE_SIGNING_POLICY.md`, the README section
   *Code signing policy* and the website. The release notes of signed releases already carry the SignPath attribution.

## WinGet

**Why the v1.2.1 submission failed.** The `Publish to winget` run on 2026-12-15 (run 49512948795) synced the
`Tolgaugur/winget-pkgs` fork, generated the 1.2.1 manifests, and then failed when komac tried to create the branch for
the pull request: `Ref cannot be created` / `failed to create branch Tolgaugur.Glowtray-1.2.1-...`. Glowtray's
workflow and the manifests were fine. The cause is on the token or GitHub side:

- winget-releaser requires a **classic** PAT with the `public_repo` **and** `workflow` scopes. Without `workflow`, a
  fork sync that brings in changes to winget-pkgs' own workflow files can fail. komac's maintainer reproduces
  `Ref cannot be created` with **fine-grained** tokens, which komac does not support. `WINGET_TOKEN` was replaced six
  minutes before that run, so check which kind of token it is.
- The same error has also been reported as a temporary GitHub problem that went away without changes.

**Current state.** A 1.2.1 pull request was opened from the fork afterwards, outside the workflow:
[microsoft/winget-pkgs#507023](https://github.com/microsoft/winget-pkgs/pull/507023). On 2026-12-15 it was open, with
validation steps 01–07 passed and installation validation still running. WinGet users get 1.2.0 until it is merged.

**To do**

- [ ] Recreate `WINGET_TOKEN` as a classic token with `public_repo` and `workflow`, with an expiry date you will notice.
- [ ] The manifests' `PrivacyUrl` still points at the README. komac copies it from the previous version, so change it
      to `https://github.com/Tolgaugur/GlowTray/blob/main/PRIVACY.md` in #507023 (or the next submission) once
      `PRIVACY.md` is on `main`.
- [ ] After a signed release, WinGet's hash comes from the signed file, which the release job publishes; nothing to
      change.

## System changes audit (SignPath: "announce system changes")

SignPath's terms say software must not modify the user's system configuration without proper warnings. Everything
Glowtray writes outside its own `%APPDATA%\Glowtray` folder is under `HKEY_CURRENT_USER`:

| Change | When | Assessment |
|---|---|---|
| `Software\Microsoft\Windows\CurrentVersion\Run\Glowtray` | Only when the user turns on *Settings → Start with Windows* (off by default); removed when it is turned off. At start-up Glowtray rewrites it with the current exe path if the setting is on. | Opt-in, visible in Settings and in Task Manager's startup list: compliant. |
| Deletes `...\Run\HueKontrol` | Every start-up | Removes the autostart entry of Glowtray's own earlier name. Cleanup of its own value; disclosed in PRIVACY.md. Low risk. |
| `Control Panel\NotifyIconSettings\<id>\IsPromoted = 1` | Automatically on the first start of the packaged exe (Windows 11), no prompt | **Risk.** It changes a Windows taskbar preference that belongs to the user, without asking. It is disclosed in PRIVACY.md, but the app doesn't warn about it or ask first, and there is no supported Windows API for it. It is the one change that could be read as a configuration change without a proper warning, and the Microsoft Store may also object to it. Recommended fix: make it opt-in (for example a *Show icon on the taskbar* switch in Settings, or a button in the first-run notice). This is a behaviour change, so it is not part of this pull request. |

Uninstalling: Glowtray is portable and has no installer. PRIVACY.md and the README's install section tell users to turn off *Start with
Windows* before deleting the exe or running `winget uninstall`, which otherwise leaves a `Run` entry pointing at a
missing file.

## Microsoft Store (later)

- The Store needs a privacy policy URL: use PRIVACY.md.
- A single portable exe is not accepted as a Win32 submission. It needs an MSIX package (which the Store signs
  itself, so SignPath is not involved) or an installer with silent install. Either way the autostart entry and the
  taskbar change above need another look, because MSIX apps use a `StartupTask` instead of the `Run` key.
- Reserve the name *Glowtray* in Partner Center and complete the age rating.
