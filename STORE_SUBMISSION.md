# Microsoft Store submission

How to submit Glowtray to the Microsoft Store by hand in Partner Center, and the text to use. The package itself is
described in [docs/msix.md](docs/msix.md).

> **Status:** Glowtray is **not yet published** in the Microsoft Store. Do not link to the Store page from the README,
> the website or release notes until the listing is live.

| | |
|---|---|
| App name (reserved) | Glowtray |
| Package Identity Name | `TolgaUur.Glowtray` |
| Publisher | `CN=B48091D6-053E-41A9-8454-0FD6B17AFA54` |
| Publisher display name | Tolga Uğur |
| Package family name | `TolgaUur.Glowtray_h1bnwm8xgyqb8` |
| Store ID | `9PC5QW0LPS6M` |
| Store URL (works once published) | <https://apps.microsoft.com/detail/9PC5QW0LPS6M> |

These values are in `packaging/msix/AppxManifest.xml` and `tools/msix.py`, and `tests/test_msix.py` fails if they
change. Partner Center shows them under *Product management → Product identity*.

## Signing

The package uploaded to Partner Center is **unsigned**. After it passes certification, Microsoft signs it with its own
certificate and distributes it; no code signing certificate needs to be bought for the Store. This does not sign
`Glowtray.exe` on GitHub Releases or WinGet, which stays unsigned (see [CODE_SIGNING.md](CODE_SIGNING.md)). The
locally test-signed packages from `tools/msix.py sign-test` are for test PCs only and are never uploaded.

## 1. Build the submission package

Submit only packages built by GitHub Actions from a release tag, so the Store, GitHub and WinGet versions come from
the same commit.

1. Release as usual: bump `VERSION` in `app/main.py`, merge to `main`, push the tag `vX.Y.Z`
   ([docs/release-setup.md](docs/release-setup.md)). `release.yml` publishes the exe and WinGet; `msix.yml` builds the
   package in parallel. Neither waits for the other.
2. Open the `MSIX` workflow run for the tag (*Actions → MSIX*, branch `vX.Y.Z`) and check that it passed.
3. Download the artifact `Glowtray-msix-X.Y.Z-<run>`. It contains:
   - `Glowtray_X.Y.Z.0_x64.msix`: the file to upload
   - `Glowtray_X.Y.Z.0_x64.msix.sha256`: its SHA-256
   - `store-listing/StoreTileIcon-300x300.png`: the 1:1 app tile icon
4. Verify the download:

   ```powershell
   $expected = (Get-Content .\Glowtray_X.Y.Z.0_x64.msix.sha256).Split(' ')[0]
   (Get-FileHash .\Glowtray_X.Y.Z.0_x64.msix -Algorithm SHA256).Hash.ToLower() -eq $expected
   python tools/msix.py check .\Glowtray_X.Y.Z.0_x64.msix
   ```

