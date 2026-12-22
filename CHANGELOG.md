# Changelog

All notable changes to this project are documented here. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Glowtray is available in the [Microsoft Store](https://apps.microsoft.com/detail/9PC5QW0LPS6M), as a package signed by
  Microsoft. The README lists it as an installation option next to winget and the manual download, which keep the
  unsigned portable exe.

## [1.4.1] - 2026-12-15

### Fixed

- Bluetooth errors from a non-English Windows are shown in English instead of the PC's display language.
- The automation activity log uses the same wording as the automation list.

### Added

- Microsoft Store listing images in `store-listing/`, rendered from the real panel by `tools/store_listing.py`.
- *Settings → Licenses* opens the third-party licenses and notices. `Glowtray.exe` now contains a copy, so the exe that
  WinGet installs on its own carries them too; CI, the release build and the MSIX build fail if that copy differs from
  the published `THIRD_PARTY_LICENSES.md`.
- [docs/provenance.md](docs/provenance.md): a source-code provenance audit, and `THIRD_PARTY_LICENSES.md` now lists
  the code from other projects in Glowtray's own source, with the MIT notices of rgbxy (RGB/xy conversion) and
  hue-ble-ctl (Bluetooth protocol reference).

### Changed

- White tones are drawn on screen (tray icon, scene swatches) with a new black-body color calculation, written from
  published formulas, in place of code whose license could not be established. Colors change slightly: up to about
  8 of 255 steps per channel between 2200 and 6500 K. The color wheel's HSV conversion was rewritten the same way and
  looks the same.
- The sunrise and sunset calculation is credited to its actual source, the U.S. Naval Observatory's *Almanac for
  Computers*, instead of NOAA.

### Removed

- The screen color temperature sync and its automation action. Its settings, and automation rules that only
  switched it, are removed from the settings file on the next start.
- An unused Bluetooth characteristic constant.

## [1.4.0] - 2026-12-15

### Added
- An MSIX package for the Microsoft Store, built from the same source, version and locked dependencies as
  `Glowtray.exe` by a separate `MSIX` workflow (`tools/msix.py`, [docs/msix.md](docs/msix.md)). Glowtray is not in
  the Store yet; [STORE_SUBMISSION.md](STORE_SUBMISSION.md) describes the submission.
- When Glowtray runs from its package, it keeps its data in the package's own folder (copying the portable exe's
  settings on first start), uses the package's startup task for *Start with Windows*, which you can also control in
  *Windows Settings → Apps → Startup*, and leaves the taskbar icon setting to Windows Settings. The portable exe works
  as before.
- [CODE_SIGNING.md](CODE_SIGNING.md): what is signed in which channel. The exe stays unsigned.

