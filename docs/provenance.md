# Source code provenance

This page records where the parts of Glowtray's own source that come from, or rely on, other people's work were
found, how they were checked, and what was done about them. It is an engineering record, not legal advice, and it does
not claim that the project is free of every licensing problem: it describes what was checked, how, and what is still
open.

The notices these findings require are kept in [`tools/licenses/source-notices.md`](../tools/licenses/source-notices.md).
`tools/third_party_licenses.py` copies that file into every `THIRD_PARTY_LICENSES.md` it writes: the one in the
repository, the one published next to `Glowtray.exe` in each GitHub release, the one inside `Glowtray.exe` (opened
from *Settings → Licenses*), and the one in the MSIX package. Edit the source file, never a generated copy.

## Audit of December 2026

### Method

- Every tracked file was listed. The application code (`app/`), the build and packaging tools (`tools/`,
  `glowtray.spec`, `packaging/`), the workflows and the tests were read. Their history could not help: everything up
  to v1.2.0 arrived in one commit (`00874a2`, the initial open-source release).
- Code that looked like a known algorithm or a published snippet was compared with the source it was suspected to come
  from, fetched from that source (GitHub repositories, the Bluetooth SIG's assigned numbers, the article pages).
- References the maintainer supplied after the first pass (OpenHue, HueBLE, Microsoft's font FAQ) were fetched and
  read before being recorded; what each one says is summarized below, not taken on trust.
- For each source, its license was read where it is published (a LICENSE file, a page footer). Where a source states
  no license for its code, the code was treated as unlicensed and replaced.
- Images (`docs/`, `app/icon.ico`, the MSIX logos) were checked for where they come from: the icon and the logos are
  drawn in code by `app/trayicon.py` and `tools/msix_assets.py`; the screenshots are rendered from the panel by
  `tools/screenshots.py`. The 9 SVG paths in the panel were compared, after normalizing whitespace, with the 16,923 paths
  in the Feather, Lucide and Tabler (outline) icon sets; none matched exactly. The UI loads no web fonts or other
  external resources.

### Findings

| Code | Compared with | Result | Action |
|---|---|---|---|
| `rgb_to_xy`, `xy_to_rgb` in `app/light.py` | [rgbxy](https://github.com/benknight/hue-python-rgb-converter) by Benjamin Knight | Same order of steps and the same eighteen matrix constants and gamma thresholds; Glowtray's version has no gamut clipping and normalizes before the gamma step. rgbxy says it follows Philips' color conversion guidance, so both may share that origin; which one Glowtray's code was written from could not be established. rgbxy is under the MIT License (LICENSE file: "Copyright (c) 2014 Benjamin Knight"; source header: 2016). | Kept. Attributed in the code; rgbxy's copyright notice and license are reproduced in the notices. |
| `kelvin_to_rgb` in `app/light.py`, `kelvinToRgb` in `app/ui/index.html` | Tanner Helland, [How to Convert Temperature (K) to RGB](https://tannerhelland.com/2012/09/18/convert-temperature-rgb-algorithm-code.html) | All eight curve-fit constants and the branch structure match. The page's footer licenses its "text and images" under CC BY-SA 4.0 and states no license for its code. | **Replaced** in both places by a new implementation: the Planckian locus after Krystek (1985) and sRGB derived from its primaries and white point (IEC 61966-2-1). |
| `hsvToRgb` in `app/ui/index.html` | Wikipedia, *HSL and HSV* ("HSV to RGB alternative"), and a Stack Overflow answer (CC BY-SA 4.0) written in the same form | The `f(n)` / `max(0, min(k, 4 - k, 1))` form and the `f(5), f(3), f(1)` order match both; which one it came from could not be established. | **Replaced** by the sector form of A. R. Smith's hexcone model (SIGGRAPH 1978). `rgbToHsv` writes out the standard definition and was kept. |
| `app/sun.py` | "Almanac for Computers, 1990", Nautical Almanac Office, U.S. Naval Observatory, as transcribed at [edwilliams.org](https://edwilliams.org/sunrise_sunset_algorithm.htm) | Every constant and step matches. The module said the method was NOAA's, which was wrong. | Attribution corrected. The code implements the published algorithm; no particular implementation was found that it copies. |
| GATT service and characteristic UUIDs (`932c32bd-…`) and the 153-454 mired clamp in `app/light.py` | Bleak's `examples/philips_hue.py` (MIT) and [hue-ble-ctl](https://github.com/Mic92/hue-ble-ctl) by Jörg Thalheim (MIT) | Glowtray uses the same UUIDs and, like hue-ble-ctl, the same mired clamp. The code around them is different (async Bleak client, notifications, write coalescing). | Documented as protocol references. hue-ble-ctl's MIT notice is reproduced as a precaution; Bleak's license is already reproduced because Bleak is bundled. |
| Color characteristic format: CIE x and y as two little-endian uint16 scaled to 0xFFFF | Bleak's example (writes a different, RGB-based format), hue-ble-ctl (no color support), the GATT dump at gist `shinyquagsire23/f7907fdf6b470200702e75a30135caf3` (names the characteristic only), npaun/philble; later [OpenHue's protocol notes](https://github.com/dw2lam/OpenHue#protocol-notes) and the [HueBLE backend documentation](https://hueble.readthedocs.io/en/latest/api/backend.html) | Not found in the first four. OpenHue's notes describe characteristic `0005` exactly as Glowtray uses it (two little-endian uint16, x and y times 65535, rounded). HueBLE 2.2.3 documents the same UUID as "two 16-bit ints" without giving byte order or scale. | Documented as **independent corroboration** of the format. Neither reference shows where Glowtray's code came from; the origin of that code is still not established. It is a fact about the bulb's interface rather than code. |
| `PHILIPS_UUID` (0xFE0F) | Bluetooth SIG, `assigned_numbers/uuids/member_uuids.yaml` | Listed as assigned to "Signify Netherlands B.V. (formerly Philips Lighting B.V.)". | Documented. |
| `NAME_CHAR` (`97fe6561-0003-…`) in `app/light.py` | The GATT dump gist above (no license stated) | It names this characteristic "userDefinedDeviceName". Glowtray never used the constant. | **Removed.** |
| Win32 declarations (`ctypes` structures, constants, message numbers) in `app/winutil.py`, `app/sysevents.py`, `app/screen.py` | Microsoft's Win32 API documentation | Declarations of the documented API; no distinctive third-party code found. | None. |
| `ScreenSync.analyze` (`app/screen.py`) | — | Rec. 709 luma weights (0.2126, 0.7152, 0.0722) are from the standard; the hue-histogram approach did not match any source searched for. | None. |
| `tools/store_listing.py` and `store-listing/*.png` (added on main during the audit) | Microsoft's [Font redistribution FAQ for Windows](https://learn.microsoft.com/typography/fonts/font-faq) | Drawn with Pillow from the panel, rendered by Edge, and the bulb from `app/trayicon.py`; the documentation MAC address comes from RFC 7042's reserved range. No third-party code or images found. Text is set in Segoe UI, read from the Windows fonts folder; the fonts are not distributed, only rendered into the images. The FAQ treats graphic files made with the Windows fonts like print output, and allows images of words or phrases in apps, unless the application used is licensed only for home, student or non-commercial use. It does not allow redistributing the font files or converting them to bitmap fonts. Glowtray ships no font file; the images contain words and phrases, rendered with Pillow. The images were checked by eye and by searching their bytes: none shows or mentions the removed f.lux sync. | None; see residual uncertainty. |
| Build, packaging and test tools | — | No third-party code found; the MSIX tools use Microsoft's documented manifest schema and SDK tools. | None. |

### Residual uncertainty

- Philips' color conversion guidance, which rgbxy follows, is published on the Hue developer portal behind a login.
  Its terms were not reviewed. Glowtray does not reproduce that document; it uses the conversion steps and numbers that
  rgbxy, an MIT-licensed project, also uses.
- The Store listing images contain text rendered in Microsoft's Segoe UI fonts. Microsoft's font FAQ (above) was read
  and the images follow its guidance as described, but the FAQ is guidance: the binding terms are those of the Windows
  license, which were not reviewed.
- The protocol references (Bleak's example, hue-ble-ctl, OpenHue, HueBLE) corroborate facts about the bulb's interface
  that Glowtray uses. They are not evidence of where Glowtray's own code came from. OpenHue's repository has no license
  file; Glowtray uses no code from it.
- The comparison was done by reading code and searching for distinctive constants and structure. It cannot rule out
  that some short or generic piece of code was taken from a source that was not found.
- Code written by contributors after this audit is covered by CONTRIBUTING.md, which asks for the source and license
  of any code taken from elsewhere.

## Keeping the notices complete

- Code from another project goes in only with a license that allows it in this MIT-licensed project, with a comment
  at the code naming the source, and with an entry in `tools/licenses/source-notices.md` (and the full license text
  when its license asks for the notice to be kept).
- After changing that file, build the exe and run `python tools/third_party_licenses.py` (see CONTRIBUTING.md), and
  commit the regenerated `THIRD_PARTY_LICENSES.md`. `tests/test_provenance.py` fails if the committed file lacks the
  current notices.
- CI, the release workflow and `tools/msix.py` run `tools/third_party_licenses.py --check-exe`, which fails if the
  copy inside the exe differs from the published file.