5. Optional but recommended: run the Windows App Certification Kit on it
   ([docs/msix.md → Windows App Certification Kit](docs/msix.md#windows-app-certification-kit)) and install it on a
   test PC ([docs/msix.md → Local testing](docs/msix.md#local-testing)) with a Hue Bluetooth bulb.

Artifacts of tag runs are kept for 90 days. Write the SHA-256 of what you submitted into the submission's notes or
the release, so it can be traced later. The Store re-signs the package, so the installed files' signature (and the
package hash) differ from the uploaded file; the files inside are the same.

Each new submission needs a higher package version than the last one in the Store. Since the version comes from
`VERSION`, a new release always satisfies this. A rejected package is fixed with a new release (`X.Y.Z+1`); release
tags can't be moved.

## 2. Partner Center: first submission

Partner Center → *Apps and games* → *Glowtray* → *Start your submission*.

### Pricing and availability

- **Markets:** all markets.
- **Visibility:** *Public audience*, *Make this product available and discoverable in the Store*. To check the live
  listing before announcing it, choose *Private audience* first or use the publishing hold below.
- **Pricing:** *Free*. No trial, no sale.
- **Schedule:** *As soon as possible*, combined with the publishing hold in *Submission options*.

### Properties

- **Category:** *Utilities + tools* (no subcategory fits). *Productivity* is the alternative.
- **Privacy policy URL:** <https://github.com/Tolgaugur/GlowTray/blob/main/PRIVACY.md> (required for Win32 apps)
- **Website:** <https://glowtray.tolgaugur.dev/>
- **Support contact info:** <https://github.com/Tolgaugur/GlowTray/issues>
- **Game settings / display mode:** not applicable.
- **Product declarations:**
  - *This app has been tested to meet accessibility guidelines*: leave unchecked unless that testing has been done.
  - *Customers can install this app to alternate drives or removable storage*: checked.
  - *Windows can include this app's data in automatic backups to OneDrive*: unchecked (the settings hold a
    Bluetooth address that only means something on this PC).
  - Everything else unchecked.
- **System requirements → Minimum hardware:** *Bluetooth* (Bluetooth LE).
- **Additional system requirements (text):**
  - Minimum: `A Philips Hue light with Bluetooth, within Bluetooth range of the PC. Lights that only work through a Hue Bridge are not supported.`
  - Recommended: `Microsoft Edge WebView2 Runtime (included with Windows 11).`

### Age ratings

Complete the IARC questionnaire. Glowtray has no user-generated content, no communication between users, no
location sharing (the sunrise/sunset location is entered by the user and stays on the PC), no purchases, no
gambling, no web browsing and no personal data collection. The expected result is the lowest rating in each system.
Answer every question truthfully; the rating is binding.

### Packages

- Upload `Glowtray_X.Y.Z.0_x64.msix`. Partner Center reads the identity and version from it and rejects it if they
  do not match the reserved name.
- **Device family availability:** *Windows 10/11 Desktop* only.
- Packages are x64 only. Windows on Arm runs x64 apps in emulation, but Bluetooth in that setup is untested.

### Store listings → English (United States)

Use the text in [Listing content](#listing-content) below. Screenshots and images:

| Item | Requirement | Source |
|---|---|---|
| Screenshots (desktop) | At least 1 (up to 10, four or more recommended); PNG; at least 1366 × 768; captions up to 200 characters | `store-listing/glowtray-screenshot-0*-1920x1080.png` in the repository, rendered from the real panel with sample data by `python tools/store_listing.py` (no personal data or real bulb address) |
| 1:1 App tile icon | 300 × 300 PNG, "strongly recommended" | `store-listing/StoreTileIcon-300x300.png` from the artifact |
| Poster art 720 × 1080, box art 1080 × 1080, super hero art 1920 × 1080 | Optional for apps | `store-listing/glowtray-poster-art-720x1080.png`, `glowtray-box-art-1080x1080.png`, `glowtray-super-hero-art-1920x1080.png` (no title, as required) |
| Trailer | Optional | — |

Suggested screenshots and captions:

1. Light tab: *Brightness, white tone and color for your Hue Bluetooth light, right from the system tray.*
2. Automation tab: *Rules that react to your PC: lock, idle, sleep, programs, time of day and sunset.*
3. Match screen effect: *Match screen: your light follows the dominant color of a display you choose.*
4. Stats tab: *Usage statistics and an energy estimate, stored only on your PC.*
5. Settings tab: *Pick your bulb, choose how the Bluetooth connection is shared, set global hotkeys.*

### Submission options

- **Publishing hold:** *Don't publish this submission until I select Publish now*, so you can check the listing first.
- **Notes for certification:** paste [Certification notes](#certification-notes).
- **Restricted capabilities:** for `runFullTrust`, paste [Restricted capability justification](#restricted-capability-justification).

Then *Submit to the Store*. Certification usually takes a few business days. If it fails, the report names the
policy; fix it in the repository, release a new version and submit that package.

## 3. After certification

1. With the publishing hold, choose *Publish now* when ready.
2. Once the Store page loads at <https://apps.microsoft.com/detail/9PC5QW0LPS6M> and the app installs from it,
   in a separate pull request:
   - add the Store as an installation option in the README and on the website,
   - remove the *not yet published* notes from this file and PRIVACY.md,
   - mention it in the changelog.
3. Check the Store-installed app once: it should report the same version in *Settings*, and *Settings → Log folder*
   should open the package's LocalState folder.

## 4. Later releases

1. Release `vX.Y.Z` as usual.
2. Download the `msix.yml` artifact of that tag and verify it (section 1).
3. Partner Center → *Glowtray* → *Update* (creates a new submission from the last one) → *Packages*: remove the old
   package, upload the new one → *Store listings*: update *What's new in this version* → *Submit*.

Store updates can lag behind GitHub and WinGet, or be skipped for a release; they are independent.

### Automating submissions later

Nothing in the repository has to move for this. A later workflow can take the same `msix.yml` artifact and submit it
with Microsoft's Store submission API or the `msstore` CLI (Microsoft Store Developer CLI), using a Microsoft Entra
application linked to the Partner Center account and stored as GitHub secrets. It would run as a separate job or
workflow, gated by a protected environment that needs a manual approval, so a release never reaches the Store
without a person deciding it.

## Listing content

### Product name

Glowtray

### Short description

> Control your Philips Hue Bluetooth light from the Windows system tray, without a Hue Bridge: brightness, white
> tone, color, scenes, effects and automations that follow what your PC is doing.

(About 210 characters; only the first 270 are shown.)

### Description

```text
Glowtray puts your Philips Hue Bluetooth light in the Windows system tray. A small bulb icon shows the light's current color; click it to open a compact panel for brightness, white tone, color, scenes and effects. No Hue Bridge, no account and no cloud service: Glowtray talks to the light directly over Bluetooth.

Everyday controls
• On/off, brightness, white tone (2200–6500 K where the light supports it), a color wheel and swatches
• Scenes: built-in presets, or save the current light as your own; also available from the tray menu
• Sleep timer: turn off or fade out after a set time
• Global hotkeys to toggle the light, open the panel and change brightness
• Dark and light themes, and an optional start with Windows

Automations
Create rules from a trigger, optional conditions and an action. Triggers include time of day, sunrise and sunset, locking or unlocking the PC, idle and back, sleep and resume, startup and shutdown, and a program starting or exiting. Actions include scenes, colors, a slow sunrise-style fade, effects, blinking and Windows notifications.

Effects
Candle, fireplace, breathe, color loop and party. Match screen lets a color light follow the dominant color of a display you choose. It looks at a tiny, downscaled image in memory and never saves or sends screen contents. f.lux sync makes the light follow the color temperature f.lux applies to your screen.

Usage statistics
See how long the light was on per day and per hour, and an energy and cost estimate based on the wattage you enter.

Works alongside your phone
By default Glowtray releases the Bluetooth connection when idle, so the Hue app on your phone keeps working.

Requirements
• A Philips Hue light with Bluetooth that can be controlled directly over Bluetooth. Lights that only work through a Hue Bridge, and Bluetooth lights from other brands, are not supported.
• A PC with Bluetooth LE.

Privacy
Glowtray has no telemetry, ads or accounts, and its own code makes no network connections. Settings, statistics and the log stay on your PC.

Glowtray is free and open source under the MIT License. It is an independent project, not affiliated with or endorsed by Signify or Philips. Philips and Hue are trademarks of their respective owners.
```

(Plain text only: no HTML or URLs in the description.)

### What's new in this version

For the first submission: `First release in the Microsoft Store.` For later ones, summarize the changelog entry in
plain text (up to 1,500 characters).

### Product features (up to 20, 200 characters each)

1. Control a Philips Hue Bluetooth light directly from the Windows system tray, without a Hue Bridge
2. Brightness, white tone, color wheel and swatches in a compact panel
3. Scenes and a sleep timer with a slow fade
4. Automation rules for lock, idle, sleep, programs, time of day, sunrise and sunset
5. Match screen: the light follows the dominant color of a chosen display
6. Candle, fireplace, breathe, color loop and party effects
7. Global hotkeys
8. Usage statistics and an energy estimate
9. Shares the bulb with the Hue app on your phone
10. No account, no cloud, no telemetry

### Search terms (at most seven)

`Bluetooth bulb`, `smart light`, `light control`, `tray app`, `ambient lighting`, `screen color sync`,
`sunset automation`

Store policy 10.1.3 asks for relevant terms that are not other products' titles, so "Philips Hue" on its own is left
out; the description names the supported lights.

### Additional listing fields

- **Copyright and trademark info:** `© 2026 Tolga Uğur. Philips and Hue are trademarks of their respective owners; Glowtray is not affiliated with Signify or Philips.`
- **Additional license terms:** `Free and open-source software under the MIT License: https://github.com/Tolgaugur/GlowTray/blob/main/LICENSE`
- **Developed by:** Tolga Uğur

## Certification notes

Paste into *Submission options → Notes for certification*:

```text
Glowtray is a system tray app that controls Philips Hue lights directly over Bluetooth LE. It is open source (MIT): https://github.com/Tolgaugur/GlowTray

No account, sign-in, purchase or network connection is needed. The app makes no network connections of its own.

HARDWARE: Controlling a light requires a Philips Hue light with Bluetooth, within range of a PC with Bluetooth LE. Without one, the app still starts and every screen can be reviewed, but no light can be found or controlled.

HOW TO TEST WITHOUT A HUE LIGHT
1. Start Glowtray from the Start menu. The panel opens next to the taskbar clock and a bulb icon appears in the notification area. On first start, the icon may be in the hidden icons menu (^ next to the clock). A one-time notification explains this.
2. Clicking the bulb icon opens or closes the panel. Right-clicking it shows a menu with Open panel, Turn light on/off, Scenes and Quit.
3. Without a configured light, the panel opens on the Settings tab ("Pick your bulb: Device → Search"). The Light tab shows the controls and the connection status.
4. Settings → Device → Search scans for nearby Bluetooth devices that look like Hue lights. With none nearby it shows "No visible bulbs found" with a hint; nothing else happens.
5. The Automation and Stats tabs can be used without a light: rules can be created, edited, enabled and deleted.
6. Settings → Start with Windows is off by default. Turning it on enables the app's StartupTask (also visible in Windows Settings → Apps → Startup); turning it off disables it.
7. Settings → Quit app closes Glowtray.

HOW TO TEST WITH A HUE LIGHT
1. Make the light visible to other devices in the Hue app on a phone (Hue Bluetooth app: Settings → Voice assistants → Make lights visible), then close the Hue app on the phone, because a light connected to a phone is not visible.
2. In Glowtray, open Settings → Device → Search, click Pair next to the light (Windows shows its pairing prompt), then Use.
3. The Light tab then controls power, brightness, white tone and color (depending on the model), and the tray icon takes the light's color.

PRIVACY: Settings, usage statistics and a technical log are stored only in the app's LocalState folder. Optional features read the screen (Match screen effect, in memory only), the display gamma ramp (f.lux sync), running process names (program-based automation rules) and the idle time. None of this leaves the PC. Privacy policy: https://github.com/Tolgaugur/GlowTray/blob/main/PRIVACY.md

The app does not require administrator rights and does not change system settings. Start with Windows uses the package StartupTask, which is disabled until the user turns it on.
```

## Restricted capability justification

Paste for `runFullTrust`:

```text
Glowtray is a packaged Win32 desktop application (Python, packaged with PyInstaller) and runs as a full-trust, medium-integrity process, which requires runFullTrust. It uses Win32 APIs that are not available in an AppContainer: a notification area (system tray) icon and menu, global hotkeys (RegisterHotKey), session and power notifications (lock, unlock, sleep, resume, shutdown) for automation rules, display capture for the optional Match screen effect, and reading the display gamma ramp for the optional f.lux sync. It runs as the signed-in user, never requests elevation, writes only to its own package data folder, and makes no network connections. Start with Windows uses the declared StartupTask, disabled by default.
```

Before pasting, check that the hardware pairing steps above still match the current app and the Hue app; they depend
on the bulb model and firmware.
