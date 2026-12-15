# Privacy policy

*Last updated: 2026-12-15. Applies to Glowtray 1.2.1 and later, as built from this repository: the portable
`Glowtray.exe` (GitHub Releases and WinGet) and the MSIX package for the Microsoft Store. Where the two differ, this
policy says so.*

**Glowtray does not transfer any information to other networked systems unless specifically requested by the user or
the person installing or operating it.** It has no telemetry, analytics, crash reporting, advertising, user accounts,
automatic updates or cloud service. Glowtray's own code opens no network connections. It talks only to the Hue
Bluetooth light you choose, and everything it stores stays on your PC.

This policy is based on an audit of the source code in this repository. If a future version changes any of this, the
change will be listed in the [changelog](CHANGELOG.md) and in this file before it is released.

## Data stored on your PC

Glowtray stores its files in one folder on your PC; *Settings → Log folder* opens it. Nothing in this folder is sent
anywhere.

- **Portable `Glowtray.exe`:** `%APPDATA%\Glowtray\`
- **Microsoft Store version:** `%LOCALAPPDATA%\Packages\TolgaUur.Glowtray_h1bnwm8xgyqb8\LocalState\`, the app's own
  data folder, which Windows manages: it is kept when the app is updated and deleted when it is uninstalled.

| File | Contents | How long it is kept |
|---|---|---|
| `config.json` | Your settings: the chosen bulb's Bluetooth address and name, connection mode, theme, hotkeys, scenes, automation rules, the location you picked for sunrise/sunset rules (a city or coordinates), the wattage and electricity price you entered for the energy estimate, and a few first-run flags | Until you change or delete it |
| `stats.json` | Usage statistics: per day, how long the light was on, its average brightness, estimated energy use, an hour-of-day breakdown and how often it was turned on; plus how often each scene and effect was used | Daily entries older than 400 days are removed; scene and effect counters are kept until you delete the file |
| `glowtray.log`, `glowtray.log.1`, `glowtray.log.2` | A technical log: start-up, connection attempts and errors, the bulb's Bluetooth address, system events (lock, sleep, resume, shutdown), the names of automation rules that ran, and file paths that can contain your Windows user name | Rotated at about 500 KB per file; at most three files (about 1.5 MB) are kept |
| `config.json.corrupt` | A backup of an unreadable `config.json`, made only if the file could not be read | Until you delete it |
| `WebView2\` (Microsoft Store version only) | Working files of the WebView2 component that displays the panel. It runs in private mode, so no cookies, history or cached pages are kept between sessions. | Until the app is uninstalled |

Usage statistics are recorded only while Glowtray is running and are shown only in its *Stats* tab.

If you used Glowtray under its earlier name (HueKontrol), Glowtray copies `config.json` and `stats.json` once from
`%APPDATA%\HueKontrol\` into its own folder. It does not delete the old folder.

When the Microsoft Store version starts for the first time and finds settings of the portable exe in
`%APPDATA%\Glowtray\`, it copies `config.json` and `stats.json` from there into its own folder, so you keep your bulb,
scenes, rules and statistics. It only reads that folder; the portable exe's files stay as they are. After that the
two versions keep separate settings. Only one of them runs at a time.

The panel is displayed with the Microsoft Edge WebView2 Runtime in private mode, so WebView2 does not keep cookies,
history or cached pages for Glowtray between sessions.

## Changes to Windows settings

**Portable `Glowtray.exe`.** It changes only the following, all under your own user account (`HKEY_CURRENT_USER`).
Apart from removing the autostart entry of its earlier name, it changes them only when you switch the matching
option in *Settings*:

- **Start with Windows** (off by default): turning it on adds a `Glowtray` value under
  `Software\Microsoft\Windows\CurrentVersion\Run`; turning it off removes it. At start-up Glowtray also removes the
  `HueKontrol` value left by its earlier name.
- **Show icon on the taskbar** (Windows 11, built exe only; off unless you turn it on): sets `IsPromoted` for
  Glowtray's own entry under `Control Panel\NotifyIconSettings`, the same switch as *Windows Settings →
  Personalization → Taskbar → Other system tray icons*. Turning it off sets it back to the overflow (^) menu.
  Glowtray only reads this setting otherwise, so a change you make in Windows Settings is kept.

**Microsoft Store version.** It changes no Windows settings and writes nothing to the registry outside its own
package. *Start with Windows* (off by default) turns the app's startup task on or off, the mechanism Windows provides
for Store apps; you can see and change it in *Windows Settings → Apps → Startup* and in Task Manager, and if you turn
it off there, Glowtray does not turn it back on. The *Show icon on the taskbar* switch is not offered; use *Windows
Settings → Personalization → Taskbar → Other system tray icons* instead.

It reads, but never changes, your Windows light/dark theme setting. Glowtray 1.2.1 and earlier turned on *Show icon
on the taskbar* by themselves the first time they ran; later versions leave it to you.

## What Glowtray accesses on your PC

| Access | When | What happens to it |
|---|---|---|
| **Bluetooth LE** | Searching for bulbs, pairing, and controlling the chosen bulb | A search lists nearby Bluetooth devices that look like Hue lights (name, address, signal strength). Glowtray then connects only to the bulb you chose and exchanges light-control data with it (power, brightness, white tone, color, effect). Devices that are not Hue lights are ignored and not stored. Pairing goes through Windows. |
| **Screen capture** | Only while the *Match screen* effect is running | About four times per second Glowtray captures a 64×36 pixel, downscaled image of the display you chose, works out the dominant color and brightness in memory, and discards the image. Only the resulting color and brightness commands go to the bulb. Screen images are never saved, uploaded or sent to the bulb. Stopping the effect stops the capture. |
| **Display gamma ramp** | Only while *f.lux sync* is on | Glowtray reads the color correction f.lux applies to the primary display (not the screen contents) and mirrors its color temperature on the bulb. |
| **Running programs** | Only for automation rules that use a program trigger or condition, and for f.lux sync | Glowtray reads the names of running processes to see whether a program has started or exited. The list of running processes is not stored or logged. |
| **Session and power events** | While running | Lock, unlock, sleep, resume and shutdown notifications from Windows, used for automation rules and to save stats before sleep. |
| **Idle time** | While automation rules are running | The time since the last keyboard or mouse input, used for *idle/back* triggers and the *idle time* condition. Glowtray does not record keystrokes or mouse movements. |
| **Global hotkeys** | While running, if set | Only the key combinations you configure are registered with Windows. Glowtray does not monitor other keys. |
| **Location** | Only if you set one | You pick a city from a built-in list or enter coordinates. Glowtray never determines your location itself (no GPS, Wi-Fi or IP lookup); the location is used on your PC to calculate sunrise and sunset. |
| **Notifications** | Automation rules with a *Windows notification* action, and a one-time hint on first start | Shown through the tray icon. |

## Network activity

Glowtray's code makes no internet or local-network connections. The panel's interface is bundled inside the program
and loads no remote content.

Components outside Glowtray that it relies on may communicate on their own, under their publishers' policies:

- **Microsoft Edge WebView2 Runtime** and **Windows** (Bluetooth, notifications, SmartScreen) are part of your Windows
  installation; see the [Microsoft Privacy Statement](https://privacy.microsoft.com/privacystatement).
- **Downloads.** When you download Glowtray from [GitHub Releases](https://github.com/Tolgaugur/GlowTray/releases),
  the [GitHub General Privacy Statement](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement)
  applies. When you install it with **WinGet**, the WinGet client fetches its package index from Microsoft and the exe
  from GitHub; see the [Microsoft Privacy Statement](https://privacy.microsoft.com/privacystatement). When you install
  it from the **Microsoft Store**, the Store handles the download, installation and updates, and Microsoft's privacy
  statement applies to that. Microsoft gives every Store publisher reports in Partner Center that Microsoft compiles
  itself, such as acquisitions, installs, usage and app health (crash) data. Glowtray itself sends nothing to its
  developer or to Microsoft.
- **Website.** [glowtray.tolgaugur.dev](https://glowtray.tolgaugur.dev/) is a static site hosted by Vercel, which
  processes standard request data (such as IP addresses) to serve it; see the
  [Vercel Privacy Policy](https://vercel.com/legal/privacy-policy). The site sets no cookies and uses no analytics.

The open-source libraries bundled into Glowtray (listed in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md),
including bleak, pywebview, pythonnet, pystray, Pillow and psutil) are used only on your PC and do not send data
anywhere in the way Glowtray uses them.

## Sharing logs

When you report a bug you may choose to attach part of `glowtray.log`. It can contain your bulb's Bluetooth address and
file paths with your Windows user name, so check it before posting it in a public issue. Anything you post on GitHub
is covered by GitHub's privacy statement.

## Deleting your data

**Portable `Glowtray.exe`:**

1. In Glowtray, turn off *Settings → Start with Windows* (this removes the autostart entry), then quit the app.
2. Uninstall it: `winget uninstall Tolgaugur.Glowtray`, or delete `Glowtray.exe` if you downloaded it by hand.
3. Delete the `%APPDATA%\Glowtray\` folder (and `%APPDATA%\HueKontrol\` if it exists).

Uninstalling the portable exe alone leaves your settings and stats in place, so they are still there if you
reinstall.

**Microsoft Store version:** uninstall it (*Windows Settings → Apps → Installed apps → Glowtray → Uninstall*).
Windows removes the app, its startup task and its whole data folder, including settings, stats and logs. If you also
used the portable exe, its `%APPDATA%\Glowtray\` folder is not affected; delete it as described above.

The *Reset* button in the *Stats* tab clears the usage statistics in either version.

## Children

Glowtray collects no personal data from anyone, including children.

## Contact

Questions about this policy: open an issue at <https://github.com/Tolgaugur/GlowTray/issues>.

## Official builds only

This policy describes the official Glowtray releases built from this repository by its
[release workflow](.github/workflows/release.yml) (published on GitHub Releases and WinGet) and its
[MSIX workflow](.github/workflows/msix.yml) (submitted to the Microsoft Store). Builds modified or distributed by
others may behave differently.