### Changed
- The exe build turns UPX compression off explicitly. Release builds never used it (GitHub's runners have no UPX),
  so released files don't change.
- `THIRD_PARTY_LICENSES.md` lists the two new `winrt` packages the Store version uses, and the current versions of
  bottle, packaging and winrt.

### Removed
- The SignPath code signing policy and the release workflow's SignPath signing step, which was never turned on,
  after the SignPath Foundation declined the application. The exe stays unsigned, as before; CODE_SIGNING.md now
  describes the current state, and the privacy policy stays.

## [1.3.1] - 2026-12-15

1.3.0 was tagged but never released: its release build stopped because the exe would have contained files of unknown
origin. 1.3.1 contains everything listed under 1.3.0, plus:

### Fixed
- `Glowtray.exe` no longer bundles copies of the Windows Universal C Runtime (`ucrtbase.dll` and the
  `api-ms-win-*.dll` files) that PyInstaller picked up from other software on the build machine. Windows 10 and 11
  include this runtime, so nothing changes for users.
- The `CI` workflow also checks the licenses of everything bundled into the exe, so a problem like this shows up in
  the pull request instead of the release build.

## [1.3.0] - 2026-12-15 [not released]

### Added
- `Glowtray.exe` now carries Windows version information (product name, file and product version) taken from the
  app's version number, and the release build stops if the tag, the app version or the exe metadata disagree.
- A [privacy policy](PRIVACY.md) and a code signing policy, linked from the README and the
  release notes. Releases are still unsigned.
- A `CI` workflow that tests and builds every pull request without publishing anything.

### Changed
- Glowtray no longer moves its tray icon onto the Windows 11 taskbar by itself on first start. That changed a
  Windows setting without asking; it is now the *Show icon on the taskbar* switch in *Settings* (off unless you turn
  it on), and the first-start notice says where to find the icon and the switch.
- Release builds install every package, including indirect dependencies and setuptools, from
  `requirements-lock.txt` at fixed versions with hash checking, and the workflows' actions are pinned to commit SHAs.
- Release tags must point at a commit on `main`; the release build also runs the tests.
- The release workflow is ready for SignPath signing (skipped until it is configured) and computes the published
  SHA-256 after signing.
- Stable releases are submitted to WinGet with Microsoft's `wingetcreate`, pinned to a version and checked against
  its hash, instead of the `winget-releaser` action.

### Security
- Update Pillow to 13.0.0, which fixes the 43 Pillow advisories GitHub reports for 12.3.0. Glowtray only draws its
  tray icon with Pillow and never opens image files, so none of them could be triggered from the app, but the
  vulnerable code was bundled into the exe.

### Fixed
- The tests no longer fail on Windows because of the system code page or a Unix-only path.
- `THIRD_PARTY_LICENSES.md` now lists setuptools (with the packages it vendors), packaging and PyInstaller's run-time
  files, which PyInstaller puts into the exe. The list is now taken from the build output instead of
  `requirements.txt`, so it can't miss what PyInstaller adds on its own.

## [1.2.1] - 2026-11-17

### Documentation
- Put download, requirements and supported lights up front; group everyday and advanced features.
- Explain how *Match screen* samples the display, which bulbs it needs and what is (not) stored.
- Reframe the README captures at complete UI boundaries and allow Edge/Chromium regeneration.
- Show Light, Automation, Stats and Settings in four sample-data README screenshots.

### Fixed
- After the bulb was switched off and on again, Glowtray stayed on *Connecting…* until it was restarted. A link that
  drops on its own is now fully released, and the next connection reads the bulb's services from the bulb instead
  of Windows' cache.
- Renaming the bulb in *Settings* no longer drops and re-establishes the Bluetooth connection; only choosing a
  different bulb does.
- A `config.json` that is valid JSON but not an object no longer stops Glowtray from starting; it is backed up as
  `config.json.corrupt` and the defaults are used, like any other corrupt config.
- Usage stats no longer subtract time when the PC clock is set back.
- Keep all three usage-stat tiles inside the compact panel width.
- Keep tab labels clear of their segmented borders and the idle-timeout unit beside its value at compact widths.

### Security
- Release builds upgrade setuptools before running PyInstaller, so the exe no longer bundles the outdated setuptools
  that ships with Python 3.11.

## [1.2.0] - 2026-10-12

Initial release prepared for open-source distribution.

### Added
- `THIRD_PARTY_LICENSES.md` with the licenses of everything bundled into the exe; releases include it next to the exe.
- Releases include the SHA-256 hash of the exe (`Glowtray.exe.sha256` and in the release notes) with a command to
  check it.

### Changed
- Renamed the app from "Hue Kontrol" to **Glowtray**.
- Translated the whole UI to English.
- The city list for sunrise/sunset now covers major cities worldwide, and custom coordinates are still supported.
- No default location: sunrise/sunset triggers and the *dark outside* condition stay paused until a location is set.
- *Start with Windows* is now off by default; the first-run notification says where to turn it on.
- Energy cost is shown without a fixed currency symbol.
- On first start with no bulb selected, the panel opens on *Settings*.

### Fixed
- Sunrise/sunset rules with an offset that crosses midnight now fire at the right time, and the weekday filter
  applies to the day of the sun event.
- Usage stats are saved again on the next attempt if writing the file fails.

### Removed
- The developer-only debug socket.
- The hard-coded default bulb address.

### Migration
- Settings and stats are copied automatically from `%APPDATA%\HueKontrol` to `%APPDATA%\Glowtray` on first start.
- The old "HueKontrol" autostart entry is replaced with a "Glowtray" one.
