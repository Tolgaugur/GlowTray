## Code from other projects in Glowtray's own source

Apart from the packages above, Glowtray's own source code contains the following work by others, or relies on it as a
reference. https://github.com/Tolgaugur/GlowTray/blob/main/docs/provenance.md describes how each item was checked.
This section is maintained by hand in `tools/licenses/source-notices.md` and copied into every generated
`THIRD_PARTY_LICENSES.md`.

| Where | What | Source | License |
|---|---|---|---|
| `app/light.py`: `rgb_to_xy`, `xy_to_rgb` | RGB to CIE xy conversion and back: the same steps and constants | rgbxy by Benjamin Knight, https://github.com/benknight/hue-python-rgb-converter | MIT (notice below) |
| `app/light.py`: GATT UUIDs, mired range | Hue Bluetooth service and characteristic UUIDs, the 153-454 mired clamp (facts used for interoperability; the code around them differs) | hue-ble-ctl by Jörg Thalheim, https://github.com/Mic92/hue-ble-ctl, and Bleak's `examples/philips_hue.py` | MIT (hue-ble-ctl notice below, as a precaution; Bleak's license is in the bleak section) |
| `app/light.py`: `PHILIPS_UUID` | 16-bit service UUID 0xFE0F, assigned to Signify Netherlands B.V. | Bluetooth SIG assigned numbers, `assigned_numbers/uuids/member_uuids.yaml` | not code |
| `app/light.py` `kelvin_to_rgb`, `app/ui/index.html` `kelvinToRgb` | Planckian locus approximation; sRGB primaries, white point and transfer function | M. Krystek, Color Research & Application 10(1), 1985; IEC 61966-2-1 | formulas, implemented for Glowtray |
| `app/sun.py` | Sunrise and sunset algorithm and its constants | Almanac for Computers, 1990, Nautical Almanac Office, U.S. Naval Observatory | algorithm, implemented for Glowtray |
| `app/ui/index.html`: `hsvToRgb`, `rgbToHsv` | HSV hexcone model | A. R. Smith, "Color Gamut Transform Pairs", SIGGRAPH 1978 | algorithm, implemented for Glowtray |

### rgbxy (hue-python-rgb-converter)

The source file of rgbxy reads "Copyright (c) 2016 Benjamin Knight / MIT License."; its LICENSE file reads:

```text
The MIT License (MIT)

Copyright (c) 2014 Benjamin Knight

Permission is hereby granted, free of charge, to any person obtaining a copy of
this software and associated documentation files (the "Software"), to deal in
the Software without restriction, including without limitation the rights to
use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of
the Software, and to permit persons to whom the Software is furnished to do so,
subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS
FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN
CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

### hue-ble-ctl

```text
MIT License

Copyright (c) 2020 Jörg Thalheim

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
