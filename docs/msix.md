# MSIX package (Microsoft Store)

How the Microsoft Store version of Glowtray is built, how it differs from the portable exe, and how to test it
locally. The manual Partner Center submission is described in [STORE_SUBMISSION.md](../STORE_SUBMISSION.md).

## One codebase, three channels

```
main ── tag vX.Y.Z ──┬── release.yml ── Glowtray.exe (one file) ── GitHub Releases ── winget.yml ── WinGet
                     └── msix.yml ───── Glowtray_X.Y.Z.0_x64.msix (unsigned) ── artifact ── Partner Center (by hand)
```

- Both builds start from the same tagged commit, `requirements-lock.txt` and `glowtray.spec`. The spec has one
  `Analysis`; `pyinstaller glowtray.spec` makes the one-file exe, `pyinstaller glowtray.spec -- --onedir` the folder
  the package needs.
- There is one version: `VERSION` in `app/main.py`. The exe's version resource, the tag and the package version are
  all derived from it. The package version is `VERSION` + `.0` (1.3.1 → 1.3.1.0) because the Store reserves the
  fourth part; pre-releases (1.4.0-rc1) are refused for the Store package (`tools/version_info.py msix_version`).
- What differs at run time is decided by `app/appmodel.py`, which asks Windows whether the process has a package
  identity (`GetCurrentPackageFamilyName`). The portable exe behaves exactly as before.
- `msix.yml` is independent of `release.yml`: a broken MSIX build cannot stop a GitHub release or a WinGet update,
  and a Store submission can be made, delayed or skipped without touching either.

## Files

| File | Purpose |
|---|---|
| `packaging/msix/AppxManifest.xml` | Manifest template with the Partner Center identity; the version is filled in by the build |
| `packaging/msix/New-TestCertificate.ps1` | Creates a self-signed certificate for local test installs (outside the repository) |
| `tools/msix.py` | `build`, `check`, `sign-test` |
| `tools/msix_assets.py` | Package logos and the Store tile icon, drawn with the same code as `app/icon.ico` |
| `app/appmodel.py` | Package detection, data folder, StartupTask, launch activation |
| `.github/workflows/msix.yml` | Builds and checks the package on pull requests, `main`, tags and manual runs |
| `tests/test_msix.py`, `tests/test_packaged_runtime.py` | Identity, version, manifest, assets, packaged behavior |

## Building

Prerequisites: 64-bit Windows 10/11, Python 3.11 (64-bit), internet access for the first build. **No Windows SDK
installation is needed**: MakeAppx, MakePri and SignTool come from Microsoft's `Microsoft.Windows.SDK.BuildTools`
NuGet package (version 10.0.28000.3231), which the build downloads once to `build\msix\sdk` and checks against the
SHA-256 pinned in `tools/msix.py`. The package is covered by the Windows SDK license
(<https://aka.ms/WinSDKLicenseURL>); the tools are only used for building and are not part of Glowtray's package.
To use an installed Windows SDK instead, pass `--sdk-bin "C:\Program Files (x86)\Windows Kits\10\bin\<version>\x64"`.

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install --require-hashes --no-deps -r requirements-lock.txt
python tools/msix.py build
```

Output, in `dist\msix\`:

| File | What it is |
|---|---|
| `Glowtray_1.3.1.0_x64.msix` | The package to upload to Partner Center. Unsigned. |
| `Glowtray_1.3.1.0_x64.msix.sha256` | Its SHA-256, to tell which build was submitted |
| `store-listing\StoreTileIcon-300x300.png` | The 1:1 app tile icon for the Store listing |

What `build` does:

1. Runs PyInstaller with `--onedir` into `build\msix\pyinstaller` and checks the exe's version resource.
2. Assembles `build\msix\layout`: the app folder, `AppxManifest.xml` with the version filled in, `LICENSE.txt`, and a
   `THIRD_PARTY_LICENSES.md` generated from this build's own PyInstaller output. It must equal the copy the spec put in
   `_internal` (which *Settings → Licenses* opens); the build stops if they differ.
3. Draws the logos (scale 100/125/150/200, and target sizes 16–256 in plated, unplated and light-unplated forms)
   and indexes them into `resources.pri` with MakePri (one file, no per-scale split).
4. `makeappx pack /h SHA256` with full validation (no `/nv`).
5. `check`: identity, version, the publisher hash against the package family name, application entry point,
   StartupTask, exact capability list, required files (including both copies of the licenses), the source-code
   notices in `THIRD_PARTY_LICENSES.md`, logos, no signing material, and that the package is unsigned.

`python tools/msix.py check <file.msix>` repeats step 5 on any package. `--skip-pyinstaller` reuses the last folder
build; `--allow-prerelease` packages a pre-release `VERSION` as `x.y.z.0` for local tests only.

### Onedir and UPX

- **Onedir for MSIX.** The one-file exe unpacks itself into `%TEMP%` on every start. Inside a package that would
  mean unpacking ~38 MB into the redirected AppData area on each launch, with files that are not covered by the
  package's signature. The onedir layout runs directly from the signed, read-only install folder, starts faster and
  gives antivirus and Store scanners real files to inspect. The portable channel keeps the one-file exe, which is
  what its users download.
- **UPX off.** PyInstaller uses UPX only when `upx.exe` is on `PATH`. The v1.3.1 release exe has no UPX-packed file
  (all 42 bundled DLL/PYD files were checked), because the GitHub runners have no UPX. `upx=False` keeps it that way
  on any build machine: UPX-packed binaries are a common cause of antivirus false positives.

## Manifest

| Element | Value | Why |
|---|---|---|
| `Identity Name` | `TolgaUur.Glowtray` | Partner Center |
| `Identity Publisher` | `CN=B48091D6-053E-41A9-8454-0FD6B17AFA54` | Partner Center; hashes to the family name suffix `h1bnwm8xgyqb8` |
| `PublisherDisplayName` | `Tolga Uğur` | Partner Center |
| `ProcessorArchitecture` | `x64` | The exe and its Python runtime are 64-bit |
| `TargetDeviceFamily` | `Windows.Desktop`, min `10.0.19041.0`, tested `10.0.26100.0` | Windows 10 2004+ and 11; the AppData behavior described below needs 1903+ |
| `Application` | `Glowtray.exe`, `Windows.FullTrustApplication` | A packaged Win32 desktop app |
| `uap5:StartupTask` | `GlowtrayStartup`, `Enabled="false"` | Start with Windows, off until the user turns it on |

### Capabilities and their justification

| Capability | Kind | Why Glowtray needs it |
|---|---|---|
| `runFullTrust` | restricted | Required for every packaged Win32 desktop app. Glowtray is a Python/PyInstaller tray app that uses Win32 APIs (notification area icon, global hotkeys via `RegisterHotKey`, session and power notifications, display capture for the opt-in *Match screen* effect) that are not available to AppContainer apps. It runs at medium integrity as the signed-in user and never asks for administrator rights. |
| `bluetooth` | device | Discover, pair with and control Philips Hue Bluetooth LE lights (`Windows.Devices.Bluetooth`, GATT). This is the app's core function. |
| `radios` | device | The Bluetooth library (bleak) reads the Bluetooth radio's state (`Windows.Devices.Radios`) before scanning, to report "Bluetooth is off" instead of a generic failure. Glowtray never switches radios on or off. |

No other capability is declared: no internet or network access (Glowtray makes no network connections), no
location, no `broadFileSystemAccess`, no `unvirtualizedResources`, no `allowElevation`.

Whether `bluetooth` and `radios` are enforced for a full-trust process has not been tested on hardware yet (see
*Remaining risks*). Declaring them is harmless and they are general device capabilities, not restricted ones.

## Packaged versus portable at run time

| Area | Portable exe | Microsoft Store (MSIX) | Code |
|---|---|---|---|
| Data folder | `%APPDATA%\Glowtray` | `%LOCALAPPDATA%\Packages\TolgaUur.Glowtray_h1bnwm8xgyqb8\LocalState` | `appmodel.data_dir` |
| First start | copies from `%APPDATA%\HueKontrol` if present | copies `config.json`/`stats.json` from `%APPDATA%\Glowtray` (the portable exe's), else from HueKontrol | `config._migrate_legacy` |
| Start with Windows | `HKCU\...\Run\Glowtray` = `"<exe>" --tray`, rewritten at start-up | `StartupTask` `GlowtrayStartup`; the app detects the startup launch and starts in the tray | `winutil.set_autostart`, `appmodel` |
| Show icon on the taskbar | Settings switch (Windows 11) | switch hidden; Windows Settings → Personalization → Taskbar → Other system tray icons | `winutil._tray_icon_entry` |
| WebView2 data | temporary folder (pywebview default), private mode | `LocalState\WebView2`, private mode | `App.run` |
| Uninstall | data stays until deleted by hand | Windows deletes LocalState (settings, stats, log) | — |

Why:

- **Read-only install folder.** Nothing is written next to the exe in either version. PyInstaller's onedir build
  reads its files from `_internal` only.
- **AppData redirection.** For packaged desktop apps, new files under `%APPDATA%` or `%LOCALAPPDATA%` go to a private
  per-package copy, while existing files are opened in place. A config that is sometimes read from the real folder
  and sometimes written to the private copy (Glowtray saves through a temporary file and a rename) would be fragile,
  so the Store version uses its LocalState folder explicitly. Windows keeps LocalState across updates.
- **Registry redirection.** "All writes under HKCU are copied on write to a private per-user, per-app location."
  A `Run` value or `IsPromoted` written from inside the package would therefore have no effect on Windows. Start with
  Windows uses the package's StartupTask instead, the mechanism Microsoft provides for packaged apps. Reading the
  user's light/dark theme from HKCU keeps working.
- **User consent for startup.** The task is declared disabled. It is enabled only by the user's switch in Glowtray
  (`RequestEnableAsync`, which shows no prompt for desktop apps) or by the user in Windows Settings → Apps → Startup.
  If the user turned it off in Windows (`DisabledByUser`) or a policy controls it, Glowtray cannot override that and
  says so in the Settings toast. Unlike the portable exe, the Store version never re-applies its own copy of the
  setting at start-up, so a change made in Windows always wins.
- **Startup launch.** A StartupTask cannot pass `--tray`, so the packaged app asks
  `AppInstance.GetActivatedEventArgs()` whether `ActivationKind` is `StartupTask` and starts hidden in that case.
  This uses `winrt-Windows.ApplicationModel` and `winrt-Windows.ApplicationModel.Activation` (MIT, the same pywinrt
  project and version as the Bluetooth bindings).

Unchanged in both versions: Bluetooth LE (bleak/WinRT), the tray icon and its notifications (Shell_NotifyIcon),
global hotkeys (`RegisterHotKey`), lock/unlock/sleep/resume/shutdown events (hidden window + WTS notifications),
screen capture for *Match screen* (GDI, in memory only), process names for automation
rules (psutil), idle time, and the panel (pywebview + WebView2, loaded from a string, no network). None of these
needs a manifest declaration for a full-trust app. If a hardware test shows that one of them behaves differently in
the package, it is listed under *Remaining risks* rather than removed.

### Coexistence and migration

- **One at a time.** Both versions use the same single-instance lock (`Local\GlowtraySingleInstance`) and the same
  hidden window class, because both would compete for the bulb's Bluetooth connection and the same hotkeys. Starting
  one while the other runs opens the running one's panel.
- **Moving from the portable exe to the Store version.** On its first start the Store version copies the portable
  settings and stats (never moves or deletes them). Turn off *Start with Windows* in the portable exe first;
  otherwise its `Run` entry starts the portable exe at sign-in, and the Store version then only opens its panel.
  After the copy the two versions keep separate settings.
- **Updates** of the Store version keep LocalState. **Uninstalling** it removes LocalState (Windows does this);
  the portable exe's `%APPDATA%\Glowtray` is untouched.

## Local testing

Install a locally built package on a **test PC** (or a VM) only. Two ways:

### A. Unsigned, with Developer Mode (no certificate)

1. Windows Settings → System → For developers → **Developer Mode** on (needs an administrator).
2. Build, then register the layout folder directly:

   ```powershell
   python tools/msix.py build
   Add-AppxPackage -Register build\msix\layout\AppxManifest.xml
   ```

3. Start *Glowtray* from the Start menu. Remove it with `Get-AppxPackage TolgaUur.Glowtray | Remove-AppxPackage`.

This installs the same files and manifest as the `.msix`, but not the packed file itself.

### B. Test-signed `.msix`

1. Create a test certificate whose subject is the manifest's Publisher. It is written outside the repository and
   the key is removed from the certificate store again:

   ```powershell
   powershell -ExecutionPolicy Bypass -File packaging\msix\New-TestCertificate.ps1
   ```

2. Sign a **copy** of the Store package; the original in `dist\msix` stays unsigned:

   ```powershell
   $env:GLOWTRAY_TEST_CERT_PASSWORD = Read-Host 'PFX password'
   python tools/msix.py sign-test --pfx $env:USERPROFILE\GlowtrayTestCert\GlowtrayTest.pfx
   ```

   The result is `dist\msix-test\Glowtray_<version>_x64_test-signed.msix`. Never upload or publish it.

3. Trust the certificate on the test PC (administrator PowerShell). This makes the PC trust packages signed with this
   one certificate, for all users:

   ```powershell
   Import-Certificate -FilePath $env:USERPROFILE\GlowtrayTestCert\GlowtrayTest.cer -CertStoreLocation Cert:\LocalMachine\TrustedPeople
   ```

4. Install, upgrade and remove:

   ```powershell
   Add-AppxPackage dist\msix-test\Glowtray_1.3.1.0_x64_test-signed.msix
   Get-AppxPackage TolgaUur.Glowtray
   Get-AppxPackage TolgaUur.Glowtray | Remove-AppxPackage
   ```

#### Removing the test certificate

```powershell
Get-ChildItem Cert:\LocalMachine\TrustedPeople |
  Where-Object { $_.Subject -eq 'CN=B48091D6-053E-41A9-8454-0FD6B17AFA54' -and $_.FriendlyName -like 'Glowtray MSIX test*' } |
  Remove-Item
Remove-Item -Recurse $env:USERPROFILE\GlowtrayTestCert
```

Never commit `.pfx`, `.cer`, passwords or other signing material (`.gitignore` blocks the common file types, and
`tools/msix.py check` refuses a package that contains private key files). A locally test-signed package and a
Store-signed package of the same version have different signatures; never distribute the test one.

### Manual test checklist

Run with the portable exe closed (*Settings → Quit app*), on Windows 10 and Windows 11 if possible.

| # | Test | Expected |
|---|---|---|
| 1 | Install, start from Start menu | Tray icon appears; first-start notification mentions Windows Settings for the taskbar icon |
| 2 | `Get-AppxPackage TolgaUur.Glowtray` | Version `X.Y.Z.0`, `PackageFamilyName` `TolgaUur.Glowtray_h1bnwm8xgyqb8` |
| 3 | *Settings → Log folder* | Opens `...\Packages\TolgaUur.Glowtray_h1bnwm8xgyqb8\LocalState`; log says `(package TolgaUur.Glowtray_...)` |
| 4 | With portable settings in `%APPDATA%\Glowtray`, first start | Same scenes/rules/bulb; portable files unchanged |
| 5 | *Start with Windows* on, sign out and in | Glowtray starts in the tray without the panel; Task Manager → Startup apps lists it as enabled |
| 6 | Disable it in Task Manager, then switch it on in Glowtray | Toast points to Windows Settings → Apps → Startup; switch stays off |
| 7 | Taskbar switch | Not shown in Settings |
| 8 | Bulb: scan, pair, connect, reconnect after sleep, all controls, effects | Same as portable *(needs a Hue Bluetooth bulb)* |
| 9 | Hotkeys, lock/unlock and sleep/resume rules, *Match screen*, process rules, notifications | Same as portable |
| 10 | Start the portable exe while the Store version runs (and the other way round) | The running one's panel opens; no second instance |
| 11 | Install a higher version over it | Settings and stats kept |
| 12 | Uninstall | App, startup task and LocalState gone; `%APPDATA%\Glowtray` untouched |

## Windows App Certification Kit

WACK is part of the full Windows SDK (not of the NuGet build tools), installed to
`C:\Program Files (x86)\Windows Kits\10\App Certification Kit\`. It needs an administrator command prompt in an
active user session. Run it on the unsigned Store package:

```powershell
cd "C:\Program Files (x86)\Windows Kits\10\App Certification Kit"
.\appcert.exe reset
.\appcert.exe test -appxpackagepath C:\path\to\dist\msix\Glowtray_1.3.1.0_x64.msix -reportoutputpath $env:USERPROFILE\Desktop\glowtray-wack.xml
```

Or start *Windows App Cert Kit* from the Start menu and choose *Validate Store App*. The report (XML, plus an HTML
view) lists each test as PASSED, WARNING or FAILED, with an overall result. Things to look at for Glowtray:

- **Package sanity / supported APIs**: desktop apps are not limited to UWP APIs; a warning about Python or
  PyInstaller files is informational.
- **Binary analysis / security features**: reports binaries without ASLR, DEP or similar protections. Anything it
  flags comes from Python or a bundled package (Glowtray has no native code of its own); note it in the
  certification notes, and check whether a newer version of that package fixes it.
- **Crashes and hangs / launch**: the app must start and exit cleanly; close the panel and quit from the tray.
- **Restricted capabilities**: `runFullTrust` is expected; its justification goes into Partner Center.
- **Branding / default images**: the logos are generated, not Visual Studio placeholders.

Partner Center runs its own checks on submission, so a clean WACK run is a good sign, not a guarantee.

## Remaining risks

Confirmed by build and unit tests: identity, version derivation, manifest validity (MakeAppx validation), package
contents, unsigned Store package, test signing. The package has passed Store certification, and Glowtray is live in
the Store. Still to confirm on real hardware:

- **Bluetooth inside the package** (high impact): scanning, pairing through Windows, GATT reads/writes and
  notifications, reconnection. WinRT device access from a full-trust packaged process is expected to work with the
  declared capabilities, but it has not been run with a Hue bulb yet.
- **Startup-task launch detection**: `AppInstance.GetActivatedEventArgs()` from a pywinrt full-trust process. If it
  fails, the app starts normally with the panel shown, which is visible but not harmful.
- **WebView2 in the package**: expected to work with its data folder in LocalState; to be confirmed, including on a
  clean Windows 10 PC.
- **Certification of later versions**: every submission is certified again, including the `runFullTrust` review and
  Microsoft's antivirus scan of a PyInstaller app. Hardware-dependent functions cannot be tested by
  reviewers without a Hue Bluetooth bulb; the certification notes in STORE_SUBMISSION.md explain this.
